#!/usr/bin/env python3
"""Audit saved answers against canonical prompts, identities and raw traces."""
import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from phase1_evaluate import prompt,parse_reply,parse_answer
from oranllm.provenance import digest,file_hash
from oranllm.codex_cli import validate_request,backend_metadata


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out-dir',required=True);args=ap.parse_args()
    root=Path(args.out_dir);counts=[];threads=set();errors=[];trace_hashes={}
    for path in sorted(root.glob('repeat*/l*/*.jsonl')):
        if '.failures.' in path.name:continue
        level=int(path.parent.name[1:]);items=[json.loads(s) for s in (ROOT/f'data/phase1/l{level}_v2.jsonl').read_text().splitlines()]
        itemmap={i['id']:i for i in items};rows=[json.loads(s) for s in path.read_text().splitlines()]
        meta=json.loads(Path(str(path)+'.meta.json').read_text());identity=meta['identity_sha256']
        assert digest(meta['identity'])==identity
        assert meta['identity']['dataset_sha256']==digest(items)
        assert meta['identity']['prompt_sha256']==digest([prompt(i,level,0) for i in items])
        assert len({r['id'] for r in rows})==len(rows)
        for row in rows:
            item=itemmap[row['id']];text=prompt(item,level,0)
            assert row['identity_sha256']==identity and row['prompt_sha256']==digest(text)
            assert row['enforced_output_token_cap'] is None
            assert row['configured_model_id']==row['returned_model_id']
            trace=ROOT/row['trace'];request=json.loads((trace/'request.json').read_text())
            audit=validate_request(request,text,row['configured_model_id'])
            assert audit==json.loads((trace/'request-audit.json').read_text())
            invocation=json.loads((trace/'invocation.json').read_text())
            assert invocation['empty_cwd_before']==[] and '--ephemeral' in invocation['command']
            transport=json.loads((trace/'transport.json').read_text())
            assert transport=={'http_statuses':[200],'errors':[],'request_count':1}
            backend=backend_metadata(trace/'backend-response.sse')
            assert backend['backend_status']=='completed'
            events=[json.loads(s) for s in (trace/'cli-events.jsonl').read_text().splitlines()]
            thread=next(e['thread_id'] for e in events if e['type']=='thread.started')
            assert thread not in threads;threads.add(thread)
            outputs=[e['item']['text'] for e in events if e.get('type')=='item.completed' and e.get('item',{}).get('type')=='agent_message']
            assert '\n'.join(outputs)==row['raw']
            assert not any(e.get('item',{}).get('type') in ('command_execution','mcp_tool_call','web_search','file_change','collab_tool_call') for e in events)
            if level==1:
                pred,how=parse_reply(row['raw']);assert row['pred']==pred and row['parse']==how
                assert row['correct']==(pred==item['label'])
            else:
                parsed=parse_answer(row['raw'],item)
                assert all(row[k]==v for k,v in parsed.items())
                assert not any(k in row for k in ('success','gain','sim_error'))
            for p in trace.iterdir():
                trace_hashes[str(p.relative_to(ROOT))]=file_hash(p)
        counts.append({'path':str(path),'completed':len(rows),'expected':len(items)})
    report={'answers_verified':len(threads),'unique_fresh_threads':len(threads),
            'complete':len(counts)==12 and all(c['completed']==c['expected'] for c in counts),'coverage':counts,
            'trace_file_count':len(trace_hashes),'trace_hashes_sha256':digest(trace_hashes)}
    (root/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    (root/'trace-hashes.json').write_text(json.dumps(trace_hashes,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='coverage'}))

if __name__=='__main__':main()
