#!/usr/bin/env python3
"""Read-only runtime pressure snapshot; never alter machine settings."""
import datetime
import json
import subprocess
from pathlib import Path
import psutil


def main():
    commands={}
    for name,command in [('memory_pressure',['/usr/bin/memory_pressure','-Q']),
                         ('thermal_status',['/usr/bin/pmset','-g','therm'])]:
        try:
            result=subprocess.run(command,capture_output=True,text=True,timeout=15)
            commands[name]=dict(exit_code=result.returncode,stdout=result.stdout,stderr=result.stderr)
        except (OSError,subprocess.TimeoutExpired) as error:
            commands[name]=dict(unavailable=str(error))
    report=dict(checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                cpu_busy_percent=psutil.cpu_percent(interval=1),memory=psutil.virtual_memory()._asdict(),
                swap=psutil.swap_memory()._asdict(),commands=commands,
                semantics='One observational snapshot during concurrent benchmark work; not an isolated efficiency measurement or energy estimate.')
    path=Path('reports/phase1/runtime/host_health.jsonl')
    with path.open('a') as stream:
        stream.write(json.dumps(report)+'\n')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    main()
