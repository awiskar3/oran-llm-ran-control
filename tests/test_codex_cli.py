import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from oranllm.codex_cli import validate_request,bind_codex,CodexModel,ROOT


class CodexTests(unittest.TestCase):
    def setUp(self):
        self.body={'model':'gpt-6-luna','input':[
            {'type':'additional_tools','role':'developer','tools':[]},
            {'type':'message','role':'developer','content':[{'text':json.loads((ROOT/'configs/codex_v1/restricted_catalog.json').read_text())['models'][1]['model_messages']['instructions_template']}]},
            {'type':'message','role':'user','content':[{'text':'unchanged prompt'}]}],
            'reasoning':{'effort':'low'}}

    def test_exact_prompt_no_tools(self):
        self.assertTrue(validate_request(self.body,'unchanged prompt','gpt-6-luna')['tools_empty'])

    def test_rejects_contamination(self):
        for mutate in [lambda b:b.update(tools=[{'type':'web_search'}]),
                       lambda b:b.update(previous_response_id='old'),
                       lambda b:b.update(model='another'),
                       lambda b:b['input'][0].update(tools=[{'type':'namespace'}]),
                       lambda b:b['input'].append({'type':'function_call','name':'shell'}),
                       lambda b:b['input'].append({'type':'message','role':'user','content':[{'text':'gold labels'}]})]:
            body=copy.deepcopy(self.body);mutate(body)
            with self.assertRaises(ValueError):validate_request(body,'unchanged prompt','gpt-6-luna')

    def test_resume_content_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'answers.jsonl';spec={'model_id':'gpt-6-luna','reasoning_effort':'low'}
            ident=bind_codex(path,[{'id':1}],['prompt'],spec,2,96)
            self.assertEqual(ident,bind_codex(path,[{'id':1}],['prompt'],spec,2,96))
            for items,prompts,spec2,parser,budget in [([{'id':2}],['prompt'],spec,2,96),
                    ([{'id':1}],['changed'],spec,2,96),([{'id':1}],['prompt'],{**spec,'reasoning_effort':'high'},2,96),
                    ([{'id':1}],['prompt'],spec,3,96),([{'id':1}],['prompt'],spec,2,512)]:
                with self.assertRaises(ValueError):bind_codex(path,items,prompts,spec2,parser,budget)

    def test_rejects_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'answers.jsonl';path.write_text('{}\n')
            with self.assertRaises(ValueError):bind_codex(path,[{'id':1}],['p'],{},2,96)

    def test_process_isolation_and_usage_with_mock(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root=Path(tmp);auth=root/'auth';auth.mkdir();(auth/'auth.json').write_text('{}')
            observed=[]
            def run(command,**kwargs):
                cwd=kwargs['cwd'];env=kwargs['env'];observed.append(str(cwd))
                self.assertEqual(list(cwd.iterdir()),[])
                self.assertEqual(kwargs['input'],'unchanged prompt')
                self.assertNotIn('OPENAI_API_KEY',env)
                self.assertNotEqual(env['HOME'],str(Path.home()))
                self.assertIn('--ephemeral',command);self.assertIn('--ignore-user-config',command)
                from types import SimpleNamespace
                return SimpleNamespace(stdout='{"type":"item.completed","item":{"type":"agent_message","text":"normal"}}\n{"type":"turn.completed","usage":{"output_tokens":1}}\n',stderr='',returncode=0)
            with patch('oranllm.codex_cli.subprocess.run',side_effect=run), patch('oranllm.codex_cli.subprocess.check_output',return_value='codex-cli 0.160.1'):
                for n in range(2):
                    reply=CodexModel({'model_id':'gpt-6-luna','reasoning_effort':'low'},root/f'trace{n}',auth).chat('unchanged prompt',96)
                    self.assertIn('error',reply) # no verified relay request; never accept mock output alone
                    self.assertIsNone(reply['enforced_output_token_cap'])
            self.assertEqual(len(set(observed)),2)
            self.assertTrue(all(not Path(p).exists() for p in observed))

    def test_fatal_auth_quota_preserve_completed_answers(self):
        import sys
        sys.path.insert(0,str(ROOT/'scripts'))
        import phase1_codex_evaluate as evaluator
        for status in (401,429):
            with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                out=Path(tmp)/'smoke';halt=Path(tmp)/'HALTED.json'
                argv=['evaluate','--level','1','--data','data/phase1/l1_v2.jsonl',
                      '--out-dir',str(out),'--models','codex-gpt-6-luna-low','--smoke','2',
                      '--halt-file',str(halt)]
                success={'text':'normal','usage':{'output_tokens':1},'enforced_output_token_cap':None}
                failure={'text':'','error':{'http_statuses':[status]}}
                with patch.object(sys,'argv',argv), patch.object(evaluator,'CodexModel') as mock:
                    mock.return_value.chat.side_effect=[success,failure]
                    with self.assertRaises(RuntimeError): evaluator.main()
                rows=[json.loads(s) for s in (out/'codex-gpt-6-luna-low.jsonl').read_text().splitlines()]
                self.assertEqual(len(rows),1)
                self.assertTrue(halt.exists())
                failures=[json.loads(s) for s in (out/'codex-gpt-6-luna-low.failures.jsonl').read_text().splitlines()]
                self.assertEqual(failures[0]['error']['http_statuses'],[status])

if __name__=='__main__':unittest.main()
