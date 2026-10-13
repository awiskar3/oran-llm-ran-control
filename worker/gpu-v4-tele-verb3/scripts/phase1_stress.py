#!/usr/bin/env python3
"""Independent low-prevalence, borderline and counterfactual combined-fault sets."""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import scenarios,sim,kpm
from oranllm.provenance import digest,file_hash


def margin(label,s):
    if label=='congestion':
        return min((.9-s['urllc_thr_ratio'])/.1,(.9-s['embb_thr_ratio'])/.1,(s['sinr']-15)/10)
    if label=='coverage':
        return min((-115-s['rsrp'])/10,(10-s['sinr'])/10,(.95-min(s['urllc_thr_ratio'],s['embb_thr_ratio']))/.1)
    if label=='interference':
        return min((10-s['nbr_gap'])/10,(s['bler']-.08)/.08,(s['rsrp']+110)/10,
                   max((.99-min(s['urllc_thr_ratio'],s['embb_thr_ratio']))/.01,
                       (max(s['urllc_delay'],s['embb_delay'])-5)/5))
    return min((s['sinr']-15)/10,(.9-min(s['urllc_thr_ratio'],s['embb_thr_ratio']))/.1,
               (max(s['urllc_thr_ratio'],s['embb_thr_ratio'])-.97)/.03)


def boundary_search(label, scenario, evaluate=None, steps=12):
    """Search a fixed-seed physical axis; final acceptance always uses KPM rules.

    Search is a proposal mechanism, not a monotonicity claim about the simulator.
    Every measured proposal is recorded, including rejected boundary crossings.
    """
    evaluate = evaluate or (lambda p: sim.run_retry(scenarios.sim_params(p)))
    history=[]
    if label=='interference':
        low,high=.2*scenario['interSiteDistance'],.55*scenario['interSiteDistance']
        def proposal(value):
            return {**scenario,'ueDistance':value}
    elif label=='coverage':
        low,high=20.,46.
        def proposal(value):
            return {**scenario,'totalTxPower':value}
    else:
        low,high=2e6,20e6
        def proposal(value):
            p=dict(scenario)
            if label=='congestion':
                p.update(bandwidthBand1=value,bandwidthBand2=value)
            else:
                p['bandwidthBand1' if p['_starved_slice']=='urllc' else 'bandwidthBand2']=value
            return p
    for _ in range(steps):
        value=(low+high)/2
        p=proposal(value);r=evaluate(p);s=kpm.summary(r);m=margin(label,s)
        visible=kpm.symptoms_match(label,s)
        history.append(dict(axis_value=value,summary=s,visible=visible,margin=m,
                            simulation_params=scenarios.sim_params(p)))
        if visible and 0<=m<=.25:
            return p,r,history
        # Higher power/capacity moves toward the healthy side on this axis.
        # A negative margin signals a crossed boundary, even if other rules fail.
        if (m<.125) != (label=='interference'):
            high=value
        else:
            low=value
    return None,None,history


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--split',choices=('prevalence','borderline','combined'),required=True)
    ap.add_argument('--workers',type=int,default=4);ap.add_argument('--attempts',type=int,default=100)
    ap.add_argument('--out',type=Path,help='Explicit new pilot path; identity mismatches fail safely')
    ap.add_argument('--smoke',action='store_true',help='Separate pilot output; never replaces a full stress experiment')
    args=ap.parse_args();path=Path(f'data/phase1/l1_stress_{args.split}.jsonl') if not args.smoke else Path(f'data/phase1/pilots/stress_smoke/{args.split}.jsonl')
    path=args.out or path
    path.parent.mkdir(parents=True,exist_ok=True)
    identity=dict(split=args.split,attempts=args.attempts,sampler=file_hash('src/oranllm/scenarios.py'),
                  stress_source=file_hash(__file__),simulator=file_hash(sim.binary()),smoke=args.smoke)
    meta=Path(str(path)+'.generation.json')
    if meta.exists() and json.loads(meta.read_text())!=identity:
        raise ValueError('stress generation identity mismatch')
    meta.write_text(json.dumps(identity,indent=2))
    done={r['id'] for r in [json.loads(s) for s in path.read_text().splitlines()]} if path.exists() else set()
    n=300 if args.split=='prevalence' else 96 if args.split=='borderline' else 60
    indices=([0,270,271,272,273] if args.split=='prevalence' else list(range(4 if args.split=='borderline' else 2))) if args.smoke else list(range(n))
    n=len(indices)
    faults=[c for c in scenarios.CLASSES if c!='normal']
    def job(i):
        tid=f'stress-{args.split}-{i}'
        if tid in done:
            return tid,None
        label='normal' if args.split=='prevalence' and i<270 else faults[i%4]
        searches=[]
        for attempt in range(args.attempts):
            seed=5000000+('prevalence','borderline','combined').index(args.split)*100000+i*args.attempts+attempt
            p=scenarios.sample_v2(label,seed,2+(i//4)%2,(i//8)%3,(i//24)%2,(i//48)%2,
                                  starved_slice=('urllc','embb')[(i//4)%2])
            if args.split=='borderline':
                old=scenarios.sample(label,seed)
                # Scan near original visibility boundaries; preserve balanced nuisances.
                if label=='coverage':
                    for key in ('totalTxPower','ueDistance','ueAreaSize','interSiteDistance','bandwidthBand1','bandwidthBand2'):
                        p[key]=old[key]
            labels=[label]
            counterfactuals={}
            search_history=[]
            if args.split=='combined':
                labels=['coverage','congestion']
                p=scenarios.sample_v2('coverage',seed,2+i%2,(i//2)%3,(i//6)%2,1)
                p.update(bandwidthBand1=3.5e6,bandwidthBand2=3.5e6,numerologyBwp1=0,numerologyBwp2=0)
                radio_fixed={**p,'ueDistance':3,'ueAreaSize':2,'totalTxPower':46,'interSiteDistance':300}
                capacity_fixed={**p,'bandwidthBand1':40e6,'bandwidthBand2':80e6}
                both_fixed={**radio_fixed,'bandwidthBand1':40e6,'bandwidthBand2':80e6}
                rs=sim.run_many([scenarios.sim_params(x) for x in (p,radio_fixed,capacity_fixed,both_fixed)],workers=1)
                if any('error' in r for r in rs):
                    raise RuntimeError('transient combined-fault simulation failure')
                r=rs[0]
                for name,report,cause in zip(('radio_fixed','capacity_fixed','both_fixed'),rs[1:],('congestion','coverage','normal')):
                    counterfactuals[name]=dict(report=report,expected=cause,visible=kpm.symptoms_match(cause,kpm.summary(report)))
                if not all(c['visible'] for c in counterfactuals.values()):
                    continue
            elif args.split=='borderline':
                p,r,search_history=boundary_search(label,p)
                searches.append(dict(seed=seed,proposals=search_history,accepted=p is not None))
                search_dir=Path(str(path)+'.searches');search_dir.mkdir(exist_ok=True)
                (search_dir/f'{tid}.json').write_text(json.dumps(searches,indent=2))
                if p is None:
                    continue
            else:
                r=sim.run_retry(scenarios.sim_params(p))
            s=kpm.summary(r)
            visible=kpm.symptoms_match('coverage' if args.split=='combined' else label,s)
            if not visible or (args.split=='borderline' and not 0<=margin(label,s)<=.25):
                continue
            return tid,dict(id=tid,label=label if args.split!='combined' else None,labels=labels,seed=seed,
                            scenario=p,summary=s,report=r,split=args.split,counterfactuals=counterfactuals,
                            boundary_search=search_history,
                            margin=margin(label,s) if args.split=='borderline' else None)
        return tid,False
    missing=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for tid,row in pool.map(job,indices):
            if row is False:
                missing.append(tid)
            elif row is not None:
                with path.open('a') as f:
                    f.write(json.dumps(row)+'\n')
                print(tid,flush=True)
    rows=[json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
    Path(str(path)+'.validation.json').write_text(json.dumps(dict(n=len(rows),expected=n,missing=missing,
        complete=len(rows)==n,dataset_sha256=digest(rows)),indent=2))
    if missing:
        raise RuntimeError('stress quotas unfilled; do not hide infeasible cases')


if __name__=='__main__':
    main()
