"""Fail-closed, fresh Codex CLI inference; never an OpenAI API adapter.

Loopback relay validates and saves model-visible request bodies before sending
only to the official authenticated Codex backend. Credentials remain in memory
and a private temporary auth file; no headers are recorded.
"""
import datetime
import http.client
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .provenance import digest, file_hash, revision

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'configs/codex_v1'
CLI = '/opt/homebrew/bin/codex'


def validate_request(body, prompt, model):
    if body.get('model') != model or body.get('previous_response_id'):
        raise ValueError('wrong model or reused response context')
    if body.get('tools'):
        raise ValueError('model-facing tools present')
    catalog = json.loads((CONFIG/'restricted_catalog.json').read_text())
    expected_instructions = next(m for m in catalog['models'] if m['slug']==model)['model_messages']['instructions_template']
    if body.get('instructions'):
        raise ValueError('unexpected system override')
    if body.get('reasoning', {}).get('effort') != 'low':
        raise ValueError('unexpected reasoning setting')
    found = []
    developer = []
    for item in body.get('input', []):
        kind = item.get('type')
        if kind == 'additional_tools':
            if item.get('tools'):
                raise ValueError('additional tools present')
        elif kind == 'message':
            text = ''.join(c.get('text', '') for c in item.get('content', []))
            if item.get('role') == 'user':
                # Built-in environment context is disclosed as a CLI limitation.
                if text.startswith('<environment_context>') and text.endswith('</environment_context>'):
                    if any(x in text for x in ('<skills', '<memory', '<AGENTS', ROOT.as_posix())):
                        raise ValueError('contaminated environment context')
                else:
                    found.append(text)
            elif item.get('role') == 'developer':
                developer.append(text)
            else:
                raise ValueError('unexpected message role')
        else:
            raise ValueError(f'unexpected request item: {kind}')
    if developer != [expected_instructions]:
        raise ValueError('unexpected developer instructions or memory')
    if found != [prompt]:
        raise ValueError('benchmark prompt modified or additional user context')
    return {'prompt_sha256': digest(prompt), 'tools_empty': True,
            'model': model, 'reasoning': body.get('reasoning'),
            'instruction_sha256': digest(developer), 'catalog_instructions_exact':True}


class Relay:
    def __init__(self, trace, prompt, model):
        self.trace = trace
        self.prompt = prompt
        self.model = model
        self.errors = []
        self.requests = []
        self.statuses = []
        relay = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_error(403, 'discovery forbidden; use frozen catalog')

            def do_POST(self):
                try:
                    if self.path != '/responses':
                        raise ValueError('unexpected endpoint')
                    if self.headers.get('Content-Encoding'):
                        raise ValueError('compressed requests forbidden for inspection')
                    raw = self.rfile.read(int(self.headers['Content-Length']))
                    body = json.loads(raw)
                    (trace / 'request.json').write_text(json.dumps(body, indent=2)+'\n')
                    audit = validate_request(body, relay.prompt, relay.model)
                    if relay.requests:
                        raise ValueError('second inference request forbidden')
                    relay.requests.append(audit)
                    (trace / 'request.json').write_text(json.dumps(body, indent=2)+'\n')
                    (trace / 'request-audit.json').write_text(json.dumps(audit, indent=2)+'\n')
                    headers = {k:v for k,v in self.headers.items()
                               if k.lower() not in ('host', 'connection', 'content-length')}
                    conn = http.client.HTTPSConnection('chatgpt.com', timeout=120)
                    conn.request('POST', '/backend-api/codex/responses', raw, headers)
                    response = conn.getresponse()
                    relay.statuses.append(response.status)
                    self.send_response(response.status)
                    self.send_header('Content-Type', response.getheader('Content-Type', 'text/event-stream'))
                    self.send_header('Connection', 'close')
                    self.end_headers()
                    with (trace / 'backend-response.sse').open('wb') as f:
                        while True:
                            chunk = response.read1(65536)
                            if not chunk:
                                break
                            f.write(chunk); f.flush()
                            self.wfile.write(chunk); self.wfile.flush()
                    conn.close()
                    self.close_connection = True
                except Exception as exc:
                    relay.errors.append(f'{type(exc).__name__}: {exc}')
                    self.send_error(502, 'request rejected or transport failed')

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown(); self.server.server_close(); self.thread.join()


def backend_metadata(path):
    events = []
    if path.exists():
        for line in path.read_text().splitlines():
            if line.startswith('data: '):
                try:
                    events.append(json.loads(line[6:]))
                except json.JSONDecodeError:
                    pass
    completed = [e for e in events if e.get('type') == 'response.completed']
    response = completed[-1].get('response', {}) if completed else {}
    return dict(returned_model_id=response.get('model'), backend_status=response.get('status'),
                backend_usage=response.get('usage'), incomplete_details=response.get('incomplete_details'),
                backend_error=response.get('error'))


class CodexModel:
    def __init__(self, spec, trace_dir, auth_home=None, timeout=180):
        self.spec = spec
        self.trace_dir = Path(trace_dir).resolve()
        self.auth_home = Path(auth_home or Path.home()/'.codex')
        self.timeout = timeout
        self.harness = json.loads((CONFIG/'harness.json').read_text())
        actual = subprocess.check_output([CLI, '--version'], text=True).strip()
        if actual != self.harness['cli_version']:
            raise ValueError('CLI version changed; freeze a new harness')

    def chat(self, prompt, max_tokens):
        trace = self.trace_dir
        trace.mkdir(parents=True, exist_ok=False)
        started = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with tempfile.TemporaryDirectory(prefix='codex-case-', dir='/private/tmp') as tmp:
            root = Path(tmp); work=root/'empty'; work.mkdir(); home=root/'home'; home.mkdir()
            codex_home=root/'codex'; codex_home.mkdir(mode=0o700)
            shutil.copyfile(self.auth_home/'auth.json', codex_home/'auth.json')
            os.chmod(codex_home/'auth.json', 0o600)
            shutil.copyfile(CONFIG/'restricted_catalog.json', codex_home/'catalog.json')
            cfg = {**self.harness['config'], 'model':self.spec['model_id'],
                   'model_reasoning_effort':self.spec['reasoning_effort'],
                   'model_provider':'codex-eval',
                   'model_providers.codex-eval.name':'OpenAI',
                   'model_providers.codex-eval.requires_openai_auth':True,
                   'model_catalog_json':str(codex_home/'catalog.json'),
                   'model_providers.codex-eval.supports_websockets':False,
                   'model_providers.codex-eval.request_max_retries':0,
                   'model_providers.codex-eval.stream_max_retries':0,
                   'features.enable_request_compression':False}
            env = {'PATH':'/opt/homebrew/bin:/usr/bin:/bin', 'HOME':str(home),
                   'CODEX_HOME':str(codex_home), 'TMPDIR':str(root),
                   'RUST_LOG':'warn'}
            with Relay(trace, prompt, self.spec['model_id']) as relay:
                cfg['model_providers.codex-eval.base_url'] = f'http://127.0.0.1:{relay.server.server_port}'
                overrides = [v for k,value in cfg.items() for v in ('-c', k+'='+json.dumps(value))]
                # No wrapper instruction, system override, schema or concision request.
                command = [CLI, '-a', 'never', 'exec', '--ignore-user-config', '--ignore-rules',
                           '--ephemeral', '--skip-git-repo-check', '--json', '-s', 'read-only',
                           *overrides, '-']
                (trace/'invocation.json').write_text(json.dumps(dict(command=command,
                    configuration=cfg, started_utc=started, empty_cwd_before=list(work.iterdir()),
                    environment_keys=sorted(env), requested_phase1_budget=max_tokens,
                    enforced_output_token_cap=None), default=str, indent=2)+'\n')
                start=time.monotonic()
                try:
                    proc=subprocess.run(command,input=prompt,cwd=work,env=env,
                                        capture_output=True,text=True,timeout=self.timeout)
                    stdout,stderr,code=proc.stdout,proc.stderr,proc.returncode
                except subprocess.TimeoutExpired as exc:
                    stdout=exc.stdout or b''; stderr=exc.stderr or b''
                    if isinstance(stdout,bytes): stdout=stdout.decode(errors='replace')
                    if isinstance(stderr,bytes): stderr=stderr.decode(errors='replace')
                    code=-1
                latency=time.monotonic()-start
                (trace/'cli-events.jsonl').write_text(stdout)
                (trace/'stderr.txt').write_text(stderr)
                (trace/'transport.json').write_text(json.dumps(dict(http_statuses=relay.statuses,
                    errors=relay.errors,request_count=len(relay.requests)),indent=2)+'\n')
                events=[]
                for line in stdout.splitlines():
                    try: events.append(json.loads(line))
                    except json.JSONDecodeError: pass
                messages=[e['item']['text'] for e in events if e.get('type')=='item.completed'
                          and e.get('item',{}).get('type')=='agent_message']
                usage=[e.get('usage') for e in events if e.get('type')=='turn.completed']
                forbidden=[e for e in events if e.get('item',{}).get('type') in
                           ('command_execution','mcp_tool_call','web_search','file_change','collab_tool_call')]
                meta=backend_metadata(trace/'backend-response.sse')
                reply=dict(text='\n'.join(messages),usage=usage[-1] if usage else None,
                    latency_s=latency,started_utc=started,finish_reason='turn.completed' if usage else None,
                    configured_model_id=self.spec['model_id'],reasoning_effort=self.spec['reasoning_effort'],
                    trace=str(trace.relative_to(ROOT)),cli_version=self.harness['cli_version'],
                    protocol=self.harness['classification'],enforced_output_token_cap=None,
                    requested_max_tokens=max_tokens,**meta)
                errors=[e for e in events if e.get('type') in ('error','turn.failed')]
                if code or relay.errors or len(relay.requests)!=1 or forbidden or errors or not usage or meta['backend_status']!='completed' or meta['backend_error']:
                    reply['error']=dict(exit_code=code,transport_errors=relay.errors,
                        http_statuses=relay.statuses,events=errors,forbidden_events=forbidden)
                if meta['returned_model_id'] and meta['returned_model_id']!=self.spec['model_id']:
                    reply['error']={'model_mismatch':meta['returned_model_id']}
                return reply


def bind_codex(path, items, prompts, spec, parser, budget):
    identity=dict(dataset_sha256=digest(items),prompt_sha256=digest(prompts),model=spec,
        parser=parser,requested_max_tokens=budget,enforced_max_tokens=None,seed=None,
        harness={p.name:file_hash(p) for p in CONFIG.glob('*.json')},
        cli_sha256=file_hash(CLI),sources={p:file_hash(ROOT/p) for p in
        ('src/oranllm/codex_cli.py','scripts/phase1_codex_evaluate.py','scripts/phase1_codex_run.py','scripts/phase1_evaluate.py',
         'src/level1_eval.py','src/level2_eval.py','src/oranllm/kpm.py','src/oranllm/stress.py')})
    expected=digest(identity); meta=Path(str(path)+'.meta.json')
    if meta.exists():
        if json.loads(meta.read_text())['identity_sha256']!=expected:
            raise ValueError('incompatible Codex identity; use new versioned directory')
    else:
        if path.exists() and path.stat().st_size:
            raise ValueError('unidentified legacy answers')
        meta.parent.mkdir(parents=True,exist_ok=True)
        meta.write_text(json.dumps(dict(identity=identity,identity_sha256=expected,
            git_commit=revision(),protocol='Codex-harness supplemental',
            limitations=json.loads((CONFIG/'harness.json').read_text())['limitations']),indent=2)+'\n')
    return expected
