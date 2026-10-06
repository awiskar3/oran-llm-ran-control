#!/usr/bin/env python3
"""Read frozen v1 as-run/v2 records without rewriting or re-simulating them."""
import json
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.provenance import file_hash
from oranllm.stats import wilson


def summarize(level,records):
    if not records or len({r['id'] for r in records})!=len(records):
        raise ValueError('nonempty unique historical answers required')
    if level==1:
        if any('asrun_correct' not in r or r.get('parser')!=2 for r in records):
            raise ValueError('stored as-run and parser-v2 scores required')
        old=[r['asrun_correct'] for r in records];new=[r['correct'] for r in records]
        changed=sum(r['asrun_pred']!=r['pred'] for r in records)
    else:
        if any('success' not in r.get('asrun',{}) or r.get('parser')!=2 for r in records):
            raise ValueError('stored simulation-scored as-run and parser-v2 results required')
        old=[r['asrun']['success'] for r in records];new=[r['success'] for r in records]
        changed=sum((r['asrun']['valid'],r['asrun']['knobs'])!=(r['valid'],r['knobs']) for r in records)
    n=len(records)
    return dict(n=n,asrun_rate=sum(old)/n,parser_v2_rate=sum(new)/n,
                paired_rate_change=(sum(new)-sum(old))/n,changed_answers=changed,
                changed_answer_rate=changed/n,changed_answer_ci95=wilson(changed,n))


def main():
    rows=[];sources={}
    for level in (1,2):
        for path in sorted(Path(f'results/level{level}').glob('*.jsonl')):
            records=[json.loads(s) for s in path.read_text().splitlines()]
            rows.append(dict(level=level,model=path.stem,**summarize(level,records)))
            sources[str(path)]=file_hash(path)
    root=Path('reports/phase1');pd.DataFrame(rows).to_csv(root/'historical_parser_sensitivity.csv',index=False)
    (root/'historical_parser_sensitivity.json').write_text(json.dumps(dict(models=rows,source_sha256=sources,
        note='Frozen historical v1 answers and stored scoring; no new inference or simulation. Not Phase 1 v2 dataset accuracy.'),indent=2))
    (root/'historical_parser_sensitivity.md').write_text('# Historical parser sensitivity\n\n'
        'These are the retained v1 as-run and parser-v2 scores, extracted read-only. They are not new Phase 1 dataset experiments. L1 changed answers means different labels; L2 means different validity or knobs. L2 success uses the already stored re-simulation scoring.\n\n'+pd.DataFrame(rows).to_markdown(index=False)+'\n')


if __name__=='__main__':
    main()
