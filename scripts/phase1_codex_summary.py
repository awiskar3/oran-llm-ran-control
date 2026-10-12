#!/usr/bin/env python3
"""Describe complete/partial supplemental results without inventing L2 scores."""
import argparse
import collections
import datetime
import json
import statistics
from pathlib import Path


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out-dir',required=True);args=ap.parse_args()
    root=Path(args.out_dir);rows=[];details=[]
    for path in sorted(root.glob('repeat*/l*/*.jsonl')):
        if '.failures.' in path.name:continue
        answers=[json.loads(s) for s in path.read_text().splitlines()]
        level=path.parent.name;expected=600 if level=='l1' else 240
        summary=dict(repeat=path.parent.parent.name,level=level,model=path.stem,completed=len(answers),expected=expected,
            complete=len(answers)==expected,output_tokens=sum(r.get('usage',{}).get('output_tokens',0) for r in answers),
            reasoning_tokens=sum(r.get('usage',{}).get('reasoning_output_tokens',0) for r in answers),
            mean_latency_s=statistics.mean(r['latency_s'] for r in answers) if answers else None,
            trace_verified=sum(json.loads((Path(r['trace'])/'request-audit.json').read_text())['tools_empty'] for r in answers))
        if level=='l1':
            summary['correct']=sum(r['correct'] for r in answers)
            summary['accuracy']=summary['correct']/len(answers) if answers else None
            summary['predictions']=dict(collections.Counter(r['pred'] for r in answers))
            labels=['normal','coverage','congestion','interference','slice_imbalance'];f1=[]
            for label in labels:
                tp=sum(r['pred']==label and r['label']==label for r in answers)
                fp=sum(r['pred']==label and r['label']!=label for r in answers)
                fn=sum(r['pred']!=label and r['label']==label for r in answers)
                f1.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
            summary['macro_f1']=sum(f1)/5
        else:
            summary['scoring']='unscored proposals; Mac pinned ns-3 scoring required'
            if any('success' in r for r in answers):raise ValueError('unexpected L2 scoring')
        details.append(summary)
    report=dict(generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        classification='Codex-harness supplemental',complete=len(details)==12 and all(d['complete'] for d in details),
        halted=(root/'HALTED.json').exists(),runs=details,
        failures=[json.loads(s) for p in root.glob('repeat*/l*/*.failures.jsonl') for s in p.read_text().splitlines()])
    stability=[]
    for model in sorted({d['model'] for d in details if d['level']=='l1'}):
        repeat_rows={}
        for repeat in range(1,4):
            p=root/f'repeat{repeat}'/'l1'/f'{model}.jsonl'
            repeat_rows[repeat]={r['id']:r['pred'] for r in (json.loads(s) for s in p.read_text().splitlines())} if p.exists() else {}
        for first,second in ((1,2),(1,3),(2,3)):
            common=set(repeat_rows[first])&set(repeat_rows[second])
            flips=sum(repeat_rows[first][i]!=repeat_rows[second][i] for i in common)
            stability.append(dict(model=model,repeats=[first,second],paired_cases=len(common),parsed_flip_rate=flips/len(common) if common else None))
    report['l1_repeat_stability']=stability
    (root/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# Codex-harness supplemental results','',f'Full suite complete: {report["complete"]}. Halted: {report["halted"]}.',
        '', 'Partial L1 metrics cover completed rows only and are not whole-dataset estimates. L2 proposals are unscored.',
        '', '| Repeat | Level | Model | Completed | L1 accuracy | L1 macro-F1 | Mean seconds |',
        '|---|---|---|---:|---:|---:|---:|']
    for d in details:
        acc=f'{d["accuracy"]:.4f}' if d.get('accuracy') is not None else '—'
        f1=f'{d["macro_f1"]:.4f}' if d.get('macro_f1') is not None else '—'
        latency=f'{d["mean_latency_s"]:.2f}' if d['mean_latency_s'] else '—'
        lines.append(f'| {d["repeat"]} | {d["level"]} | {d["model"]} | {d["completed"]}/{d["expected"]} | {acc} | {f1} | {latency} |')
    lines += ['', 'Temperature, seed and output-token caps are unsupported by this frozen CLI harness. Low reasoning effort is verified in each outgoing request. Exact account model slugs and returned model IDs are saved; immutable service snapshots are not guaranteed. CLI instructions and environment context are disclosed in traces. No API access, monetary cost, local GPU energy, or L2 success is inferred.', '']
    (root/'summary.md').write_text('\n'.join(lines))
    print(json.dumps(dict(complete=report['complete'],halted=report['halted'],completed=sum(d['completed'] for d in details),expected=5040)))

if __name__=='__main__':main()
