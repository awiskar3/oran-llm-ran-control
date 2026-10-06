#!/usr/bin/env python3
"""Resumable exact-quota L1 factorial generator; incomplete runs fail loudly."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import itertools
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from oranllm import scenarios, sim, kpm
from oranllm.provenance import digest, file_hash, revision


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='data/phase1/l1_v2.jsonl')
    ap.add_argument('--replicates', type=int, default=5)
    ap.add_argument('--attempts', type=int, default=100)
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    design = dict(generator_source=file_hash(__file__), replicates=args.replicates, attempts=args.attempts, sampler=file_hash('src/oranllm/scenarios.py'),
                  simulator=file_hash(sim.binary()), simulator_source=file_hash(__import__('os').environ.get('SIM_SOURCE','sim/oran-kpm-scenario.cc')), version='phase1-v2')
    meta = Path(str(path) + '.generation.json')
    if meta.exists() and json.loads(meta.read_text())['design'] != design:
        raise ValueError('generation identity mismatch')
    if not meta.exists():
        meta.write_text(json.dumps(dict(design=design, git_commit=revision()), indent=2))
    done = {json.loads(s)['id'] for s in path.read_text().splitlines()} if path.exists() else set()
    failures = []
    design_cells = list(itertools.product(scenarios.CLASSES, (2, 3), range(3), range(2), range(2), range(args.replicates)))

    def generate(job):
        index, (label, cells, load, mix, severity, rep) = job
        tid = f'v2-{label}-{cells}-{load}-{mix}-{severity}-{rep}'
        if tid in done:
            return tid, None
        for attempt in range(args.attempts):
            seed = 100000 + index * args.attempts + attempt
            p = scenarios.sample_v2(label, seed, cells, load, mix, severity,
                                    starved_slice=('urllc','embb')[(cells+load+mix+severity+rep)%2])
            try:
                r = sim.run_retry(scenarios.sim_params(p))
            except Exception as e:
                raise RuntimeError(f'{tid} simulation failed; resume after diagnosis') from e
            summ = kpm.summary(r)
            if not kpm.symptoms_match(label, summ) or summ['n_cells'] != cells:
                continue
            row = dict(id=tid, label=label, seed=seed, scenario=p, summary=summ, report=r,
                       stratum=[label, cells, load, mix, severity], attempt=attempt)
            print(f'{tid}: accepted attempt {attempt}', flush=True)
            return tid, row
        print(f'{tid}: INFEASIBLE after {args.attempts} attempts', flush=True)
        return tid, False

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for tid, row in pool.map(generate, enumerate(design_cells)):
            if row is False:
                failures.append(tid)
            elif row is not None:
                with path.open('a') as f:
                    f.write(json.dumps(row) + '\n')
    rows = [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []
    Path(str(path) + '.validation.json').write_text(json.dumps(dict(n=len(rows), sha256=digest(rows),
                                                                 missing=failures, complete=not failures), indent=2))
    if failures:
        raise RuntimeError(f'{len(failures)} unfilled factorial cells; do not call this dataset complete')


if __name__ == '__main__':
    main()
