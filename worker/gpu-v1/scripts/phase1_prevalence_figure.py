#!/usr/bin/env python3
"""Plot the complete, identity-checked operational detection stress results."""
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from oranllm.provenance import digest, file_hash, revision
from phase1_evaluate import registry
from phase1_figures import interval_errors


def main():
    source = ROOT / 'reports/phase1/l1_stress_prevalence_analysis.json'
    analysis = json.loads(source.read_text())
    data = ROOT / 'data/phase1/l1_stress_prevalence.jsonl'
    items = [json.loads(line) for line in data.read_text().splitlines() if line.strip()]
    rows = sorted(analysis['models'], key=lambda row: row['model'])
    if (len(items) != 300 or analysis['dataset_sha256'] != digest(items)
            or len(rows) != len(registry())
            or {row['model'] for row in rows} != set(registry())
            or any(row['n'] != 300 for row in rows)):
        raise ValueError('Complete current prevalence analysis required')
    for name, sha in {**analysis['source_sha256'], **analysis['input_files_sha256']}.items():
        if file_hash(ROOT / name) != sha:
            raise ValueError('Analysis input/source drift: ' + name)
    columns = [('fault_precision', 'fault_precision_ci95', 'Fault precision'),
               ('fault_recall', 'fault_recall_ci95', 'Fault recall'),
               ('false_alarm_rate', 'false_alarm_ci95', 'False-alarm rate')]
    fig, axes = plt.subplots(1, 3, figsize=(13, 9), sharey=True)
    for ax, (metric, interval, title) in zip(axes, columns):
        for index, row in enumerate(rows):
            value = row[metric]
            if value is None:
                ax.text(.03, index, 'undefined (no alarms)', fontsize=8, va='center', color='#666666')
            else:
                lo, hi = row[interval]
                err = interval_errors(value, lo, hi)
                ax.errorbar(value, index, xerr=[[err[0]], [err[1]]],
                            fmt='o', color='#245a81', markersize=4, capsize=2)
        ax.set_xlim(-.03, 1.03)
        ax.set_title(title)
        ax.set_xticks([0, .25, .5, .75, 1])
        ax.grid(axis='x', alpha=.25)
        ax.set_xlabel('Proportion; 95% Wilson interval')
    axes[0].set_yticks(range(len(rows)), [row['model'] for row in rows], fontsize=9)
    axes[0].invert_yaxis()
    fig.suptitle('Low-prevalence stress: 270 normal cases and 30 faults', fontsize=14)
    fig.text(.02, .02, 'Detection of any fault, not correct root-cause identification. Invalid outputs are abstentions: misses on faults.\n'
             'False-alarm denominator includes all 270 normal cases. Invalid-output rates are reported separately in the tables.', fontsize=9)
    fig.tight_layout(rect=(0, .08, 1, .95))
    out = ROOT / 'reports/phase1/figures'
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / 'l1_prevalence_detection.png', out / 'l1_prevalence_detection.svg']
    for path in paths:
        fig.savefig(path, dpi=180)
    plt.close(fig)
    manifest = dict(git_commit=revision(), script_sha256=file_hash(__file__),
                    dependency_sha256={'scripts/phase1_figures.py': file_hash(ROOT / 'scripts/phase1_figures.py')},
                    analysis_sha256=file_hash(source), dataset_sha256=analysis['dataset_sha256'],
                    figure_sha256={str(path.relative_to(ROOT)): file_hash(path) for path in paths})
    (ROOT / 'reports/phase1/prevalence_figure_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    main()
