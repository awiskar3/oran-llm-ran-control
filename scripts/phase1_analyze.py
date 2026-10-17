#!/usr/bin/env python3
"""Rebuild Phase 1 tables from identified final data; mark partial runs explicitly."""
import argparse
import json
import sys
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from oranllm import stats
from oranllm.llm import load_registry
from oranllm.provenance import digest,file_hash,revision
from oranllm.phase1_metrics import feasible_reference,feasible_reference_gain
from level1_eval import tree_baseline
from phase1_evaluate import registry as full_registry


def load(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def analyze(level, data, directory, out, additional=None):
    items=load(data)
    idkey='qid' if level==0 else 'id'
    ids=[t[idkey] for t in items]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate dataset IDs')
    lookup={t[idkey]:t for t in items}
    gain_eligible={t[idkey]:bool(np.isfinite(t['noop']['value']) and
                              np.isfinite(t['oracle']['best_value']) and
                              t['noop']['value']!=t['oracle']['best_value']) for t in items} if level==2 else {}
    strata={t[idkey]:str(t['difficulty'] if level==0 else
                        (t['label'],t['scenario']['gNbNum']) if level==1 else
                        (t['env_type'],t['intent']['family'])) for t in items}
    refs={}
    reference_predictions={}
    protocol_identities={}
    input_records={}
    floor=.25 if level==0 else .2
    ceiling=1.
    if level==1:
        nuisance_items=[]
        for item in items:
            summary=dict(item['summary'])
            for traffic in ('urllc','embb'):
                ues=[u for u in item['report']['ues'] if u['traffic']==traffic]
                summary[traffic+'_count']=len(ues)
                summary[traffic+'_offered_total']=sum(u['offered_mbps'] for u in ues)
                summary[traffic+'_offered_per_ue']=summary[traffic+'_offered_total']/len(ues)
            nuisance_items.append({**item,'summary':summary})
        traffic_features=[f'{traffic}_{feature}' for traffic in ('urllc','embb')
                          for feature in ('count','offered_total','offered_per_ue')]
        for name,features in [('decision_tree',None),('cell_count',['n_cells']),('ue_count',['n_ues']),
                              ('count_joint',['n_cells','n_ues']),('traffic_only',traffic_features),
                              ('count_and_traffic',['n_cells','n_ues',*traffic_features])]:
            df=tree_baseline(items) if features is None else tree_baseline(nuisance_items,features)
            if name=="decision_tree":
                reference_predictions=dict(zip(df.id,df.correct.astype(float)))
            refs[name]=stats.classification_metrics(df.label.tolist(),df.pred.tolist(),list(dict.fromkeys(t['label'] for t in items)))
        ceiling=refs['decision_tree']['balanced_accuracy']
    if level==2:
        random=np.array([np.mean([c.get('success',False) for c in t['candidates']]) for t in items])
        floor=float(random.mean())
        refs['random_candidate']=dict(success=floor,ci95=stats.stratified_bootstrap(random,[strata[i] for i in ids]))
        ceiling=np.mean([any(c.get('success',False) for c in t['candidates']) for t in items])
        refs['oracle_feasible_ceiling']=float(ceiling)
        refs['gain_reference_note']='Legacy gain uses the best metric value over all candidates, including harmful ones. Additional feasible-reference gain uses the best candidate without guard violations; model harm remains separately reported.'
        refs['best_metric_differs_from_guard_feasible_n']=sum(feasible_reference(t)!=t['oracle']['best_value'] for t in items)
    models={}
    rows=[]
    perstratum=[]
    severity_rows=[]
    factorial_rows=[]
    core_registry=load_registry()
    registry=full_registry()
    paths=sorted([p for directory_name in [directory,*(additional or [])] for p in Path(directory_name).glob('*.jsonl')])
    if len({p.stem for p in paths})!=len(paths):
        raise ValueError('Duplicate model configurations across results directories')
    for path in paths:
        meta=Path(str(path)+'.meta.json')
        if not meta.exists():
            raise ValueError(f'unidentified results: {path}')
        identity=json.loads(meta.read_text())
        if digest(identity['identity'])!=identity['identity_sha256']:
            raise ValueError(f'Identity checksum mismatch: {path}')
        if identity['identity']['dataset_sha256'] != digest(items):
            raise ValueError(f'incompatible results: {path}')
        fields=('dataset_sha256','prompt_sha256','parser','max_tokens','context','temperature','seed')
        protocol_identities[path.stem]={k:identity['identity'][k] for k in fields}
        records=load(path)
        input_records[path.stem]=dict(path=str(path),records_sha256=digest(records),
                                     identity_sha256=identity['identity_sha256'])
        if len({r[idkey] for r in records})!=len(records):
            raise ValueError('duplicate answer IDs')
        byid={r[idkey]:r for r in records}
        extra=set(byid)-set(ids)
        if extra:
            raise ValueError('foreign answer IDs')
        selected=[i for i in ids if i in byid and (level!=2 or ('success' in byid[i] and not byid[i].get('sim_error')))]
        if not selected:
            continue
        rs=[byid[i] for i in selected]
        correct=[bool(r.get('success' if level==2 else 'correct',False)) for r in rs]
        models[path.stem]={i:r for i,r in zip(selected,rs)}
        lo,hi=stats.wilson(sum(correct),len(correct))
        row=dict(model=path.stem,n=len(rs),expected_n=len(ids),complete=len(rs)==len(ids),
                 success_or_accuracy=float(np.mean(correct)),wilson_low=lo,wilson_high=hi,
                 invalid=float(np.mean([not r.get('valid',r.get('pred') is not None) for r in rs])),
                 cut_off=float(np.mean([r['finish_reason']=='length' for r in rs])) if all(r.get('finish_reason') is not None for r in rs) else None,
                 inference_request_s=float(np.mean([r['latency_s'] for r in rs])),
                 output_tokens=float(np.mean([r['completion_tokens'] for r in rs])) if all(r.get('completion_tokens') is not None for r in rs) else None,
                 tier='NVIDIA-CUDA-single-stream' if any(Path(str(path)+suffix).exists()
                      for suffix in ('.gpu.json','.exploratory.json')) else
                      'API-not-hardware-comparable' if identity['identity']['model'].get('provider') else
                      'Apple-Metal-single-stream' if int(identity['identity']['serving']['ngl'])>0 else 'Apple-CPU-single-stream',
                 timing_semantics='request latency; excludes L2 simulation')
        metric=np.mean(correct)
        interval=(lo,hi)
        if level==1:
            labels=list(dict.fromkeys(t['label'] for t in items))
            truth=[lookup[i]['label'] for i in selected]
            pred=[r.get('pred') for r in rs]
            row.update(stats.classification_metrics(truth,pred,labels))
            intervals=stats.classification_bootstrap(truth,pred,labels,[strata[i] for i in selected])
            row.update({f'{k}_ci95':v for k,v in intervals.items()})
            metric=row['balanced_accuracy']
            interval=intervals['balanced_accuracy']
            confusion=pd.crosstab(pd.Series(truth,name='truth'),pd.Series([p or 'INVALID' for p in pred],name='prediction'))
            confusion.to_csv(out/f'l1_confusion_{path.stem}.csv')
        if level==2:
            row.update(gain=float(np.mean([r['gain'] for r in rs])),
                       met=float(np.mean([r.get('met',False) for r in rs])),
                       robust=float(np.mean([r.get('robust',False) for r in rs])),
                       harmed=float(np.mean([bool(r.get('harm')) for r in rs])),
                       met_but_harmed=float(np.mean([r.get('met',False) and bool(r.get('harm')) for r in rs])),
                       copies_example=float(np.mean([r.get('copies_example',False) for r in rs])))
            row['gain_ci95']=stats.stratified_bootstrap([r['gain'] for r in rs],[strata[i] for i in selected])
            feasible_values=[feasible_reference_gain(lookup[i],byid[i]['value']) for i in selected]
            row['feasible_reference_gain']=float(np.mean(feasible_values))
            row['feasible_reference_gain_ci95']=stats.stratified_bootstrap(feasible_values,[strata[i] for i in selected])
            eligible=[i for i in selected if gain_eligible[i]]
            row['gain_semantics']='Legacy capped metric utility with unguarded metric-best reference; infinite-baseline tasks use binary recovery. Feasible-reference gain changes the denominator only; model harm is separately reported.'
            row['finite_baseline_gain_n']=len(eligible)
            row['finite_baseline_gain']=float(np.mean([byid[i]['gain'] for i in eligible])) if eligible else None
            row['finite_baseline_gain_ci95']=stats.stratified_bootstrap([byid[i]['gain'] for i in eligible],
                                        [strata[i] for i in eligible]) if eligible else None
        row.update(headroom=(metric-floor)/(ceiling-floor) if ceiling>floor else None,
                   headroom_ci95=[(v-floor)/(ceiling-floor) for v in interval] if ceiling>floor else None,
                   floor=float(floor),ceiling=float(ceiling),
                   headroom_interval_method='transformed Wilson' if level==0 else 'conditional reference / metric interval')
        if row['complete'] and level!=0:
            floor_vector=[floor]*len(ids) if level!=2 else random
            ceiling_vector=[reference_predictions[i] for i in ids] if level==1 else [ceiling]*len(ids)
            row['headroom_ci95']=stats.headroom_bootstrap(correct,floor_vector,ceiling_vector,[strata[i] for i in ids])
            row['headroom_interval_method']='joint within-stratum empirical bootstrap; fixed observed reference predictions'
        rows.append(row)
        for s in sorted(set(strata[i] for i in selected)):
            outcomes=[correct[j] for j,i in enumerate(selected) if strata[i]==s]
            ci=stats.wilson(sum(outcomes),len(outcomes))
            perstratum.append(dict(model=path.stem,stratum=s,n=len(outcomes),rate=float(np.mean(outcomes)),ci_low=ci[0],ci_high=ci[1]))
        if level==1:
            designs={i:tuple(lookup[i].get('stratum',[lookup[i]['label'],lookup[i]['scenario']['gNbNum'],
                          lookup[i]['scenario']['_load_bin'],lookup[i]['scenario']['_traffic_mix'],lookup[i]['scenario']['_severity']])) for i in selected}
            for design in sorted(set(designs.values())):
                outcomes=[correct[j] for j,i in enumerate(selected) if designs[i]==design]
                ci=stats.wilson(sum(outcomes),len(outcomes))
                factorial_rows.append(dict(model=path.stem,label=design[0],cells=design[1],load_bin=design[2],
                      traffic_mix=design[3],severity=design[4],n=len(outcomes),rate=float(np.mean(outcomes)),ci_low=ci[0],ci_high=ci[1]))
            for label,severity in sorted({(d[0],d[4]) for d in designs.values()}):
                outcomes=[correct[j] for j,i in enumerate(selected) if designs[i][0]==label and designs[i][4]==severity]
                ci=stats.wilson(sum(outcomes),len(outcomes))
                severity_rows.append(dict(model=path.stem,label=label,severity=severity,n=len(outcomes),
                      rate=float(np.mean(outcomes)),ci_low=ci[0],ci_high=ci[1]))
    pairs=[]
    for ft,spec in registry.items():
        base=spec.get('base')
        if ft not in models or base not in models:
            continue
        if protocol_identities[ft]!=protocol_identities[base]:
            raise ValueError(f"incompatible paired protocols: {ft} vs {base}")
        common=[i for i in ids if i in models[ft] and i in models[base]]
        a=[bool(models[base][i].get('success' if level==2 else 'correct')) for i in common]
        b=[bool(models[ft][i].get('success' if level==2 else 'correct')) for i in common]
        p,n01,n10=stats.mcnemar_p(a,b)
        diff=np.asarray(b,dtype=float)-np.asarray(a,dtype=float)
        pair=dict(ft=ft,base=base,n=len(common),complete=len(common)==len(ids),delta=float(diff.mean()),
                  ft_only=n01,base_only=n10,p=p,paired_credible_ci95=stats.paired_bayes(a,b),
                  stratified_bootstrap_ci95=stats.stratified_bootstrap(diff,[strata[i] for i in common]),
                  **stats.mde_summary(len(common),n01+n10))
        pair['comparison_family']='primary-six' if ft in core_registry else 'exploratory-added-domain-pair'
        if level==2:
            gain=[models[ft][i]['gain']-models[base][i]['gain'] for i in common]
            pair.update(gain_delta=float(np.mean(gain)),gain_difference_ci95=stats.stratified_bootstrap(gain,[strata[i] for i in common]))
            feasible_diff=[feasible_reference_gain(lookup[i],models[ft][i]['value'])-
                           feasible_reference_gain(lookup[i],models[base][i]['value']) for i in common]
            pair.update(feasible_reference_gain_delta=float(np.mean(feasible_diff)),
                        feasible_reference_gain_difference_ci95=stats.stratified_bootstrap(feasible_diff,[strata[i] for i in common]))
            eligible=[i for i in common if gain_eligible[i]]
            finite_diff=[models[ft][i]['gain']-models[base][i]['gain'] for i in eligible]
            pair.update(finite_baseline_gain_n=len(eligible),
                        finite_baseline_gain_delta=float(np.mean(finite_diff)) if eligible else None,
                        finite_baseline_gain_difference_ci95=stats.stratified_bootstrap(finite_diff,
                                   [strata[i] for i in eligible]) if eligible else None)
        pairs.append(pair)
    # Fixed preregistered six-pair family, including unavailable comparisons at p=1.
    primary=[p for p in pairs if p['comparison_family']=='primary-six']
    adjusted=stats.holm([p['p'] for p in primary]+[1.]*(6-len(primary)))
    for p,q in zip(primary,adjusted):
        p['holm_p']=q
    exploratory=[p for p in pairs if p['comparison_family']!='primary-six']
    for p,q in zip(exploratory,stats.holm([p['p'] for p in exploratory])):
        p['holm_p']=q
    pd.DataFrame(rows).to_csv(out/f'l{level}_models.csv',index=False)
    pd.DataFrame(pairs).to_csv(out/f'l{level}_pairs.csv',index=False)
    pd.DataFrame(perstratum).to_csv(out/f'l{level}_strata.csv',index=False)
    if level==1:
        pd.DataFrame(severity_rows).to_csv(out/'l1_severity.csv',index=False)
        pd.DataFrame(factorial_rows).to_csv(out/'l1_factorial_strata.csv',index=False)
    result=dict(dataset_sha256=digest(items),n=len(items),references=refs,models=rows,pairs=pairs,
                bootstrap_replicates=10000,seed=1234,
                interpretation='Non-significance is not equivalence. MDE is a planning approximation.',
                paired_interval='Jeffreys Dirichlet posterior equal-tail 95% credible interval',
                analysis_provenance=dict(git_commit=revision(),
                    code_worktree_dirty=bool(subprocess.check_output(['git','status','--porcelain','--','src','scripts','configs','sim'],text=True).strip()),
                    result_inputs=input_records,
                    sources={p:file_hash(p) for p in ['scripts/phase1_analyze.py','src/oranllm/stats.py',
                        'src/oranllm/phase1_metrics.py','src/level1_eval.py','scripts/phase1_screen_sensitivity.py',
                        'configs/models.yaml','configs/phase1_controls.yaml']}))
    if level==1:
        from phase1_screen_sensitivity import analyze as screen_sensitivity
        sensitivity=screen_sensitivity(items,directory)
        (out/'l1_screen_sensitivity.json').write_text(json.dumps(sensitivity,indent=2)+'\n')
    (out/f'l{level}_analysis.json').write_text(json.dumps(result,indent=2))
    (out/f'l{level}_summary.md').write_text(f'# Phase 1 L{level}\n\n'+pd.DataFrame(rows).to_markdown(index=False)+'\n\n'+pd.DataFrame(pairs).to_markdown(index=False)+'\n\n'+result['interpretation']+'\n')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--level',type=int,choices=(0,1,2),required=True)
    ap.add_argument('--data',required=True)
    ap.add_argument('--results',required=True)
    ap.add_argument('--out',default='reports/phase1')
    ap.add_argument('--additional-results',action='append')
    args=ap.parse_args()
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    analyze(args.level,args.data,args.results,out,args.additional_results)


if __name__=='__main__':
    main()
