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
    def test_supervisor_matches_only_authorized_entrypoints(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_supervise import owned_job
        self.assertEqual(owned_job(['python','scripts/phase1_execute.py','--stage','stress','--wait']),'stress')
        self.assertEqual(owned_job(['python','src/level2_generate.py','--phase1']),'generate-l2')
        self.assertIsNone(owned_job(['zsh','-c','python scripts/phase1_execute.py --stage stress']))
        self.assertIsNone(owned_job(['python','scripts/phase1_execute.py','--stage','manifest']))
        self.assertIsNone(owned_job(['python','scripts/phase1_execute.py','--stage']))

    def test_supervisor_refuses_wrong_branch_and_source_drift(self):
        import phase1_supervise as supervisor
        with patch.object(supervisor.subprocess,'check_output',return_value='main\n'):
            with self.assertRaisesRegex(RuntimeError,'only in phase1-benchmark'):
                supervisor.check_sources({})
        with patch.object(supervisor.subprocess,'check_output',return_value='phase1-benchmark\n'),\
             patch.object(supervisor,'file_hash',return_value='changed'):
            with self.assertRaisesRegex(RuntimeError,'source mismatch'):
                supervisor.check_sources({'src/fixture.py':'frozen'})

    def test_figure_interval_endpoint_roundoff(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_figures import interval_errors
        errors=interval_errors([0.,1.],[1e-17,.9],[.1,1.-1e-16])
        self.assertEqual(errors[0,0],0)
        self.assertEqual(errors[1,1],0)
        with self.assertRaises(ValueError):
            interval_errors([.5],[.6],[.8])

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
                    for p in ps:
                        self.assertEqual(p['ns3::NrUeRrc::BwpSwitchHysteresis'],1000)

    def test_legacy_sampler_has_no_new_routing_override(self):
        from oranllm import scenarios_legacy
        for label in scenarios.CLASSES:
            self.assertEqual(scenarios.sample(label,42),scenarios_legacy.sample(label,42))
            self.assertNotIn('ns3::NrUeRrc::BwpSwitchHysteresis',scenarios.sample(label,42))

    def test_simulator_transient_retry(self):
        from oranllm import sim
        with patch.object(sim,'run',side_effect=[RuntimeError('transient'),{'ues':[]}]),patch.object(sim.time,'sleep'):
            self.assertEqual(sim.run_retry({'RngRun':1}),{'ues':[]})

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


class StatisticsEdgeTests(unittest.TestCase):
    def test_constant_classification_has_undefined_kappa(self):
        metrics=stats.classification_metrics(['a','a'],['a','a'],['a'])
        self.assertIsNone(metrics['kappa'])
        self.assertEqual(metrics['accuracy'],1)
        self.assertEqual(metrics['balanced_accuracy'],1)

    def test_classification_taxonomy_and_pairing_validation(self):
        for truth,pred,labels in [([],[],['a']),(['a'],[],['a']),(['a'],['a'],[]),
                                (['a'],['a'],['a','a']),(['unknown'],['a'],['a'])]:
            with self.assertRaises(ValueError):
                stats.classification_metrics(truth,pred,labels)

    def test_wilson_boundaries(self):
        import math
        self.assertTrue(math.isnan(stats.wilson(0,0)[0]))
        self.assertAlmostEqual(stats.wilson(0,100)[0],0)
        self.assertAlmostEqual(stats.wilson(100,100)[1],1)

    def test_bootstrap_validation(self):
        for values,strata in [([],[]),([1],[]),([float('nan')],['a'])]:
            with self.assertRaises(ValueError):
                stats.stratified_bootstrap(values,strata)

    def test_invalid_predictions_are_errors(self):
        m=stats.classification_metrics(['a','b'],['a',None],['a','b'])
        self.assertEqual(m['balanced_accuracy'],.5)
        self.assertEqual(m['accuracy'],.5)
        interval=stats.classification_bootstrap(['a','b'],['a',None],['a','b'],['a','b'])
        self.assertEqual(interval['balanced_accuracy'],(.5,.5))

    def test_large_exact_mcnemar(self):
        p,b,c=stats.mcnemar_p([False]*1200,[True]*1200)
        self.assertLess(p,.001)
        self.assertEqual((b,c),(1200,0))


class TransferAndValidityTests(unittest.TestCase):
    def test_no_fabricated_external_labels(self):
        from oranllm.transfer import adapt
        with self.assertRaises(ValueError):
            adapt(dict(label='congestion',report={'ues':[]}), 'source','CC-BY','hash')

    def test_invalid_not_label_collapse(self):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            metrics=stats.classification_metrics(['a','b'],[None,None],['a','b'])
        self.assertEqual(metrics['top_label'],0.)
        self.assertEqual(metrics['top_output_share'],1.)

    def test_invalid_statistical_inputs(self):
        with self.assertRaises(ValueError):
            stats.holm([float('nan')])
        with self.assertRaises(ValueError):
            stats.wilson(2,1)

    def test_simulation_error_clears_on_retry(self):
        import level2_eval
        from oranllm import sim
        with open('data/level2/tasks.jsonl') as f:
            task=json.loads(next(f))
        row={'valid':True,'knobs':task['knobs'],'sim_error':'transient','harm':['old harm']}
        report=task['noop']['report']
        with patch.object(sim,'run',return_value=report):
            level2_eval.score_row(row,task,report)
        self.assertNotIn('sim_error',row)
        self.assertEqual(row['harm'],[])


class LockTests(unittest.TestCase):
    def test_competing_writer_refused(self):
        from oranllm.provenance import experiment_lock
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'run.jsonl'
            with experiment_lock(path):
                with self.assertRaises(RuntimeError):
                    with experiment_lock(path):
                        pass
            with experiment_lock(path):
                pass


class HeadroomTests(unittest.TestCase):
    def test_joint_reference_covariance(self):
        interval=stats.headroom_bootstrap([0,1,0,1],[0,0,0,0],[0,1,0,1],['a','b','a','b'])
        self.assertEqual(interval,(1.,1.))
        with self.assertRaises(ValueError):
            stats.headroom_bootstrap([1],[1],[1],['a'])


class MultiCauseTests(unittest.TestCase):
    def test_explicit_schema(self):
        from oranllm.stress import parse_multiple
        self.assertEqual(parse_multiple('Answer: ["coverage", "congestion"]'),['congestion','coverage'])
        self.assertIsNone(parse_multiple('["normal","congestion"]'))
        self.assertIsNone(parse_multiple('["coverage","coverage"]'))
        self.assertIsNone(parse_multiple('["coverage"] or ["congestion"]'))


class GgufMetadataTests(unittest.TestCase):
    def test_template_and_array_metadata(self):
        import struct
        from oranllm.gguf_meta import read
        def string(value):
            encoded=value.encode();return struct.pack('<Q',len(encoded))+encoded
        blob=b'GGUF'+struct.pack('<IQQ',3,0,2)
        blob+=string('tokenizer.ggml.tokens')+struct.pack('<IIQ',9,8,2)+string('first')+string('second')
        blob+=string('tokenizer.chat_template')+struct.pack('<I',8)+string('{{ messages }}')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'fixture.gguf';path.write_bytes(blob)
            result=read(path)
            self.assertEqual(result['metadata']['tokenizer.ggml.tokens']['count'],2)
            self.assertEqual(result['metadata']['tokenizer.chat_template'],'{{ messages }}')
            self.assertEqual(len(result['chat_template_sha256']),64)
            path.write_bytes(b'broken')
            with self.assertRaises(ValueError):
                read(path)


class EfficiencyResumeTests(unittest.TestCase):
    def test_repetition_identity(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_efficiency import validate_repeats
        row=dict(repeat=0,tier='Apple-CPU-single-stream',prompt_tokens=256)
        validate_repeats([row],10,'Apple-CPU-single-stream')
        for rows in ([row,row],[{**row,'repeat':2}],[{**row,'prompt_tokens':128}]):
            with self.assertRaises(ValueError):
                validate_repeats(rows,10,'Apple-CPU-single-stream')
        with self.assertRaises(ValueError):
            validate_repeats([row],10,'Apple-Metal-single-stream')

    def test_empty_text_token_still_sets_ttft(self):
        from types import SimpleNamespace
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_efficiency as efficiency
        chunks=[dict(tokens=[1],content='',stop=False),dict(tokens=[2],content='A',stop=False),
                dict(tokens=[],content='',stop=True,tokens_predicted=2,timings={'predicted_per_second':10})]
        response=SimpleNamespace(raise_for_status=lambda:None,
                    iter_lines=lambda **kwargs:iter([b'data: '+json.dumps(c).encode() for c in chunks]))
        process=SimpleNamespace(memory_info=lambda:SimpleNamespace(rss=1024))
        model=SimpleNamespace(proc=SimpleNamespace(pid=123),url='http://fixture')
        with patch.object(efficiency.psutil,'Process',return_value=process),patch.object(efficiency.requests,'post',return_value=response) as post:
            result=efficiency.request(model,[1]*256)
        self.assertIsNotNone(result['ttft_s'])
        self.assertGreaterEqual(result['first_text_s'],result['ttft_s'])
        self.assertFalse(result['first_token_payload_terminal'])
        self.assertEqual(result['output_tokens'],2)
        self.assertTrue(post.call_args.kwargs['json']['return_tokens'])


class ProviderRegistryTests(unittest.TestCase):
    def test_provider_ids_must_be_explicit(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_evaluate import registry
        with self.assertRaises(ValueError):
            registry('configs/phase1_providers.example.yaml')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'providers.yaml'
            spec={'models':{'fixture-provider':dict(provider='openai',credential_env='FIXTURE_KEY',model_id='pinned-fixture-id')}}
            path.write_text(json.dumps(spec))
            self.assertEqual(registry(path)['fixture-provider']['model_id'],'pinned-fixture-id')
            spec['models']['llama3.2-1b']=spec['models'].pop('fixture-provider')
            path.write_text(json.dumps(spec))
            with self.assertRaises(ValueError):
                registry(path)


class L2StratumInventoryTests(unittest.TestCase):
    def test_missing_supported_is_not_structural_zero(self):
        import collections
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_validate import l2_stratum_inventory
        report=l2_stratum_inventory(collections.Counter({('congestion','urllc_delay'):30}))
        self.assertIn(('congestion','embb_delivery'),report['unobserved_supported_strata'])
        self.assertNotIn(('congestion','embb_delivery'),report['structural_zeros'])
        self.assertIn(('congestion','sinr_coverage'),report['structural_zeros'])
        self.assertEqual(report['sparse_strata'][str(('congestion','embb_delivery'))],0)


class SimulatorSourceVerificationTests(unittest.TestCase):
    def test_rebuild_refuses_changed_source(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_build_sim import verify_sources
        from oranllm.provenance import file_hash
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'source.cc';path.write_text('original')
            manifest={'source_files':{'source.cc':file_hash(path)}}
            verify_sources(root,manifest)
            path.write_text('changed')
            with self.assertRaises(ValueError):
                verify_sources(root,manifest)


class TemplateIdentityTests(unittest.TestCase):
    def test_template_contents_bind_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);template=root/'template.jinja';template.write_text('first format')
            output=root/'results.jsonl';spec=dict(key='fixture',chat_template_file=str(template))
            bind(output,[{'id':1}],['instruction'],spec,2,128,8192)
            template.write_text('incompatible format')
            with self.assertRaises(ValueError):
                bind(output,[{'id':1}],['instruction'],spec,2,128,8192)


class PlanningPowerTests(unittest.TestCase):
    def test_zero_observed_discordance_does_not_imply_zero_mde(self):
        report=stats.mde_summary(240,0)
        self.assertIsNone(report['mde_unadjusted'])
        self.assertIsNone(report['mde_six_pair'])
        self.assertGreater(report['mde_six_pair_discordance_upper_sensitivity'],0)
        with self.assertRaises(ValueError):
            stats.mde_summary(240,241)


class GainReferenceTests(unittest.TestCase):
    def test_harmful_candidate_does_not_define_feasible_reference(self):
        from oranllm.phase1_metrics import feasible_reference,feasible_reference_gain
        task=dict(intent={'family':'embb_delivery'},noop={'value':.2},oracle={'best_value':1.},
                  candidates=[{'value':1.,'harm':['other slice']},{'value':.8,'harm':[]}])
        self.assertEqual(feasible_reference(task),.8)
        self.assertAlmostEqual(feasible_reference_gain(task,.8),1.)
        task['candidates']=task['candidates'][:1]
        with self.assertRaises(ValueError):
            feasible_reference(task)


class StressBoundaryTests(unittest.TestCase):
    def test_search_keeps_seed_and_nuisances_and_records_crossings(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_stress as stress
        p=dict(RngRun=123,gNbNum=2,ueNumPergNb=4,bandwidthBand1=2e6,bandwidthBand2=2e6)
        def evaluate(q):
            ratio=q['bandwidthBand1']/10e6
            return dict(urllc_thr_ratio=ratio,embb_thr_ratio=ratio,sinr=40)
        with patch.object(stress.kpm,'summary',side_effect=lambda r:r):
            found,report,history=stress.boundary_search('congestion',p,evaluate)
        self.assertEqual(found['RngRun'],123)
        self.assertEqual(found['ueNumPergNb'],4)
        self.assertEqual(found['bandwidthBand1'],found['bandwidthBand2'])
        self.assertTrue(0<=stress.margin('congestion',report)<=.25)
        self.assertGreater(len(history),1)
        self.assertFalse(history[0]['visible'])

    def test_unavailable_boundary_is_not_fabricated(self):
        import phase1_stress as stress
        with patch.object(stress.kpm,'summary',return_value=dict(urllc_thr_ratio=1,embb_thr_ratio=1,sinr=40)):
            found,report,history=stress.boundary_search('congestion',{},lambda p:{},steps=3)
        self.assertIsNone(found)
        self.assertIsNone(report)
        self.assertEqual(len(history),3)


class HistoricalParserTableTests(unittest.TestCase):
    def test_retained_scores_and_duplicate_rejection(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_parser_sensitivity import summarize
        record=dict(id='one',asrun_correct=False,correct=True,asrun_pred=None,pred='normal',parser=2)
        row=summarize(1,[record])
        self.assertEqual(row['paired_rate_change'],1)
        self.assertEqual(row['changed_answers'],1)
        with self.assertRaises(ValueError):
            summarize(1,[record,record])
        with self.assertRaises(ValueError):
            summarize(2,[record])


class EfficiencyIsolationTests(unittest.TestCase):
    def test_incomplete_or_competing_runs_fail_before_measurement(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_execute as driver
        with patch.object(driver.Path,'is_file',return_value=True),patch.object(driver,'active_experiment_workers',return_value=[123]):
            with self.assertRaisesRegex(RuntimeError,'active workers'):
                driver.wait_for_isolation(False)
        with patch.object(driver.Path,'is_file',return_value=False),patch.object(driver,'active_experiment_workers',return_value=[]):
            with self.assertRaisesRegex(RuntimeError,'prerequisites incomplete'):
                driver.wait_for_isolation(False)
        with patch.object(driver.Path,'is_file',return_value=True),patch.object(driver,'active_experiment_workers',return_value=[]):
            driver.wait_for_isolation(False)


class SimulationRecoveryTests(unittest.TestCase):
    def test_transient_scoring_failure_resumes_only_pending_rows(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_evaluate as evaluator
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'answers.jsonl';calls=[]
            def simulate(output,items,workers):
                calls.append(output)
                row=dict(id='one',success=len(calls)>1)
                if len(calls)==1:
                    row['sim_error']='transient'
                path.write_text(json.dumps(row)+'\n')
            with patch.object(evaluator,'simulate',side_effect=simulate):
                evaluator.simulate_complete(path,[{'id':'one'}],1)
            self.assertEqual(len(calls),2)
            self.assertTrue(json.loads(path.read_text())['success'])

    def test_persistent_failure_is_preserved_and_not_complete(self):
        import phase1_evaluate as evaluator
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'answers.jsonl'
            path.write_text(json.dumps(dict(id='one',success=False,sim_error='persistent'))+'\n')
            with patch.object(evaluator,'simulate') as simulate:
                with self.assertRaisesRegex(RuntimeError,'Unfinished simulations'):
                    evaluator.simulate_complete(path,[{'id':'one'}],1,rounds=2)
            self.assertEqual(simulate.call_count,2)
            self.assertEqual(json.loads(path.read_text())['sim_error'],'persistent')


class ProviderIdentityTests(unittest.TestCase):
    def test_api_identity_is_independent_of_local_server_and_rejects_endpoint_change(self):
        from oranllm.provider_provenance import bind_provider
        with tempfile.TemporaryDirectory() as directory,patch.dict('os.environ',{},clear=True):
            path=Path(directory)/'answers.jsonl'
            spec=dict(provider='openai',model_id='pinned-fixture',credential_env='FIXTURE_KEY')
            bind_provider(path,[{'qid':1}],['prompt'],spec,'fixture-parser',8)
            identity=json.loads(Path(str(path)+'.meta.json').read_text())['identity']
            self.assertEqual(identity['serving']['kind'],'external-api')
            self.assertNotIn('server_sha256',identity['serving'])
            self.assertIsNone(identity['seed'])
            self.assertEqual(identity['context'],'provider-managed')
            with self.assertRaisesRegex(ValueError,'incompatible provider'):
                bind_provider(path,[{'qid':1}],['prompt'],{**spec,'endpoint':'https://fixture.invalid'},'fixture-parser',8)

    def test_missing_returned_identity_is_not_fabricated(self):
        from oranllm.providers import ProviderModel
        from unittest.mock import Mock
        response=Mock();response.json.return_value=dict(choices=[dict(message=dict(content='normal'),finish_reason='stop')])
        spec=dict(key='fixture',provider='openai',credential_env='FIXTURE_KEY',model_id='pinned')
        with patch.dict('os.environ',{'FIXTURE_KEY':'fixture-only'}),patch('oranllm.providers.requests.post',return_value=response):
            result=ProviderModel(spec).chat('fixture')
            self.assertEqual(result['configured_model_id'],'pinned')
            self.assertIsNone(result['response_model_id'])
            response.json.return_value['model']='unexpected'
            with self.assertRaisesRegex(RuntimeError,'Unexpected provider model identity'):
                ProviderModel(spec).chat('fixture')


class StreamingCompletionTests(unittest.TestCase):
    def test_incomplete_stream_is_not_a_completed_measurement(self):
        from types import SimpleNamespace
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_efficiency as efficiency
        response=SimpleNamespace(raise_for_status=lambda:None,
            iter_lines=lambda **kwargs:iter([b'data: {"tokens":[1],"content":"A","stop":false}']))
        process=SimpleNamespace(memory_info=lambda:SimpleNamespace(rss=1024))
        model=SimpleNamespace(proc=SimpleNamespace(pid=123),url='http://fixture')
        with patch.object(efficiency.psutil,'Process',return_value=process),patch.object(efficiency.requests,'post',return_value=response):
            with self.assertRaisesRegex(RuntimeError,'Incomplete streamed completion'):
                efficiency.request(model,[1]*256)


class ProviderRepeatSummaryTests(unittest.TestCase):
    def test_three_runs_keep_item_count_and_validate_provenance(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_provider_repeats import summarize
        from oranllm.provenance import digest
        with tempfile.TemporaryDirectory() as directory:
            items=[dict(qid=1)];paths=[]
            identity=dict(serving={'kind':'external-api'},dataset_sha256=digest(items))
            for i in range(3):
                path=Path(directory)/f'repeat{i}.jsonl';paths.append(path)
                path.write_text(json.dumps(dict(qid=1,correct=i!=0,pred=0,latency_s=i+1,response_model_id='fixture'))+'\n')
                Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            r=summarize(0,items,paths)
            self.assertEqual(r['n_items_per_repeat'],1)
            self.assertAlmostEqual(r['summary']['success_or_accuracy']['mean'],2/3)
            self.assertEqual(r['summary']['mean_api_request_s']['maximum'],3)
            with self.assertRaisesRegex(ValueError,'Three distinct'):
                summarize(0,items,[paths[0]]*3)
            paths[2].write_text(paths[1].read_text())
            with self.assertRaisesRegex(ValueError,'copied result'):
                summarize(0,items,paths)


class RealizedTrafficBalanceTests(unittest.TestCase):
    def test_observed_load_shortcut_is_detected_on_cached_fixtures(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_validate import validate_l1
        rows=[json.loads(s) for s in Path('data/phase1/l1_v2.jsonl').read_text().splitlines()]
        selected=[]
        for label in scenarios.CLASSES:
            selected.extend([r for r in rows if r['label']==label][:2])
        report=validate_l1(selected,expected=10)
        self.assertEqual(report['errors'],[])
        selected[0]['report']['ues'][0]['offered_mbps']+=.00001
        report=validate_l1(selected,expected=10)
        self.assertIn('realized traffic joint nuisance imbalance',report['errors'])


class ScreenSensitivityTests(unittest.TestCase):
    def test_uniform_exclusions_class_weights_and_protocol_matching(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_screen_sensitivity import analyze
        from oranllm.provenance import digest
        normal=dict(urllc_thr_ratio=1,embb_thr_ratio=1,urllc_loss=0,embb_loss=0,
            urllc_delay=1,embb_delay=1,rsrp=-70,sinr=30,bler=0,nbr_gap=30)
        definitions={
            'normal':normal,
            'congestion':{**normal,'urllc_thr_ratio':.5,'embb_thr_ratio':.5},
            'coverage':{**normal,'rsrp':-120,'sinr':5,'urllc_thr_ratio':.5},
            'interference':{**normal,'rsrp':-80,'sinr':12,'nbr_gap':5,'bler':.2,'urllc_thr_ratio':.94},
            'slice_imbalance':{**normal,'urllc_thr_ratio':.5}}
        items=[dict(id=label,label=label,summary=s,scenario={'gNbNum':2}) for label,s in definitions.items()]
        items.append(dict(id='interference2',label='interference',summary=definitions['interference'],scenario={'gNbNum':2}))
        items.append(dict(id='overlap',label='interference',summary={**normal,'nbr_gap':5,'bler':.2,'urllc_thr_ratio':.5},scenario={'gNbNum':2}))
        identity=dict(dataset_sha256=digest(items),prompt_sha256='fixture',parser=2,max_tokens=128,context=8192,temperature=0,seed=1234)
        with tempfile.TemporaryDirectory() as directory:
            for name in ('llama3.2-1b','llama3.2-1b-tele'):
                rows=[]
                for item in items:
                    pred='coverage' if name=='llama3.2-1b' and item['label']=='normal' else item['label']
                    rows.append(dict(id=item['id'],pred=pred,correct=pred==item['label']))
                path=Path(directory)/f'{name}.jsonl';path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
                Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            r=analyze(items,directory);pair=next(p for p in r['pairs'] if p['ft']=='llama3.2-1b-tele')
            self.assertEqual([e['id'] for e in r['excluded']],['overlap'])
            self.assertEqual(r['n'],6)
            self.assertAlmostEqual(pair['accuracy_delta'],1/6)
            self.assertAlmostEqual(pair['balanced_accuracy_delta'],.2)
            path=Path(directory)/'llama3.2-1b-tele.jsonl.meta.json'
            wrong={**identity,'prompt_sha256':'incompatible'}
            path.write_text(json.dumps(dict(identity=wrong,identity_sha256=digest(wrong))))
            with self.assertRaisesRegex(ValueError,'Incompatible paired'):
                analyze(items,directory)


class FinalValidationTests(unittest.TestCase):
    def test_final_answer_audit_rejects_changed_scores_gold_and_extraction(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_postprocess import verify_answers
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'fixture.jsonl'
            items=[dict(id='x',label='coverage')]
            row=dict(id='x',raw='normal',pred='normal',label='coverage',correct=False)
            def write(): path.write_text(json.dumps(row)+'\n')
            write();verify_answers(path,items,1)
            row['correct']=True;write()
            with self.assertRaisesRegex(ValueError,'raw reply or frozen gold'): verify_answers(path,items,1)
            row['correct']=False;row['label']='normal';write()
            with self.assertRaisesRegex(ValueError,'raw reply or frozen gold'): verify_answers(path,items,1)
            row['label']='coverage';row['pred']='coverage';write()
            with self.assertRaisesRegex(ValueError,'raw reply or frozen gold'): verify_answers(path,items,1)

    def test_rendered_precision_uses_only_displayed_values(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_rendered_precision import reconstruct_report
        from oranllm import kpm
        ue={k:1.234 for k,_ in kpm.KPM_COLUMNS}
        ue.update(cell_id=2,imsi=1,traffic='urllc',rsrp_dbm=-123.456,sinr_db=7.123,
                  delay_ms=None,distance_m=999)
        reconstructed=reconstruct_report({'ues':[ue],'params':{'secret_config':1}})
        visible=reconstructed['ues'][0]
        self.assertEqual(visible['rsrp_dbm'],-123.5)
        self.assertEqual(visible['sinr_db'],7.12)
        self.assertEqual(visible['offered_mbps'],1.23)
        self.assertIsNone(visible['delay_ms'])
        self.assertEqual(visible['cell_id'],2)
        self.assertNotIn('distance_m',visible)
        self.assertNotIn('params',reconstructed)

    def test_progress_counts_exclude_an_incomplete_append(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_progress_watch import written_rows
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'active.jsonl'
            self.assertEqual(written_rows(path),dict(written_rows=0,pending_last_line=False))
            path.write_bytes(b'{}\n{"unfinished":')
            self.assertEqual(written_rows(path),dict(written_rows=1,pending_last_line=True))
            with path.open('ab') as stream: stream.write(b'1}\n')
            self.assertEqual(written_rows(path),dict(written_rows=2,pending_last_line=False))

    def test_uncached_latency_runs_preserve_benchmark_cache_bytes(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_task_latency as latency
        from types import SimpleNamespace
        def run(arguments,**kwargs):
            output=next(a.split('=',1)[1] for a in arguments if a.startswith('--outputDir='))
            (Path(output)/'kpm.json').write_text(json.dumps({'ues':[]}))
            return SimpleNamespace(returncode=0)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);benchmark=root/'benchmark';benchmark.mkdir()
            original=benchmark/'fixed.json';original.write_bytes(b'Preserved benchmark evidence')
            with patch.object(latency,'ROOT',root),patch.object(latency.sim,'CACHE_DIR',str(benchmark)),\
                    patch.dict('os.environ',{'SIM_CACHE_DIR':str(benchmark)}),\
                    patch.object(latency.sim,'binary',return_value='/not-executed'),\
                    patch.object(latency.sim,'key',return_value='fixed'),\
                    patch.object(latency.sim.subprocess,'run',side_effect=run):
                namespace=latency.measurement_cache('Apple-CPU-single-stream','fixture')
                latency.sim.run({'RngRun':1},use_cache=False)
                self.assertEqual(original.read_bytes(),b'Preserved benchmark evidence')
                self.assertTrue((namespace/'fixed.json').is_file())

    def test_l2_cached_evidence_rejects_changed_candidate_noise_and_noop(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_cache_manifest as cache_manifest
        report={'duration_sec':1,'measurement':2}
        task=dict(id='synthetic',env={},knobs={},intent={'family':'embb_delivery'},
            noop={'report':dict(report),'summary':{'measurement':2},'value':2},
            noise={'shifts_ms':[-1,1,2],'probe_values':[2,2,2],'margin':.1},
            candidates=[dict(knobs={},value=2,meets=True,harm=[],success=True,robust=True,
                summary={'measurement':2})])
        with patch.object(cache_manifest.kpm,'summary',return_value={'measurement':2}),patch.multiple(
                cache_manifest.intents,value=lambda *args:2,noise=lambda *args:.1,harm=lambda *args:[],
                meets=lambda *args:True,robust_meets=lambda *args:True),patch('level2_generate.shift_start',return_value={}):
            load=lambda params:report
            cache_manifest.verify_l2_evidence(task,load)
            task['noop']['report']['duration_sec']=999
            cache_manifest.verify_l2_evidence(task,load)
            task['candidates'][0]['harm']=['False guard claim']
            with self.assertRaisesRegex(ValueError,'candidate evidence/cache mismatch'):
                cache_manifest.verify_l2_evidence(task,load)
            task['candidates'][0]['harm']=[];task['noise']['probe_values'][0]=3
            with self.assertRaisesRegex(ValueError,'noise evidence/cache mismatch'):
                cache_manifest.verify_l2_evidence(task,load)
            task['noise']['probe_values'][0]=2;task['noop']['report']['measurement']=3
            with self.assertRaisesRegex(ValueError,'no-op report/cache mismatch'):
                cache_manifest.verify_l2_evidence(task,load)

    def test_all_stress_generation_and_validation_precede_inference(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_execute
        with patch.object(phase1_execute,'wait_dataset'),patch.object(phase1_execute,'registry',
                return_value={'fixture':{'path':__file__}}),patch.object(phase1_execute,'run') as run:
            phase1_execute.stress(True)
        commands=[call.args[0] for call in run.call_args_list]
        self.assertEqual(commands[:6],['scripts/phase1_stress.py','scripts/phase1_validate_stress.py']*3)
        self.assertEqual(commands[6:],['scripts/phase1_evaluate.py','scripts/phase1_analyze_stress.py']*3)

    def test_frozen_audit_materials_and_forms_cannot_be_substituted(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_audit import validate_materials
        from oranllm.provenance import file_hash
        import pandas as pd
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source.jsonl'
            dataset=pd.DataFrame([dict(qid=i,difficulty=('easy','medium','hard')[i//150],
                question='Synthetic fixture '+str(i),choices=['A','B','C','D'],answer=0) for i in range(450)])
            dataset.to_json(source,orient='records',lines=True)
            selected=pd.concat([g.sample(40,random_state=1234) for _,g in dataset.groupby('difficulty')]).sort_values('qid')
            selected.to_json(root/'items.jsonl',orient='records',lines=True)
            manifest=dict(n=120,seed=1234,source_sha256=file_hash(source),items_sha256=file_hash(root/'items.jsonl'))
            (root/'manifest.json').write_text(json.dumps(manifest))
            forms=selected[['qid']].assign(verdict='',correct_option='',evidence='',notes='')
            for rater in ('rater1','rater2'): forms.to_csv(root/f'{rater}.csv',index=False)
            verified=validate_materials(root,source)
            self.assertEqual(verified['forms']['rater1']['blank_verdicts'],120)
            material=(root/'items.jsonl').read_text()
            rows=[json.loads(s) for s in material.splitlines()]
            rows[0]['question']='Substituted question'
            (root/'items.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            manifest['items_sha256']=file_hash(root/'items.jsonl')
            (root/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'frozen stratified sample'):
                validate_materials(root,source)
            (root/'items.jsonl').write_text(material)
            manifest['items_sha256']=file_hash(root/'items.jsonl')
            (root/'manifest.json').write_text(json.dumps(manifest))
            forms.iloc[0,forms.columns.get_loc('qid')]=forms.iloc[1].qid
            forms.to_csv(root/'rater1.csv',index=False)
            with self.assertRaisesRegex(ValueError,'schema/membership'):
                validate_materials(root,source)

    def test_stress_validation_precedes_expensive_inference(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_execute
        called=[]
        def run(script,*args):
            called.append(script)
            if script=='scripts/phase1_validate_stress.py':
                raise ValueError('Synthetic invalid dataset')
        with patch.object(phase1_execute,'wait_dataset'),patch.object(phase1_execute,'registry',
                return_value={'fixture':{'path':__file__}}),patch.object(phase1_execute,'run',side_effect=run):
            with self.assertRaisesRegex(ValueError,'Synthetic invalid dataset'):
                phase1_execute.stress(True)
        self.assertEqual(called,['scripts/phase1_stress.py','scripts/phase1_validate_stress.py'])

    def test_primary_protocol_rejects_uncontrolled_output_budget(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_postprocess import verify_task_protocol
        from phase1_evaluate import prompt
        from oranllm.provenance import digest
        items=[dict(qid=1,question='Synthetic fixture only',choices=['A','B','C','D'])]
        identity=dict(dataset_sha256=digest(items),prompt_sha256=digest([prompt(items[0],0)]),
            parser='l0-v1',max_tokens=8,context=2048,temperature=0,seed=1234)
        from oranllm.provenance import file_hash
        root=Path(__file__).resolve().parents[1]
        identity['sources']={p:file_hash(root/p) for p in ['src/oranllm/llm.py','src/oranllm/kpm.py',
            'sim/oran-kpm-scenario.cc','src/level0_eval.py','src/level1_eval.py','src/level2_eval.py']}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'result.jsonl'
            def write():
                Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            write();verify_task_protocol(path,items,0)
            identity['max_tokens']=1024;write()
            with self.assertRaisesRegex(ValueError,'Nonuniform primary/stress'):
                verify_task_protocol(path,items,0)
            identity['max_tokens']=8;identity.pop('sources');write()
            with self.assertRaisesRegex(ValueError,'local source identity mismatch'):
                verify_task_protocol(path,items,0)

    def test_final_artifact_and_native_template_match_results(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_postprocess import verify_model_identity
        from oranllm.provenance import digest
        manifest=dict(model='fixture',configuration={'key':'fixture','path':'not-read','family':'test'},
            artifact_sha256='actual-weight',effective_template_override={'sha256':'native-template'})
        identity=dict(model={'key':'fixture','family':'test'},artifact_sha256='actual-weight',
            serving={'chat_template_file_sha256':'native-template'})
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'fixture.jsonl'
            def write():
                Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            write();verify_model_identity(path,manifest)
            identity['artifact_sha256']='wrong-weight';write()
            with self.assertRaisesRegex(ValueError,'model/artifact disagrees'):
                verify_model_identity(path,manifest)
            identity['artifact_sha256']='actual-weight';identity['serving']['chat_template_file_sha256']='fallback';write()
            with self.assertRaisesRegex(ValueError,'native template disagrees'):
                verify_model_identity(path,manifest)

    def test_result_completeness_identity_and_simulation_errors(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_postprocess import verify_result
        from oranllm.provenance import digest
        items=[dict(id='a'),dict(id='b')]
        identity=dict(dataset_sha256=digest(items))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'result.jsonl'
            meta=Path(str(path)+'.meta.json')
            meta.write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            def write(rows):
                path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            write([dict(id='a',success=False),dict(id='b',success=True)])
            verify_result(path,items,2)
            write([dict(id='a',valid=False),dict(id='b',valid=True)])
            verify_result(path,items,2,require_scoring=False)
            with self.assertRaisesRegex(ValueError,'Unresolved execution error'):
                verify_result(path,items,2)
            write([dict(id='a',success=False)]*2)
            with self.assertRaisesRegex(ValueError,'Incomplete/duplicate'):
                verify_result(path,items,2)
            write([dict(id='a',success=False),dict(id='b',success=False,sim_error='transient')])
            with self.assertRaisesRegex(ValueError,'Unresolved execution error'):
                verify_result(path,items,2)
            identity['dataset_sha256']='wrong'
            meta.write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            with self.assertRaisesRegex(ValueError,'Invalid final result identity'):
                verify_result(path,items,2)

    def test_measurements_reject_wrong_tier_nonfinite_and_foreign_tasks(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_postprocess as final
        from oranllm.provenance import digest,file_hash
        items=[dict(qid='a')];tier='Apple-CPU-single-stream'
        identity=dict(dataset_sha256=digest(items),parser='observed-task-latency-v2',
            temperature=0,seed=1234,max_tokens=8,context=2048,serving={'ngl':'0'},
            model={'measurement_source_sha256':file_hash(final.ROOT/'scripts/phase1_task_latency.py')})
        row=dict(item_id='a',tier=tier,level=0,task_s=1,inference_request_s=.9,simulation_s=0)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'measurement.jsonl'
            def write():
                path.write_text(json.dumps(row)+'\n')
                Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            write();final.verify_measurement(path,items,tier,0)
            identity['serving']['ngl']='99';write()
            with self.assertRaisesRegex(ValueError,'tier conflicts'):
                final.verify_measurement(path,items,tier,0)
            identity['serving']['ngl']='0';row['task_s']=float('nan');write()
            with self.assertRaisesRegex(ValueError,'Invalid measurement duration'):
                final.verify_measurement(path,items,tier,0)
            row['task_s']=1;row['item_id']='foreign';write()
            with self.assertRaisesRegex(ValueError,'Incomplete/foreign'):
                final.verify_measurement(path,items,tier,0)
            row['item_id']='a';row['task_s']=.5;write()
            with self.assertRaisesRegex(ValueError,'Inconsistent task versus component'):
                final.verify_measurement(path,items,tier,0)


class StressAnalysisTests(unittest.TestCase):
    def test_borderline_macro_metrics_use_four_present_fault_classes(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_analyze_stress import summarize
        labels=['congestion','coverage','interference','slice_imbalance']
        items=[dict(id=label,label=label) for label in labels]
        answers=[dict(id=label,pred=label,correct=True) for label in labels]
        result=summarize(items,answers,'borderline','fixture')
        self.assertEqual(result['balanced_accuracy'],1)
        self.assertEqual(result['macro_f1'],1)
        self.assertNotIn('normal',result['metric_labels'])
        for answer in answers:
            answer.update(pred='normal',correct=False)
        result=summarize(items,answers,'borderline','fixture')
        self.assertEqual(result['balanced_accuracy'],0)
        self.assertEqual(result['top_label'],1)

    def test_rounded_stress_exclusions_are_independent_of_model_answers(self):
        from phase1_analyze_stress import rendered_sensitivity
        items=[dict(id='a',label='coverage',report={'visible':True}),
               dict(id='b',label='coverage',report={'visible':False})]
        a=[dict(id=r['id'],pred='coverage',correct=True) for r in items]
        b=[dict(id=r['id'],pred='normal',correct=False) for r in items]
        with patch('phase1_rendered_precision.reconstruct_report',side_effect=lambda r:r),\
             patch('oranllm.kpm.summary',side_effect=lambda r:r),\
             patch('oranllm.kpm.symptoms_match',side_effect=lambda label,r:r['visible']):
            first=rendered_sensitivity(items,a,'first');second=rendered_sensitivity(items,b,'second')
        self.assertEqual(first['excluded_ids'],['b'])
        self.assertEqual(first['excluded_ids'],second['excluded_ids'])
        self.assertEqual(first['retained_dataset_sha256'],second['retained_dataset_sha256'])
        self.assertEqual(first['score']['exact_accuracy'],1)
        self.assertEqual(second['score']['exact_accuracy'],0)

    def test_abstentions_do_not_appear_as_operational_success(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_analyze_stress import summarize
        items=[dict(id='n',label='normal'),dict(id='f',label='coverage')]
        answers=[dict(id=r['id'],pred=None,correct=False) for r in items]
        result=summarize(items,answers,'prevalence','fixture')
        self.assertEqual(result['false_alarm_rate'],0)
        self.assertIsNone(result['valid_only_false_alarm_rate'])
        self.assertEqual(result['invalid_normal_rate'],1)
        self.assertEqual(result['invalid_fault_rate'],1)
        self.assertEqual(result['fault_recall'],0)
        self.assertIsNone(result['fault_precision'])
        self.assertEqual(result['per_class']['coverage']['n'],1)
        self.assertGreater(result['exact_accuracy_ci95'][1],0)
        answers[0]['correct']=True
        with self.assertRaisesRegex(ValueError,'correctness disagrees'):
            summarize(items,answers,'prevalence','fixture')

    def test_combined_scoring_and_duplicate_rows(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_analyze_stress import summarize
        items=[dict(id='a',labels=['coverage','congestion']),dict(id='b',labels=['coverage','congestion'])]
        answers=[dict(id='a',pred=['congestion','coverage'],correct=True),dict(id='b',pred=['coverage'],correct=False)]
        result=summarize(items,answers,'combined','fixture')
        self.assertEqual(result['exact_accuracy'],.5)
        self.assertEqual(result['micro_precision'],1)
        self.assertEqual(result['micro_recall'],.75)
        with self.assertRaisesRegex(ValueError,'complete unique'):
            summarize(items,[answers[0]]*2,'combined','fixture')


class ControlledIdentityTests(unittest.TestCase):
    def test_only_declared_prompt_or_offload_changes_are_allowed(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import phase1_analyze_controls as controls
        from oranllm.provenance import digest
        items=[dict(id='a'),dict(id='b')];selected=items[:1]
        fixture_prompt=lambda item,level,variant=0:f"{item['id']}-{variant}"
        with tempfile.TemporaryDirectory() as directory,patch.object(controls,'prompt',side_effect=fixture_prompt):
            a=Path(directory)/'main.jsonl';b=Path(directory)/'alternative.jsonl'
            identity=dict(dataset_sha256=digest(items),prompt_sha256=digest(['a-0','b-0']),
                seed=1234,artifact_sha256='fixed',serving={'ngl':'99','threads':6})
            alternative={**identity,'dataset_sha256':digest(selected),'prompt_sha256':digest(['a-1'])}
            a.write_text(''.join(json.dumps(dict(id=r['id'],pred='normal',raw='normal',correct=True))+'\n' for r in items))
            b.write_text(json.dumps(dict(id='a',pred='coverage',raw='coverage',correct=False))+'\n')
            def write():
                for path,ident in ((a,identity),(b,alternative)):
                    Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=ident,identity_sha256=digest(ident),host='fixture',machine='fixture')))
            write()
            result=controls.contrast(1,items,selected,a,b,'paraphrase1')
            self.assertEqual(result['flips'],1)
            self.assertEqual(result['n'],1)
            alternative['seed']=999;write()
            with self.assertRaisesRegex(ValueError,'Uncontrolled experiment identity'):
                controls.contrast(1,items,selected,a,b,'paraphrase1')
            alternative['seed']=1234;alternative['prompt_sha256']=digest(['a-0']);write()
            with self.assertRaisesRegex(ValueError,'Expected CPU versus Metal'):
                controls.contrast(1,items,selected,a,b,'CPU-vs-Metal')
            alternative['serving']={'ngl':'0','threads':6};write()
            self.assertEqual(controls.contrast(1,items,selected,a,b,'CPU-vs-Metal')['flip_rate'],1)
            alternative['artifact_sha256']='different-weight';write()
            with self.assertRaisesRegex(ValueError,'Uncontrolled experiment identity'):
                controls.contrast(1,items,selected,a,b,'CPU-vs-Metal')


class StressDatasetValidationTests(unittest.TestCase):
    def test_real_boundary_pilot_and_corrupt_margin(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_validate_stress import validate
        path=Path('data/phase1/pilots/stress_boundary_v3/borderline.jsonl')
        items=[json.loads(s) for s in path.read_text().splitlines()]
        generation=json.loads(Path(str(path)+'.generation.json').read_text())
        result=validate(items,'borderline',True,generation['attempts'])
        self.assertEqual(result['errors'],[])
        items[0]['margin']=.8
        result=validate(items,'borderline',True,generation['attempts'])
        self.assertIn('invalid boundary margin: '+items[0]['id'],result['errors'])

    def test_real_combined_counterfactual_pilot(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_validate_stress import validate
        path=Path('data/phase1/pilots/stress_smoke/combined.jsonl')
        items=[json.loads(s) for s in path.read_text().splitlines()]
        generation=json.loads(Path(str(path)+'.generation.json').read_text())
        result=validate(items,'combined',True,generation['attempts'])
        self.assertEqual(result['errors'],[])
        items[0]['counterfactuals']['both_fixed']['visible']=False
        result=validate(items,'combined',True,generation['attempts'])
        self.assertIn('invalid counterfactual both_fixed: '+items[0]['id'],result['errors'])


class HumanAuditInfrastructureTests(unittest.TestCase):
    def test_synthetic_unanimous_ratings_have_undefined_kappa(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import pandas as pd
        from phase1_audit import audit_summary
        items=[dict(qid=i,choices=['A','B','C','D'],answer=0) for i in (1,2)]
        frame=pd.DataFrame([dict(qid=i,verdict='correct',correct_option=0,evidence='synthetic test evidence',notes='fixture only') for i in (1,2)])
        _,_,result=audit_summary(frame,frame.copy(),items)
        self.assertIsNone(result['kappa'])
        self.assertEqual(result['agreement'],1)
        self.assertEqual(result['flagged_rate'],0)
        self.assertEqual(result['disagreement_qids'],[])

    def test_same_wrong_verdict_different_options_requires_adjudication(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        import pandas as pd
        from phase1_audit import audit_summary,validate_annotations
        items=[dict(qid=1,choices=['A','B','C','D'],answer=0)]
        a=pd.DataFrame([dict(qid=1,verdict='wrong',correct_option=1,evidence='synthetic test evidence',notes='fixture only')])
        b=a.copy();b.loc[0,'correct_option']=2
        _,_,result=audit_summary(a,b,items)
        self.assertEqual(result['disagreement_qids'],[1])
        self.assertEqual(result['flagged_rate'],1)
        b.loc[0,'correct_option']=0
        with self.assertRaisesRegex(ValueError,'different defensible option'):
            validate_annotations(b,items)
        b['correct_option']=b['correct_option'].astype(object)
        b.loc[0,'correct_option']=''
        # An erroneous question may have no defensible listed option.
        validate_annotations(b,items)


class HeadroomBoundaryTests(unittest.TestCase):
    def test_zero_l0_accuracy_retains_wilson_headroom_uncertainty(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_analyze import analyze
        from oranllm.provenance import digest
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);results=root/'results';results.mkdir();out=root/'out';out.mkdir()
            items=[dict(qid=i,difficulty='easy') for i in (1,2)]
            data=root/'data.jsonl';data.write_text(''.join(json.dumps(r)+'\n' for r in items))
            rows=[dict(qid=i,pred=None,correct=False,latency_s=1,finish_reason='length',completion_tokens=8) for i in (1,2)]
            path=results/'fixture.jsonl';path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            identity=dict(dataset_sha256=digest(items),prompt_sha256='fixture',parser='l0-v1',max_tokens=8,
                context=2048,temperature=0,seed=1234,model={'key':'fixture'},serving={'ngl':'99'})
            Path(str(path)+'.meta.json').write_text(json.dumps(dict(identity=identity,identity_sha256=digest(identity))))
            Path(str(path)+'.exploratory.json').write_text('{"kind":"separate exploratory CUDA return"}\n')
            analyze(0,data,results,out)
            row=json.loads((out/'l0_analysis.json').read_text())['models'][0]
            self.assertEqual(row['headroom_interval_method'],'transformed Wilson')
            self.assertEqual(row['tier'],'NVIDIA-CUDA-single-stream')
            self.assertAlmostEqual(row['headroom_ci95'][0],-1/3)
            self.assertGreater(row['headroom_ci95'][1],row['headroom_ci95'][0])

    def test_stress_figures_cannot_replace_primary_analysis_schema(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from phase1_figures import load_levels
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'l1_analysis.json').write_text(json.dumps({'kind':'primary'}))
            (root/'l1_stress_prevalence_analysis.json').write_text(json.dumps({'kind':'stress'}))
            self.assertEqual(load_levels(root),{1:{'kind':'primary'}})
