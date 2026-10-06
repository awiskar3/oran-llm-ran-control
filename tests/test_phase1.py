import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from oranllm import stats, scenarios
from oranllm.provenance import bind


class Phase1Tests(unittest.TestCase):
    def test_pair_validation(self):
        with self.assertRaises(ValueError):
            stats.mcnemar_p([True], [])
        self.assertEqual(stats.mcnemar_p([True], [True]), (1., 0, 0))
        self.assertAlmostEqual(stats.mcnemar_p([False]*10, [True]*10)[0], 2/1024)

    def test_intervals(self):
        lo, hi = stats.paired_bayes([False]*20, [True]*20)
        self.assertTrue(0 < lo < hi < 1)
        self.assertEqual(stats.stratified_bootstrap([1, 1, -1, -1], ['a','a','b','b']), (0., 0.))
        self.assertGreater(stats.mde(240, .2, 6), stats.mde(240, .2))
        self.assertEqual(stats.holm([.01,.04,.03]), [.03,.06,.06])

    def test_nuisances(self):
        for cells in (2,3):
            for load in range(3):
                for mix in range(2):
                    ps = [scenarios.sample_v2(c, 100, cells, load, mix, 0) for c in scenarios.CLASSES]
                    for key in ('gNbNum','ueNumPergNb','lambdaUll','lambdaBe','packetSizeUll','packetSizeBe'):
                        self.assertEqual(len({p[key] for p in ps}), 1)

    def test_identity(self):
        with tempfile.TemporaryDirectory() as d, patch('oranllm.provenance.revision', return_value='test'):
            p=Path(d)/'answers.jsonl'
            bind(p, [{'id':1}], ['hello'], {'key':'mock'}, 2, 16, 1024)
            bind(p, [{'id':1}], ['hello'], {'key':'mock'}, 2, 16, 1024)
            with self.assertRaises(ValueError):
                bind(p, [{'id':1, 'new':True}], ['hello'], {'key':'mock'}, 2, 16, 1024)
            p=Path(d)/'legacy.jsonl'
            p.write_text(json.dumps({'id':1}))
            with self.assertRaises(ValueError):
                bind(p, [{'id':1}], ['hello'], {'key':'mock'}, 2, 16, 1024)


if __name__ == '__main__':
    unittest.main()


class ProviderTests(unittest.TestCase):
    def test_missing_credentials(self):
        from oranllm.providers import ProviderModel
        with patch.dict('os.environ', {}, clear=True), self.assertRaises(RuntimeError):
            ProviderModel(dict(key='mock',provider='openai',credential_env='TEST_KEY',model_id='pinned')).__enter__()

    def test_vendor_response(self):
        from oranllm.providers import ProviderModel
        from unittest.mock import Mock
        cases=[('openai',dict(choices=[dict(message=dict(content='normal'),finish_reason='stop')],usage=dict(prompt_tokens=4,completion_tokens=1))),
               ('anthropic',dict(content=[dict(type='text',text='normal')],usage=dict(input_tokens=4,output_tokens=1))),
               ('google',dict(candidates=[dict(content=dict(parts=[dict(text='normal')]))],usageMetadata=dict(promptTokenCount=4,candidatesTokenCount=1)))]
        for vendor,response in cases:
            mock=Mock(); mock.json.return_value=response
            with patch.dict('os.environ',{'TEST_KEY':'secret'}), patch('oranllm.providers.requests.post',return_value=mock):
                m=ProviderModel(dict(key='mock',provider=vendor,credential_env='TEST_KEY',model_id='pinned'))
                self.assertEqual(m.chat('prompt')['text'],'normal')
                self.assertEqual(m.chat('prompt')['completion_tokens'],1)
