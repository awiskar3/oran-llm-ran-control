#!/usr/bin/env python3
"""Fail-closed dataset validation with exact nuisance contingency tables."""
import argparse
import collections
import json
import math
import itertools
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm import kpm,intents,scenarios,sim
from oranllm.provenance import digest


def validate_l1(rows,expected=600):
    errors=[];labels=collections.Counter(r['label'] for r in rows)
    if len(rows)!=expected or set(labels)!=set(scenarios.CLASSES) or len(set(labels.values()))!=1:
        errors.append('incorrect total/class balance')
    tables={}
    features=['gNbNum','ueNumPergNb','urllcShare','lambdaUll','lambdaBe','packetSizeUll','packetSizeBe','simTime','appStartTime']
    for feature in features:
        counts={label:collections.Counter(str(r['scenario'][feature]) for r in rows if r['label']==label) for label in scenarios.CLASSES}
        if any(c!=counts['normal'] for c in counts.values()):
            errors.append('nuisance imbalance: '+feature)
        tables[feature]=counts
    joint={label:collections.Counter(str(tuple(r['scenario'][f] for f in features)) for r in rows if r['label']==label) for label in scenarios.CLASSES}
    if any(c!=joint['normal'] for c in joint.values()):
        errors.append('joint nuisance imbalance')
    factorial=collections.Counter(tuple(r['stratum']) for r in rows)
    if expected==600:
        required=collections.Counter({cell:5 for cell in itertools.product(scenarios.CLASSES,(2,3),range(3),range(2),range(2))})
        if factorial!=required:
            errors.append('incorrect factorial/severity quotas')
    screen_overlaps=[]
    observed_traffic={label:collections.Counter() for label in scenarios.CLASSES}
    for row in rows:
        p=row['scenario']
        design=[row['label'],p['gNbNum'],p['_load_bin'],p['_traffic_mix'],p['_severity']]
        if row['stratum']!=design or p['ueNumPergNb']!=(4,8,12)[p['_load_bin']] or p['urllcShare']!=(.25,.75)[p['_traffic_mix']]:
            errors.append('inconsistent recorded design: '+row['id'])
        summ=kpm.summary(row['report'])
        matches=[label for label in scenarios.CLASSES if kpm.symptoms_match(label,summ)]
        if matches!=[row['label']]:
            screen_overlaps.append(dict(id=row['id'],label=row['label'],matching_screens=matches))
        if not kpm.symptoms_match(row['label'],summ):
            errors.append('invisible label: '+row['id'])
        if summ['n_cells'] != row['scenario']['gNbNum']:
            errors.append('observed cell-count mismatch: '+row['id'])
        if summ['n_ues'] != row['scenario']['gNbNum']*row['scenario']['ueNumPergNb']:
            errors.append('observed UE-count mismatch: '+row['id'])
        observed_urllc=sum(u['traffic']=='urllc' for u in row['report']['ues'])
        if observed_urllc!=p['gNbNum']*round(p['ueNumPergNb']*p['urllcShare']):
            errors.append('observed slice-count mismatch: '+row['id'])
        observed=[summ['n_cells'],summ['n_ues']]
        if not all(isinstance(u.get('offered_mbps'),(int,float)) and math.isfinite(u['offered_mbps'])
                   and u['offered_mbps']>0 for u in row['report']['ues']):
            errors.append('invalid realized offered load: '+row['id'])
        else:
            for traffic in ('urllc','embb'):
                ues=[u for u in row['report']['ues'] if u['traffic']==traffic]
                observed.extend([len(ues),round(sum(u['offered_mbps'] for u in ues),6)])
            observed_traffic[row['label']][str(tuple(observed))]+=1
        configured_per_cell=round(row['scenario']['ueNumPergNb']*row['scenario']['urllcShare'])
        # Strongest-cell attachment can redistribute UEs. Record observed slice
        # composition separately; do not mistake intended topology for attachment.
        row.setdefault('_validation',{})['configured_urllc_ues_per_cell']=configured_per_cell
    if any(c!=observed_traffic['normal'] for c in observed_traffic.values()):
        errors.append('realized traffic joint nuisance imbalance')
    return dict(errors=errors,symptom_screen_overlaps=screen_overlaps,
                symptom_screen_overlap_n=len(screen_overlaps),
                screen_note='Necessary visibility screens are not mutually exclusive root-cause gold labels; intended mechanism labels are retained. Overlap sensitivity must apply uniformly across models.',
                observed_traffic_joint_table=observed_traffic,
                observed_traffic_fields=['observed_cells','observed_ues','urllc_count','urllc_offered_mbps','embb_count','embb_offered_mbps'],
                offered_load_comparison_precision_mbps=1e-6,nuisance_tables=tables,joint_nuisance_table=joint,class_counts=labels,
                factorial_counts={str(k):v for k,v in factorial.items()},
                note='Intended cell/slice composition is controlled; attachment-induced differences are diagnostic consequences.')


def l2_stratum_inventory(strata):
    supported={e:set(intents.families_for(e,'urllc'))|set(intents.families_for(e,'embb'))
               for e in intents.FAMILIES_FOR_ENV}
    return dict(structural_zeros=[(e,f) for e in supported for f in intents.FAMILIES if f not in supported[e]],
                unobserved_supported_strata=[(e,f) for e in supported for f in sorted(supported[e]) if not strata[(e,f)]],
                sparse_strata={str((e,f)):strata[(e,f)] for e in supported for f in sorted(supported[e]) if strata[(e,f)]<20},
                structural_zero_definition='Disallowed by the prespecified environment/intent taxonomy; a missing supported stratum is not evidence of infeasibility.')


def validate_l2(rows,expected=240):
    errors=[];strata=collections.Counter((r['env_type'],r['intent']['family']) for r in rows)
    envs=collections.Counter(r['env_type'] for r in rows)
    if len(rows)!=expected or len(envs)!=4 or set(envs.values())!={expected//4}:
        errors.append('incorrect total/environment quotas')
    for row in rows:
        fam=row['intent']['family']
        if fam not in intents.families_for(row['env_type'],row['starved_slice']):
            errors.append('unsupported intent: '+row['id'])
        if row['oracle']['n_errors'] or row['oracle']['n_configs']!=len(row['candidates']) or not any(
                c.get('robust') and c.get('success') and not c.get('harm') for c in row['candidates']):
            errors.append('incomplete/infeasible oracle: '+row['id'])
        if len(row['noise']['probe_values'])!=len(intents.NOISE_SHIFTS_MS) or row['noise']['shifts_ms']!=intents.NOISE_SHIFTS_MS:
            errors.append('incomplete noise probes: '+row['id'])
        if not math.isfinite(row['noise']['margin']) or row['noise']['margin']<=0:
            errors.append('invalid noise margin: '+row['id'])
        if not intents.robust_fails(row['intent'],row['noop']['report'],row['noise']['margin']):
            errors.append('no-op not robustly degraded: '+row['id'])
        if any(sim.validate_knobs(c['knobs'],row['env']['gNbNum']) for c in row['candidates']):
            errors.append('invalid candidate controls: '+row['id'])
    if len({r['env']['RngRun'] for r in rows})!=len(rows) or len({digest(r['env']) for r in rows})!=len(rows):
        errors.append('duplicate environment/RNG run identity')
    return dict(errors=errors,strata={str(k):v for k,v in strata.items()},environment_counts=envs,
                **l2_stratum_inventory(strata))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--level',type=int,choices=(1,2),required=True)
    ap.add_argument('--data',required=True);ap.add_argument('--expected',type=int)
    args=ap.parse_args();rows=[json.loads(s) for s in Path(args.data).read_text().splitlines()]
    expected=args.expected or (600 if args.level==1 else 240)
    original_hash=digest(rows)
    report=(validate_l1 if args.level==1 else validate_l2)(rows,expected)
    if len({r['id'] for r in rows})!=len(rows) or len({r['seed'] for r in rows})!=len(rows):
        # L2 seeds can overlap between environment types, but environment identity cannot.
        if len({r['id'] for r in rows})!=len(rows) or (args.level==1 and len({r['seed'] for r in rows})!=len(rows)):
            report['errors'].append('duplicate item/seed identity')
    report.update(n=len(rows),dataset_sha256=original_hash,complete=not report['errors'])
    out=Path('reports/phase1')/f'l{args.level}_dataset_validation.json'
    out.write_text(json.dumps(report,indent=2))
    print(json.dumps(dict(n=len(rows),complete=report['complete'],errors=report['errors']),indent=2))
    if report['errors']:
        raise ValueError('dataset failed validation')


if __name__=='__main__':
    main()
