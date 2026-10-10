"""Find the largest -ngl that loads and answers the longest L1 prompt on this GPU.

Diagnostic only: launches llama-server with the worker's exact flags outside the
worker output tree, so failed probes never touch smoke/full result directories.
Usage: ngl_probe.py MODEL_KEY NGL [NGL ...]   (tries in the given order, stops at first success)
"""
import json, os, subprocess, sys, time
from pathlib import Path
import requests

WORKER = Path(__file__).resolve().parents[1] / 'worker/gpu-v1'
sys.path[:0] = [str(WORKER / 'scripts'), str(WORKER / 'src')]
os.chdir(WORKER)
import phase1_evaluate as ev  # noqa: E402

SERVER = os.path.expanduser('~/phase1-llama-cpp/build/bin/llama-server')
key, ngls = sys.argv[1], [int(x) for x in sys.argv[2:]]
spec = ev.registry()[key]
model = os.path.expanduser('~/llm/models/' + spec['file'])
items = [json.loads(l) for l in open('data/phase1/l1_v2.jsonl')]
longest = max((ev.prompt(i, 1) for i in items), key=len)
logdir = Path(__file__).resolve().parent / 'ngl_probe'
logdir.mkdir(exist_ok=True)

for ngl in ngls:
    log = logdir / f'{key}-ngl{ngl}.log'
    cmd = [SERVER, '-m', model, '--port', '18089', '-c', '8192', '-t', '6', '--jinja',
           '--no-webui', '-np', '1', '-ngl', str(ngl)]
    if spec.get('chat_template_file'):
        cmd += ['--chat-template-file', str(WORKER / spec['chat_template_file'])]
    proc = subprocess.Popen(cmd, stdout=open(log, 'w'), stderr=subprocess.STDOUT)
    ok, note = False, ''
    try:
        t0 = time.time()
        while time.time() - t0 < 600 and proc.poll() is None:
            try:
                if requests.get('http://127.0.0.1:18089/health', timeout=2).status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        if proc.poll() is not None:
            note = 'server exited during load'
        else:
            t1 = time.time()
            r = requests.post('http://127.0.0.1:18089/v1/chat/completions', timeout=1800, json=dict(
                messages=[{'role': 'user', 'content': longest}], max_tokens=128, temperature=0, seed=1234))
            mem = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader'],
                                 capture_output=True, text=True).stdout.strip()
            ok = r.status_code == 200 and proc.poll() is None
            u = r.json().get('usage', {}) if ok else {}
            note = f'http {r.status_code}, {time.time()-t1:.0f}s, vram {mem}, usage {u}'
    except Exception as e:
        note = f'{type(e).__name__}: {e}'
    finally:
        proc.terminate()
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            proc.kill()
    print(f'{key} ngl={ngl}: {"OK" if ok else "FAIL"} {note}', flush=True)
    if ok:
        print(f'CHOSEN {key} {ngl}')
        break
