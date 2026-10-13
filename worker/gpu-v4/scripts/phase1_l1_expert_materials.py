#!/usr/bin/env python3
"""Blinded, targeted L1 validity audit; never manufacture human annotations."""
import argparse
import csv
import io
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from oranllm.scenarios import CLASSES
from oranllm.provenance import digest, file_hash
from oranllm.stats import classification_metrics, wilson
from phase1_evaluate import prompt

FIELDS = ['audit_id', 'diagnosis', 'plausible_causes', 'confidence', 'well_posed', 'rationale']
DIAGNOSES = [*CLASSES, 'indeterminate']
DEFAULT = ROOT / 'data/phase1/l1_expert_audit_v1'


def select(items, flagged, quota=30, seed=1234):
    lookup = {row['id']: row for row in items}
    if len(lookup) != len(items) or not set(flagged) <= set(lookup):
        raise ValueError('Unique source IDs and known flagged IDs required')
    if any(row['label'] not in CLASSES for row in items):
        raise ValueError('Unknown source label')
    rng = random.Random(seed)
    selected = []
    for label in CLASSES:
        pool = sorted((row for row in items if row['label'] == label), key=lambda row: row['id'])
        fixed = [row for row in pool if row['id'] in flagged]
        available = [row for row in pool if row['id'] not in flagged]
        if len(fixed) > quota or len(pool) < quota:
            raise ValueError('Quota cannot include all flagged cases')
        selected.extend(fixed + rng.sample(available, quota - len(fixed)))
    rng.shuffle(selected)
    return selected


def preserve(path, content):
    """Allow identical resume; never overwrite a changed research artifact."""
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError('Existing material differs; use a new version: ' + str(path))
    else:
        with path.open('xb') as stream:
            stream.write(content)


def forms(path, ids):
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError('Unexpected annotation schema')
        rows = list(reader)
    if any(set(row) != set(FIELDS) or any(not isinstance(v, str) for v in row.values())
           for row in rows):
        raise ValueError('Annotation rows must have exactly six text fields')
    if len(rows) != len(ids) or {r['audit_id'] for r in rows} != set(ids):
        raise ValueError('Duplicate, missing or foreign annotation ID')
    completed = []
    for row in rows:
        if not any(row[k].strip() for k in FIELDS[1:]):
            continue
        diagnosis = row['diagnosis'].strip()
        plausible = [s.strip() for s in row['plausible_causes'].split(';') if s.strip()]
        if (diagnosis not in DIAGNOSES or len(set(plausible)) != len(plausible)
                or any(s not in CLASSES for s in plausible)
                or (diagnosis != 'indeterminate' and diagnosis not in plausible)
                or row['confidence'].strip() not in ('1', '2', '3', '4', '5')
                or row['well_posed'].strip() not in ('yes', 'no', 'uncertain')
                or not row['rationale'].strip()):
            raise ValueError('Incomplete or inconsistent human annotation: ' + row['audit_id'])
        completed.append({**row, 'diagnosis': diagnosis})
    return dict(n=len(rows),completed=len(completed),status='PENDING' if not completed else
                'COMPLETE' if len(completed) == len(rows) else 'PARTIAL'), completed


def prepare(out):
    main_path = ROOT / 'data/phase1/l1_v2.jsonl'
    boundary_path = ROOT / 'data/phase1/l1_stress_borderline.jsonl'
    validation_path = ROOT / 'reports/phase1/l1_dataset_validation.json'
    main = [json.loads(line) for line in main_path.read_text().splitlines()]
    boundary = [json.loads(line) for line in boundary_path.read_text().splitlines()]
    validation = json.loads(validation_path.read_text())
    if len(main) != 600 or validation['dataset_sha256'] != digest(main) or validation['errors']:
        raise ValueError('Frozen validated main dataset required')
    flagged = {r['id'] for r in validation['symptom_screen_overlaps']}
    if len(flagged) != 29:
        raise ValueError('Reviewed 29-case overlap inventory changed')
    selected = [('main', row) for row in select(main, flagged)]
    sentinels = {'stress-borderline-43', 'stress-borderline-91'}
    selected += [('borderline', row) for row in boundary if row['id'] in sentinels]
    if len(selected) != 152:
        raise ValueError('150 main cases plus two rounding sentinels required')
    random.Random(20261008).shuffle(selected)
    blind = []
    reference = []
    for index, (split, item) in enumerate(selected, 1):
        key = f'A{index:03d}'
        blind.append(dict(audit_id=key,displayed_prompt=prompt(item,1)))
        reference.append(dict(audit_id=key,split=split,source_id=item['id'],
            intended_cause=item['label'],overlap_flag=item['id'] in flagged,
            rounding_sentinel=item['id'] in sentinels,scenario=item['scenario'],
            report=item['report'],summary=item['summary']))
    out.mkdir(parents=True,exist_ok=True)
    for name, rows in [('blind_items.jsonl', blind),('private_reference.jsonl', reference)]:
        preserve(out/name, ''.join(json.dumps(r)+'\n' for r in rows).encode())
    manifest = dict(n=152,main_n=150,main_per_class=30,overlap_n=29,borderline_n=2,
        seed=1234,shuffle_seed=20261008,source_datasets_sha256={str(main_path.relative_to(ROOT)):digest(main),
            str(boundary_path.relative_to(ROOT)):digest(boundary)},
        source_files_sha256={str(p.relative_to(ROOT)):file_hash(p) for p in
            [main_path,boundary_path,validation_path,Path(__file__),ROOT/'scripts/phase1_evaluate.py',
             ROOT/'src/level1_eval.py',ROOT/'src/oranllm/kpm.py']},
        protected_material_sha256={name:file_hash(out/name) for name in ('blind_items.jsonl','private_reference.jsonl')},
        annotation_fields=FIELDS,diagnoses=DIAGNOSES,
        selection='30 main cases per gold class, including all 29 necessary-screen overlaps; two targeted rounding sentinels. Targeted sample, not a prevalence or unbiased population-error estimate.',
        status='Human review pending; no human diagnoses or adjudication generated.')
    preserve(out/'manifest.json', (json.dumps(manifest,indent=2)+'\n').encode())
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer,fieldnames=FIELDS);writer.writeheader()
    writer.writerows(dict(audit_id=row['audit_id']) for row in blind)
    for rater in ('rater1.csv','rater2.csv'):
        # Existing human edits are deliberately preserved, never blanked on resume.
        if not (out/rater).exists():
            preserve(out/rater,buffer.getvalue().encode())
    return validate(out)


def validate(out):
    manifest = json.loads((out/'manifest.json').read_text())
    if (manifest['n'] != 152 or manifest['annotation_fields'] != FIELDS
            or manifest['diagnoses'] != DIAGNOSES
            or set(manifest['protected_material_sha256']) != {'blind_items.jsonl', 'private_reference.jsonl'}):
        raise ValueError('Unsupported audit manifest schema')
    for name, sha in manifest['source_files_sha256'].items():
        if file_hash(ROOT/name) != sha:
            raise ValueError('Source drift: '+name)
    for name, sha in manifest['protected_material_sha256'].items():
        if file_hash(out/name) != sha:
            raise ValueError('Audit material drift: '+name)
    ids = [json.loads(line)['audit_id'] for line in (out/'blind_items.jsonl').read_text().splitlines()]
    if len(ids) != manifest['n'] or len(set(ids)) != len(ids):
        raise ValueError('Material membership mismatch')
    statuses = {rater:forms(out/rater,ids)[0] for rater in ('rater1.csv','rater2.csv')}
    return dict(materials='PASS',raters=statuses,interpretation='Material validation supplies no human judgments.')


def analyze(out):
    validate(out)
    ids = [json.loads(line)['audit_id'] for line in (out/'blind_items.jsonl').read_text().splitlines()]
    rows = [forms(out/rater,ids) for rater in ('rater1.csv','rater2.csv')]
    if any(status['status'] != 'COMPLETE' for status,_ in rows):
        raise ValueError('Complete independent human annotations required; no inferred labels')
    raters = [{r['audit_id']:r for r in annotations} for _,annotations in rows]
    first = [raters[0][key]['diagnosis'] for key in ids]
    second = [raters[1][key]['diagnosis'] for key in ids]
    agreement = sum(a == b for a,b in zip(first,second))
    return dict(n=len(ids),diagnosis_agreement=agreement/len(ids),agreement_wilson95=wilson(agreement,len(ids)),
        cohen_kappa=classification_metrics(first,second,DIAGNOSES)['kappa'],
        disagreements=[key for key,a,b in zip(ids,first,second) if a != b],
        annotation_sha256={rater:file_hash(out/rater) for rater in ('rater1.csv','rater2.csv')},
        interpretation='Targeted-sample inter-rater agreement only. Not a population gold-error estimate or adjudicated label set. Preserve primary labels and seek explicit adjudication before any common model sensitivity.')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=DEFAULT)
    parser.add_argument('--analyze',action='store_true');parser.add_argument('--validate',action='store_true')
    args=parser.parse_args()
    result=analyze(args.root) if args.analyze else validate(args.root) if args.validate else prepare(args.root)
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
