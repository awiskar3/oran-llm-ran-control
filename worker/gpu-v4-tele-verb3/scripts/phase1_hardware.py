#!/usr/bin/env python3
"""Record hardware context while excluding serial numbers and machine UUIDs."""
import json
import platform
import subprocess
from pathlib import Path


def main():
    profile=json.loads(subprocess.check_output(['system_profiler','SPDisplaysDataType','SPHardwareDataType','-json'],text=True))
    hardware=profile['SPHardwareDataType'][0]
    fields=['machine_model','chip_type','physical_memory','number_processors']
    gpu_fields=['sppci_model','spdisplays_cores','spdisplays_metal']
    record=dict(platform=platform.platform(),hardware={k:hardware.get(k) for k in fields},
                gpus=[{k:g.get(k) for k in gpu_fields} for g in profile['SPDisplaysDataType']],
                tier='Apple-Metal-single-stream',threads=6,ngl=99,parallel_slots=1,
                energy='unavailable: no calibrated idle-subtracted sensor',vram='unified memory; no independent peak VRAM sensor')
    Path('reports/phase1/hardware.json').write_text(json.dumps(record,indent=2))
    print(record)


if __name__=='__main__':
    main()
