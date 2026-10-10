#!/usr/bin/env python3
"""Codex-harness supplemental evaluator. L2 proposals are always unscored."""
import argparse
import datetime
import json
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.codex_cli import CodexModel,bind_codex,CONFIG
from oranllm.provenance import experiment_lock,digest,file_hash
from phase1_evaluate import prompt,parse_reply,parse_answer,MAX_TOKENS_DIRECT,MAX_TOKENS


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--level',type=int,choices=(1,2),required=True)
    ap.add_argument('--data',required=True)
    ap.add_argument('--out-dir',required=True)
    ap.add_argument('--models',required=True)
    ap.add_argument('--halt-file',help='Shared persistent stop marker; do not begin further requests after any worker fails')
    ap.add_argument('--smoke',type=int,default=0,help='First N cases; isolated output directory required')
    args=ap.parse_args()
    os.chdir(Path(__file__).resolve().parents[1])
    items=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    expected=600 if args.level==1 else 240
    canonical=Path(f'data/phase1/l{args.level}_v2.jsonl')
    if len(items)!=expected or file_hash(args.data)!=file_hash(canonical):
        raise ValueError('corrected canonical dataset required')
    if len({t['id'] for t in items})!=len(items):
        raise ValueError('duplicate dataset IDs')
    if args.smoke:
        if not 0<args.smoke<expected or 'smoke' not in args.out_dir:
            raise ValueError('smoke requires isolated directory named smoke')
        items=items[:args.smoke]
    elif 'smoke' in args.out_dir:
        raise ValueError('full runs cannot use smoke output directory')
    harness=json.loads((CONFIG/'harness.json').read_text())
    specs={s['key']:s for s in harness['models']}
    out=Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    budget=MAX_TOKENS_DIRECT if args.level==1 else MAX_TOKENS
    prompts=[prompt(t,args.level,0) for t in items]
    for key in args.models.split(','):
        spec=specs[key];path=out/f'{key}.jsonl'
        with experiment_lock(path):
            identity=bind_codex(path,items,prompts,spec,2,budget)
            rows=[json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
            done={r['id'] for r in rows}
            if len(done)!=len(rows) or done-set(t['id'] for t in items):
                raise ValueError('duplicate or foreign answers')
            if any(r.get('identity_sha256')!=identity for r in rows):
                raise ValueError('answer identity mismatch')
            print(f'{key} L{args.level}: {len(done)}/{len(items)} complete',flush=True)
            with path.open('a') as f:
                for item,p in zip(items,prompts):
                    if args.halt_file and Path(args.halt_file).exists():
                        raise RuntimeError('shared halt marker present; completed rows preserved')
                    if item['id'] in done: continue
                    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
                    trace=out/'traces'/key/f'{item["id"]}-{stamp}'
                    reply=CodexModel(spec,trace).chat(p,budget)
                    if reply.get('error'):
                        if args.halt_file:
                            Path(args.halt_file).write_text(json.dumps(dict(model=key,id=item['id'],trace=str(trace)))+'\n')
                        failure=out/f'{key}.failures.jsonl'
                        with failure.open('a') as log:
                            log.write(json.dumps(dict(id=item['id'],identity_sha256=identity,**reply))+'\n')
                        raise RuntimeError(f'{key}: inference stopped; failure preserved at {failure}')
                    if args.level==1:
                        pred,how=parse_reply(reply['text'])
                        row=dict(id=item['id'],label=item['label'],pred=pred,parse=how,
                                 correct=pred==item['label'])
                    else:
                        row=dict(id=item['id'],**parse_answer(reply['text'],item))
                    row.update(raw=reply.pop('text'),**reply,parser=2,prompt_variant=0,
                               identity_sha256=identity,prompt_sha256=digest(p))
                    f.write(json.dumps(row)+'\n');f.flush();os.fsync(f.fileno())
                    done.add(item['id'])
                    if len(done)%25==0 or args.smoke:
                        print(f'{key} L{args.level}: {len(done)}/{len(items)}',flush=True)

if __name__=='__main__':main()
