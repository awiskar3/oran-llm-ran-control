#!/usr/bin/env python3
"""Summarize measured tiers; preserve unavailable energy/VRAM as null."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.stats import stratified_bootstrap


def load(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def main():
    root=Path('reports/phase1');micro=[];tasks=[]
    for path in sorted(Path('results/phase1/efficiency').glob('*/*.jsonl')):
        rows=load(path)
        if not rows:
            continue
        ttft=[r['ttft_s'] for r in rows if r['ttft_s'] is not None]
        decode=[r['timings']['predicted_per_second'] for r in rows if r.get('timings') and r['timings'].get('predicted_per_second') is not None]
        memory=[r['peak_server_rss_bytes'] for r in rows if r['peak_server_rss_bytes'] is not None]
        micro.append(dict(model=path.stem,tier=path.parent.name,n=len(rows),prompt_tokens=256,
                          ttft_median_s=float(np.median(ttft)) if ttft else None,
                          decode_median_tokens_s=float(np.median(decode)) if decode else None,
                          peak_sampled_server_rss_bytes=max(memory) if memory else None,
                          mean_actual_output_tokens=float(np.mean([r['output_tokens'] or 0 for r in rows])),
                          energy_j=None,peak_vram_bytes=None,
                          semantics='Isolated fixed-token raw-completion microbenchmark; RSS is not whole-system unified GPU memory.'))
    for path in sorted(Path('results/phase1/task_latency').glob('*/*/*.jsonl')):
        rows=load(path)
        if not rows:
            continue
        values=[r['task_s'] for r in rows];ci=stratified_bootstrap(values,['sample']*len(rows))
        tasks.append(dict(model=path.stem,tier=path.parent.parent.name,level=rows[0]['level'],n=len(rows),
                          mean_task_s=float(np.mean(values)),median_task_s=float(np.median(values)),
                          mean_task_ci_low=ci[0],mean_task_ci_high=ci[1],
                          inference_mean_s=float(np.mean([r['inference_request_s'] for r in rows])),
                          simulation_mean_s=float(np.mean([r['simulation_s'] for r in rows])),
                          output_tokens_mean=float(np.mean([r['output_tokens'] or 0 for r in rows])),
                          valid_rate=float(np.mean([r['valid'] for r in rows])),
                          success_rate=float(np.mean([r['success'] for r in rows])),
                          simulation_errors=sum(bool(r['simulation_error']) for r in rows),
                          energy_j=None,semantics=rows[0]['semantics']))
    pd.DataFrame(micro).to_csv(root/'efficiency_microbench.csv',index=False)
    pd.DataFrame(tasks).to_csv(root/'efficiency_tasks.csv',index=False)
    (root/'efficiency_analysis.json').write_text(json.dumps(dict(microbenchmark=micro,tasks=tasks,
                  bootstrap_replicates=10000,seed=1234,
                  limitation='No calibrated energy sensor/idle subtraction, no reliable independent VRAM sensor, and no external GPU/API tier.'),indent=2))


if __name__=='__main__':
    main()
