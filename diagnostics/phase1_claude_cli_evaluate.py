#!/usr/bin/env python3
"""Phase 1 L1/L2 answers from Claude models via the Claude Code CLI (laptop owner's login), for Awiskar to score.

Same isolation as main's ClaudeCLIModel (src/oranllm/llm.py on main): every question is a fresh one-turn
`claude -p` session started in a new empty temporary directory outside any repository, with the default system
prompt replaced by an empty one, no tools (so nothing can be read or run), no skills/slash commands, no settings
sources, no MCP servers, no session persistence and thinking off. Extra guards here: the working directory is
checked to be empty and outside this repository and the user has no global CLAUDE.md; a new directory is used
per question; the CLI environment drops every variable naming this repository.

Questions are the frozen Phase 1 prompts and parsers of the verified gpu-v4 snapshot (phase1_evaluate.prompt,
parse_reply, parse_multiple, parse_answer), on the canonical 600-case L1 and 240-task L2 datasets. L2 proposals are
unscored here; Awiskar simulates and scores them. Like main: temperature cannot be set and max_tokens cannot be
enforced (replies over budget are kept whole and flagged finish_reason over_budget).

Usage (from anywhere): phase1_claude_cli_evaluate.py --level 1|2 --model claude-sonnet-5.5-cli [--smoke N]
Output: claude-cli-v1/l<level>[/smoke]/<model>.jsonl + .meta.json (identity; resume refuses mismatches).
"""
import argparse, datetime, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

OUTER = Path(__file__).resolve().parents[1]
SNAP = OUTER / 'worker/gpu-v4'
sys.path[:0] = [str(SNAP / 'scripts'), str(SNAP / 'src')]
os.chdir(SNAP)
from phase1_evaluate import prompt, parse_reply, parse_answer, MAX_TOKENS_DIRECT, MAX_TOKENS  # noqa: E402
from oranllm.stress import parse_multiple  # noqa: E402

MODELS = {'claude-sonnet-5.5-cli': 'claude-sonnet-5-5', 'claude-opus-4.6-cli': 'claude-opus-4-6'}
CLI = os.environ.get('CLAUDE_CLI') or shutil.which('claude')
FLAGS = ['--system-prompt', '', '--tools', '', '--disable-slash-commands', '--strict-mcp-config',
         '--setting-sources', '', '--no-session-persistence', '--settings', '{"alwaysThinkingEnabled": false}',
         '--output-format', 'json']


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()


def env():
    e = {k: v for k, v in os.environ.items() if str(OUTER) not in v and 'oran' not in v.lower()}
    e['MAX_THINKING_TOKENS'] = '0'
    return e


def ask(model_id, text):
    """One isolated CLI call. As on main: outages and usage limits are retried (30 s doubling to 15 min, for up
    to LLM_RETRY_S, default 6 h), never recorded as answers; then the run stops (systemd restarts it later)."""
    if (Path.home() / '.claude/CLAUDE.md').exists():
        sys.exit('refusing: ~/.claude/CLAUDE.md would be loaded into every session')
    deadline = time.time() + float(os.environ.get('LLM_RETRY_S', '21600'))
    wait = 30
    while True:
        cwd = Path(tempfile.mkdtemp(prefix='claude-blank-'))
        try:
            if any(cwd.iterdir()) or OUTER in cwd.parents or Path.cwd() in cwd.parents:
                sys.exit('refusing: working directory not empty/outside the repository')
            t0 = time.time()
            p = subprocess.run([CLI, '-p', '--model', model_id, *FLAGS], input=text, cwd=cwd, env=env(),
                               capture_output=True, text=True, timeout=1800)
            latency = round(time.time() - t0, 3)
        finally:
            shutil.rmtree(cwd, ignore_errors=True)
        try:
            j = json.loads(p.stdout)
        except ValueError:
            j = {'is_error': True, 'result': (p.stdout + p.stderr)[:300]}
        if not j.get('is_error'):
            return j, latency
        if time.time() > deadline:
            raise RuntimeError(f'claude CLI keeps failing: {j.get("result")}')
        print(f'[{model_id}] CLI error ({str(j.get("result"))[:200]}); retrying in {wait}s', flush=True)
        time.sleep(wait)
        wait = min(wait * 2, 900)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--level', type=int, choices=(1, 2), required=True)
    ap.add_argument('--model', choices=sorted(MODELS), required=True)
    ap.add_argument('--smoke', type=int, default=0)
    args = ap.parse_args()
    data = SNAP / f'data/phase1/l{args.level}_v2.jsonl'
    items = [json.loads(s) for s in data.read_text().splitlines()]
    assert len(items) == (600 if args.level == 1 else 240) and len({t['id'] for t in items}) == len(items)
    if args.smoke:
        items = items[:args.smoke]
    budget = MAX_TOKENS_DIRECT if args.level == 1 else MAX_TOKENS
    prompts = [prompt(t, args.level, 0) for t in items]
    out = OUTER / 'claude-cli-v1' / f'l{args.level}' / ('smoke' if args.smoke else '')
    out.mkdir(parents=True, exist_ok=True)
    path = out / f'{args.model}.jsonl'
    version = subprocess.run([CLI, '--version'], capture_output=True, text=True).stdout.strip()
    identity = dict(release='claude-cli-v1', level=args.level, model=args.model, cli_model=MODELS[args.model],
                    cli_version=version, cli_flags=FLAGS, dataset_sha256=sha(data.read_bytes()), n=len(items),
                    prompt_sha256=sha(prompts), prompt_variant=0, parser=2, max_tokens=budget,
                    max_tokens_enforced=False, temperature='CLI default (cannot be set)', thinking='off requested',
                    sources={p: sha((SNAP / p).read_bytes()) for p in
                             ['scripts/phase1_evaluate.py', 'src/level1_eval.py', 'src/level2_eval.py',
                              'src/oranllm/stress.py', 'src/oranllm/kpm.py']},
                    runner_sha256=sha(Path(__file__).read_bytes()),
                    isolation='fresh empty temp cwd outside repo per question; empty system prompt; no tools/skills/'
                              'settings/MCP/session; env without repo paths; ~500 tokens of generic CLI harness '
                              'context remain (as on main)')
    meta = Path(str(path) + '.meta.json')
    if meta.exists() and json.loads(meta.read_text()) != identity:
        sys.exit(f'refusing: {meta} identity differs (new runner/CLI/data); use a new output directory')
    meta.write_text(json.dumps(identity, indent=2) + '\n')
    rows = [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
    done = {r['id'] for r in rows}
    assert len(done) == len(rows) and not done - {t['id'] for t in items}, 'duplicate or foreign answers'
    print(f'{args.model} L{args.level}: {len(done)}/{len(items)} complete', flush=True)
    with path.open('a') as f:
        for item, text in zip(items, prompts):
            if item['id'] in done:
                continue
            j, latency = ask(MODELS[args.model], text)
            reply = j.get('result') or ''
            u = j.get('usage', {})
            out_tok = u.get('output_tokens', 0)
            finish = {'max_tokens': 'length', 'end_turn': 'stop'}.get(j.get('stop_reason'), j.get('stop_reason'))
            if out_tok > budget:
                finish = 'over_budget'
            if args.level == 1 and item.get('split') == 'combined':
                pred = parse_multiple(reply)
                row = dict(id=item['id'], labels=item['labels'], pred=pred, parse='multi-cause-json-v1',
                           correct=pred == sorted(item['labels']))
            elif args.level == 1:
                pred, how = parse_reply(reply)
                row = dict(id=item['id'], label=item['label'], pred=pred, parse=how, correct=pred == item['label'])
            else:
                row = dict(id=item['id'], **parse_answer(reply, item))
            row.update(raw=reply, latency_s=latency,
                       prompt_tokens=u.get('input_tokens', 0) + u.get('cache_read_input_tokens', 0)
                       + u.get('cache_creation_input_tokens', 0),
                       completion_tokens=out_tok,
                       thinking_tokens=(u.get('output_tokens_details') or {}).get('thinking_tokens'),
                       finish_reason=finish, api_model=','.join(j.get('modelUsage', {})), parser=2,
                       max_tokens=budget, prompt_variant=0, prompt_sha256=sha(text.encode()),
                       identity_sha256=sha(identity),
                       utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
            f.write(json.dumps(row) + '\n')
            f.flush()
            os.fsync(f.fileno())
            done.add(item['id'])
            if len(done) % 25 == 0 or args.smoke:
                print(f'{args.model} L{args.level}: {len(done)}/{len(items)}', flush=True)


if __name__ == '__main__':
    main()
