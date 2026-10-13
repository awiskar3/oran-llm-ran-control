#!/usr/bin/env python3
"""Prepare blind two-rater audit; analyze only actual, complete human labels."""
import argparse
import json
import math
import sys
from pathlib import Path
import pandas as pd
from sklearn.metrics import cohen_kappa_score
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from oranllm.stats import wilson,mcnemar_p,holm,paired_bayes,stratified_bootstrap
from oranllm.provenance import file_hash,digest
from oranllm.llm import load_registry


def validate_materials(root=Path('data/phase1/audit'),source=Path('data/phase1/l0_subset.jsonl')):
    """Check actual prepared sample/forms without creating human judgments."""
    dataset=pd.read_json(source,lines=True)
    if len(dataset)!=450 or dataset.qid.duplicated().any():
        raise ValueError('Frozen 450-item evaluated source required')
    expected=pd.concat([g.sample(40,random_state=1234) for _,g in dataset.groupby('difficulty')]).sort_values('qid')
    items=[json.loads(s) for s in (root/'items.jsonl').read_text().splitlines()]
    expected_items=json.loads(expected.to_json(orient='records'))
    manifest=json.loads((root/'manifest.json').read_text())
    if (len(items)!=120 or digest(items)!=digest(expected_items) or manifest.get('n')!=120 or
        manifest.get('seed')!=1234 or manifest.get('source_sha256')!=file_hash(source) or
        manifest.get('items_sha256')!=file_hash(root/'items.jsonl')):
        raise ValueError('Audit materials disagree with frozen stratified sample/manifest')
    forms={}
    for name in ('rater1','rater2'):
        path=root/f'{name}.csv';frame=pd.read_csv(path).fillna('')
        if (not {'qid','verdict','correct_option','evidence','notes'}.issubset(frame.columns) or
            len(frame)!=120 or frame.qid.duplicated().any() or set(frame.qid)!=set(expected.qid)):
            raise ValueError('Audit rater form schema/membership mismatch')
        blank=int((frame.verdict=='').sum())
        forms[name]=dict(sha256=file_hash(path),blank_verdicts=blank,
            state='PENDING' if blank else 'POPULATED_REQUIRES_ANNOTATION_ANALYSIS')
    return dict(materials_validated=True,n=120,difficulty_counts=expected.difficulty.value_counts().to_dict(),
        source_sha256=file_hash(source),items_sha256=file_hash(root/'items.jsonl'),forms=forms,
        validator_source_sha256=file_hash(__file__),
        interpretation='Material/schema validation only; no human annotations or audited accuracy inferred.')


def option(value):
    if value=='':
        return None
    try:
        parsed=float(value)
    except (TypeError,ValueError):
        raise ValueError('Human correct_option must be a 0-based integer') from None
    if not math.isfinite(parsed) or not parsed.is_integer():
        raise ValueError('Human correct_option must be a 0-based integer')
    return int(parsed)


def validate_annotations(frame,items):
    ids=[r['qid'] for r in items];lookup={r['qid']:r for r in items}
    required={'qid','verdict','correct_option','evidence','notes'}
    if not items or not required.issubset(frame.columns) or frame.qid.duplicated().any() or set(frame.qid)!=set(ids):
        raise ValueError('Unique complete human annotation IDs and schema required')
    if not frame.verdict.isin(['correct','wrong','ambiguous']).all():
        raise ValueError('Complete actual human verdicts required')
    if not frame.evidence.astype(str).str.strip().str.len().ge(5).all():
        raise ValueError('Each human verdict requires supporting evidence')
    result=frame[['qid','verdict','correct_option','evidence','notes']].copy().set_index('qid').loc[ids]
    result['correct_option']=result['correct_option'].astype(object)
    for qid,r in result.iterrows():
        item=lookup[qid];selected=option(r.correct_option)
        if selected is not None and not 0<=selected<len(item['choices']):
            raise ValueError('Human correct_option is outside the item choices')
        if r.verdict=='correct' and selected is None:
            raise ValueError('Correct human verdict requires correct_option')
        if r.verdict=='correct' and selected!=item['answer']:
            raise ValueError('Correct verdict conflicts with the supplied benchmark option')
        if r.verdict=='wrong' and selected==item['answer']:
            raise ValueError('Wrong verdict must identify a different defensible option; use ambiguous for unresolved cases')
    return result


def audit_summary(a,b,items):
    a=validate_annotations(a,items);b=validate_annotations(b,items)
    flags=(a.verdict!='correct')|(b.verdict!='correct')
    disagreement=[i for i in a.index if a.loc[i,'verdict']!=b.loc[i,'verdict'] or
                  option(a.loc[i,'correct_option'])!=option(b.loc[i,'correct_option'])]
    # Kappa is undefined when both raters use the same single category.
    constant=len(set(a.verdict)|set(b.verdict))==1
    kappa=None if constant else float(cohen_kappa_score(a.verdict,b.verdict))
    out=dict(n=len(items),flagged_qids=a.index[flags].tolist(),flagged_rate=float(flags.mean()),
        flagged_wilson=wilson(int(flags.sum()),len(items)),agreement=float((a.verdict==b.verdict).mean()),
        kappa=kappa,kappa_note='Undefined: no variation in either rater' if constant else None,
        policy='conservative union; verdict or proposed-option disagreements require adjudication; unaudited items retained',
        disagreement_qids=disagreement,rater_rates={})
    for name,frame in [('rater1',a),('rater2',b)]:
        out['rater_rates'][name]={v:dict(n=int((frame.verdict==v).sum()),rate=float((frame.verdict==v).mean()),
            ci95=wilson(int((frame.verdict==v).sum()),len(items))) for v in ('correct','wrong','ambiguous')}
    return a,b,out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--analyze', action='store_true')
    ap.add_argument('--validate-materials',action='store_true')
    ap.add_argument('--results',help='Optional identified L0 results directory for conservative filtered sensitivity tables')
    ap.add_argument('--additional-results',action='append',default=[])
    args=ap.parse_args()
    root=Path('data/phase1/audit')
    root.mkdir(parents=True,exist_ok=True)
    if args.validate_materials:
        report=validate_materials(root)
        Path('reports/phase1/audit_materials_validation.json').write_text(json.dumps(report,indent=2)+'\n')
        return
    if not args.analyze:
        df=pd.read_json('data/phase1/l0_subset.jsonl',lines=True)
        audit=pd.concat([g.sample(40,random_state=1234) for _,g in df.groupby('difficulty')]).sort_values('qid')
        audit.to_json(root/'items.jsonl',orient='records',lines=True)
        blank=audit[['qid']].assign(verdict='',correct_option='',evidence='',notes='')
        for r in (1,2):
            p=root/f'rater{r}.csv'
            if not p.exists():
                blank.to_csv(p,index=False)
        (root/'manifest.json').write_text(json.dumps(dict(n=120,seed=1234,source_sha256=file_hash('data/phase1/l0_subset.jsonl'),
                                                        items_sha256=file_hash(root/'items.jsonl')),indent=2))
        return
    a=pd.read_csv(root/'rater1.csv').fillna('')
    b=pd.read_csv(root/'rater2.csv').fillna('')
    items=[json.loads(s) for s in (root/'items.jsonl').read_text().splitlines()]
    manifest=json.loads((root/'manifest.json').read_text())
    if manifest['n']!=len(items) or len(items)!=120 or manifest['items_sha256']!=file_hash(root/'items.jsonl') or manifest['source_sha256']!=file_hash('data/phase1/l0_subset.jsonl'):
        raise ValueError('Audit material or source identity mismatch')
    a,b,out=audit_summary(a,b,items)
    out['provenance']={str(path):file_hash(path) for path in [root/'items.jsonl',root/'rater1.csv',root/'rater2.csv',Path(__file__)]}
    disagreements=out['disagreement_qids']
    adjudication=root/'adjudication.csv'
    if not adjudication.exists():
        pd.DataFrame(dict(qid=disagreements,verdict='',correct_option='',evidence='',notes='')).to_csv(adjudication,index=False)
    out['provenance'][str(adjudication)]=file_hash(adjudication)
    out['adjudication_status']='PENDING' if disagreements else 'NOT_REQUIRED_UNANIMOUS'
    final=a.copy()
    if disagreements:
        adjudicated=pd.read_csv(adjudication).fillna('')
        if not adjudicated.empty and (adjudicated.verdict.astype(str).str.strip()!='').any():
            subset=[r for r in items if r['qid'] in disagreements]
            try:
                resolved=validate_annotations(adjudicated,subset)
            except ValueError as error:
                out['adjudication_validation_error']=str(error)
            else:
                final.loc[disagreements]=resolved.loc[disagreements]
                out['adjudication_status']='COMPLETE'
    if out['adjudication_status']!='PENDING':
        out['final_audit_rates']={v:dict(n=int((final.verdict==v).sum()),rate=float((final.verdict==v).mean()),
            wilson95=wilson(int((final.verdict==v).sum()),len(items))) for v in ('correct','wrong','ambiguous')}
        out['final_audit_policy']='Unanimous independent ratings plus human adjudication of verdict/option disagreements; wrong is the estimated item-error rate, ambiguous remains separate.'
    if args.results:
        flagged=set(out['flagged_qids']); tables=[]; runs={}
        dataset=[json.loads(s) for s in Path('data/phase1/l0_subset.jsonl').read_text().splitlines()]
        expected_ids={r['qid'] for r in dataset}
        retained_ids=[r['qid'] for r in dataset if r['qid'] not in flagged]
        strata={r['qid']:str(r['difficulty']) for r in dataset}
        paths=[p for directory in [args.results,*args.additional_results] for p in sorted(Path(directory).glob('*.jsonl'))]
        if len({p.stem for p in paths})!=len(paths):
            raise ValueError('Duplicate model configurations across audit result directories')
        for path in paths:
            meta=json.loads(Path(str(path)+'.meta.json').read_text())
            if digest(meta['identity'])!=meta['identity_sha256'] or meta['identity']['dataset_sha256']!=digest(dataset):
                raise ValueError('Audit and evaluated dataset identity mismatch')
            records=[json.loads(s) for s in path.read_text().splitlines() if s.strip()]
            if len(records)!=len(expected_ids) or {r['qid'] for r in records}!=expected_ids:
                raise ValueError('Complete unique L0 results required for audit sensitivity analysis')
            retained=[r for r in records if r['qid'] not in flagged]
            runs[path.stem]={r['qid']:r for r in retained}
            if not retained:
                continue
            n=sum(bool(r['correct']) for r in retained)
            lo,hi=wilson(n,len(retained))
            tables.append(dict(model=path.stem,n=len(retained),correct=n,accuracy=n/len(retained),
                               wilson_low=lo,wilson_high=hi,dataset_identity=meta['identity']['dataset_sha256']))
        pd.DataFrame(tables).to_csv(root/'conservative_filtered_results.csv',index=False)
        pairs=[]
        for ft,spec in load_registry().items():
            base=spec.get('base')
            if ft not in runs or base not in runs:
                continue
            first=[bool(runs[base][i]['correct']) for i in retained_ids]
            second=[bool(runs[ft][i]['correct']) for i in retained_ids]
            p,b,c=mcnemar_p(first,second)
            differences=[int(y)-int(x) for x,y in zip(first,second)]
            pairs.append(dict(ft=ft,base=base,n=len(retained_ids),delta=sum(differences)/len(differences),
                              ft_only=b,base_only=c,p=p,paired_credible_ci95=paired_bayes(first,second),
                              bootstrap_ci95=stratified_bootstrap(differences,[strata[i] for i in retained_ids])))
        adjusted=holm([r['p'] for r in pairs]+[1.]*(6-len(pairs)))
        for row,p in zip(pairs,adjusted):
            row['holm_p']=p
        pd.DataFrame(pairs).to_csv(root/'conservative_filtered_pairs.csv',index=False)
    (root/'analysis.json').write_text(json.dumps(out,indent=2))


if __name__=='__main__':
    main()
