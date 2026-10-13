#!/usr/bin/env python3
"""Read-only availability/license probe. Never download the 450 GB archive blindly."""
import json
from datetime import datetime,timezone
from pathlib import Path
import requests


def main():
    urls=['https://api.github.com/repos/wineslab/open-ran-commercial-traffic-twinning-dataset/commits/main',
          'https://raw.githubusercontent.com/wineslab/open-ran-commercial-traffic-twinning-dataset/main/README.md',
          'https://raw.githubusercontent.com/wineslab/open-ran-commercial-traffic-twinning-dataset/main/LICENSE',
          'https://repository.library.northeastern.edu/collections/neu:h989sz017']
    rows=[]
    out=Path('reports/phase1/external_source');out.mkdir(parents=True,exist_ok=True)
    for i,url in enumerate(urls):
        try:
            r=requests.get(url,timeout=60)
            rows.append(dict(url=url,status=r.status_code,content_type=r.headers.get('content-type'),bytes=len(r.content)))
            if r.status_code==200:
                (out/f'source_{i}.txt').write_text(r.text)
        except requests.RequestException as e:
            rows.append(dict(url=url,error=str(e)))
    (out/'availability.json').write_text(json.dumps(dict(access_date=datetime.now(timezone.utc).isoformat(),resources=rows),indent=2))
    print(rows)


if __name__=='__main__':
    main()
