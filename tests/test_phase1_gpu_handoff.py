import json
import hashlib
import os
import sys
import tempfile
import unittest
import subprocess
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import phase1_gpu_worker as worker
import phase1_gpu_package as package
import phase1_publish_milestone as publication
import phase1_execute as execution
from phase1_publish_l2 import complete_membership
from phase1_gpu_import import copy_once, receipt_evidence
from phase1_gpu_import_phi4mini import extended_spec, verify_archive
from phase1_postprocess import verify_preserved_inference
from oranllm.provenance import digest,file_hash,experiment_lock


class GPUHandoffTests(unittest.TestCase):
    def test_exploratory_archive_validator_checks_outer_and_inner_hashes(self):
        import tarfile
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'payload.txt';source.write_text('fixture')
            archive=root/'bundle.tar.gz'
            with tarfile.open(archive,'w:gz') as bundle:
                bundle.add(source,arcname='worker/payload.txt')
            internal=root/'bundle.files.sha256'
            internal.write_text(hashlib.sha256(b'fixture').hexdigest()+'  worker/payload.txt\n')
            from oranllm.provenance import file_hash
            verify_archive(archive,internal,file_hash(archive))
            internal.write_text('0'*64+'  worker/payload.txt\n')
            with self.assertRaisesRegex(ValueError,'internal file hash'):
                verify_archive(archive,internal,file_hash(archive))

    def test_phi4mini_extension_is_explicit_unpaired_and_does_not_mutate_base(self):
        base=dict(gpu_models={'1':['base'],'2':['base']},models=[dict(model='base')],
                  llama_cpp_commit_prefix='pinned')
        result=extended_spec(base)
        self.assertEqual(base['gpu_models'],{'1':['base'],'2':['base']})
        self.assertEqual(result['gpu_models']['1'],['base','phi4-mini'])
        row=next(model for model in result['models'] if model['model']=='phi4-mini')
        self.assertEqual(row['configuration']['family'],'general')
        self.assertIn('Unpaired general reference',row['collaborator_addition'])

    def test_delegated_wait_does_not_validate_active_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'results/phase1/l2_v2/model.jsonl'
            path.parent.mkdir(parents=True);path.write_text('{}\n')
            Path(str(path)+'.gpu.json').write_text('{}')
            with patch.object(execution,'ROOT',root),patch.object(execution,'load',return_value=[]), \
                 patch('phase1_postprocess.verify_result') as validate,experiment_lock(path):
                with self.assertRaisesRegex(RuntimeError,'Waiting for validated delegated GPU results'):
                    execution.wait_delegated(2,['model'],Path('data'),False)
                validate.assert_not_called()

    def test_delegated_wait_validates_unlocked_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'results/phase1/l2_v2/model.jsonl'
            path.parent.mkdir(parents=True);path.write_text('{}\n')
            Path(str(path)+'.gpu.json').write_text('{}')
            with patch.object(execution,'ROOT',root),patch.object(execution,'load',return_value=[]), \
                 patch('phase1_postprocess.verify_result') as validate, \
                 patch('phase1_postprocess.verify_answers'),patch('phase1_postprocess.verify_task_protocol'):
                execution.wait_delegated(2,['model'],Path('data'),False)
                validate.assert_called_once()

    def test_delegated_wait_never_hides_corrupt_unlocked_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'results/phase1/l2_v2/model.jsonl'
            path.parent.mkdir(parents=True);path.write_text('{}\n')
            Path(str(path)+'.gpu.json').write_text('{}')
            with patch.object(execution,'ROOT',root),patch.object(execution,'load',return_value=[]), \
                 patch('phase1_postprocess.verify_result',side_effect=ValueError('corrupt')):
                with self.assertRaisesRegex(ValueError,'corrupt'):
                    execution.wait_delegated(2,['model'],Path('data'),False)

    def test_simulation_may_add_scores_but_never_edit_inference(self):
        raw=[{'id':'one','raw':'model output','latency_s':1.25,'pred':None}]
        scored=[{**raw[0],'success':False,'gain':0}]
        verify_preserved_inference(raw,scored)
        for changed in ({**scored[0],'raw':'edited'}, {**scored[0],'latency_s':2.5},
                        {k:v for k,v in scored[0].items() if k!='pred'}):
            with self.assertRaises(ValueError):verify_preserved_inference(raw,[changed])
        with self.assertRaises(ValueError):verify_preserved_inference(raw,scored*2)
    def test_l2_release_does_not_repeat_l1(self):
        self.assertEqual(package.assignments(False)['1'],package.L1)
        self.assertEqual(package.assignments(True)['1'],[])
        self.assertEqual(package.assignments(True)['2'],package.L2)

    def test_unstarted_queue_can_use_one_new_snapshot_without_repeating_finished_l1(self):
        self.assertEqual(package.assignments(True,True)['1'],package.L1)
        self.assertEqual(len(package.assignments(True,True)['1']),4)
        self.assertEqual(set(package.assignments(True,True)['2']),execution.delegated_models(2))
        self.assertEqual(len(execution.delegated_models(2)),19)

    def test_all_delegated_l2_core_runs_wait_instead_of_launching_mac_inference(self):
        with patch.object(execution,'wait_dataset',return_value=Path('fixed.jsonl')), \
             patch.object(execution,'wait_delegated') as waiting, \
             patch.object(execution,'run') as running:
            execution.evaluate(2,False)
            self.assertTrue(waiting.called)
            self.assertFalse(any(call.args[0]=='scripts/phase1_evaluate.py' for call in running.call_args_list))

    def test_cuda_primary_requires_separate_same_host_metal_control_reference(self):
        self.assertEqual(execution.control_reference(1),'results/phase1/l1_v2')
        self.assertEqual(execution.control_reference(2),'results/phase1/l2_metal_reference')
        with patch.object(execution,'delegated_models',return_value=set()):
            self.assertEqual(execution.control_reference(2),'results/phase1/l2_v2')

    def test_l2_publication_requires_all_environment_quotas(self):
        rows=[{'id':f'{env}-{i}','env_type':env} for env in
              ('congestion','coverage','interference','slice_imbalance') for i in range(60)]
        self.assertTrue(complete_membership(rows))
        self.assertFalse(complete_membership(rows[:-1]))
        duplicated=rows.copy();duplicated[-1]=duplicated[0]
        self.assertFalse(complete_membership(duplicated))
        wrong=[dict(row) for row in rows];wrong[-1]['env_type']='congestion'
        self.assertFalse(complete_membership(wrong))

    def test_publication_scope_rejects_historical_and_outside_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();(root/'handoff').mkdir();(root/'handoff'/'safe').write_text('release')
            (root/'data').mkdir();(root/'data'/'historical').write_text('old')
            with patch.object(publication,'ROOT',root):
                self.assertEqual(publication.check_paths(['handoff/safe']),['handoff/safe'])
                with self.assertRaises(ValueError):
                    publication.check_paths(['data/historical'])
                with self.assertRaises(ValueError):
                    publication.check_paths(['../outside'])

    def test_publication_wrong_branch_precedes_any_network_write(self):
        with patch.object(publication,'git',return_value='main\n') as mocked:
            with self.assertRaises(RuntimeError):
                publication.publish(['TODO_PHASE1_GPU.md'],'Do not publish')
            self.assertEqual(mocked.call_count,1)

    def test_publication_rejects_remote_advance_before_push(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();(root/'handoff').mkdir();(root/'handoff'/'new').write_text('new')
            def fake_git(*args,**kwargs):
                if args==('branch','--show-current'):return 'phase1-benchmark\n'
                if args==('rev-parse',publication.REF):return 'known\n'
                if args[0]=='ls-remote':return 'main refs/heads/main\n'
                if args==('rev-parse','FETCH_HEAD'):return 'someone-else\n'
                return ''
            with patch.object(publication,'ROOT',root),patch.object(publication,'git',side_effect=fake_git) as mocked:
                with self.assertRaises(RuntimeError):publication.publish(['handoff/new'],'milestone')
                self.assertFalse(any(call.args[0]=='push' for call in mocked.call_args_list))

    def test_publication_preserves_old_immutable_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();(root/'handoff').mkdir();(root/'handoff'/'old').write_text('replacement')
            def fake_git(*args,**kwargs):
                if args==('branch','--show-current'):return 'phase1-benchmark\n'
                if args in [('rev-parse',publication.REF),('rev-parse','FETCH_HEAD')]:return 'known\n'
                if args[0]=='ls-remote':return 'main refs/heads/main\n'
                if args[0]=='show':return b'original'
                return ''
            with patch.object(publication,'ROOT',root),patch.object(publication,'git',side_effect=fake_git) as mocked,patch.object(publication.subprocess,'run',return_value=subprocess.CompletedProcess([],0)):
                with self.assertRaises(ValueError):publication.publish(['handoff/old'],'milestone')
                self.assertFalse(any(call.args[0]=='push' for call in mocked.call_args_list))

    def test_archive_deterministic(self):
        self.assertEqual(package.archive({'b':b'two','a':b'one'}),
                         package.archive({'a':b'one','b':b'two'}))

    def test_cuda_environment_records_trace_logging_and_removes_ambient_overrides(self):
        with patch.dict(os.environ, {'LLAMA_ARG_CTX_SIZE':'123', 'LLAMA_ARG_LOG_VERBOSITY':'3',
                                     'LLM_BASE_URL':'http://unreviewed-server'}, clear=True):
            worker.configure_server_environment(Path('/fixed/server'), 16)
            self.assertEqual(os.environ['LLAMA_ARG_LOG_VERBOSITY'], '4')
            self.assertEqual(os.environ['LLAMA_ARG_CACHE_RAM'], '0')
            self.assertEqual(os.environ['LLM_NGL'], '16')
            self.assertEqual(os.environ['LLM_THREADS'], '6')
            self.assertNotIn('LLAMA_ARG_CTX_SIZE', os.environ)
            self.assertNotIn('LLM_BASE_URL', os.environ)

    def test_cuda_resume_hardware_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'model.jsonl';server=Path(directory)/'server';server.write_bytes(b'fixed-binary')
            context={'gpus':['NVIDIA device, 8192, driver-a'],'machine':'x86_64'}
            worker.bind_hardware(path,context,server,99,{'version':'gpu-v2'})
            path.write_text('completed answer\n')
            worker.bind_hardware(path,context,server,99,{'version':'gpu-v2'})
            with self.assertRaises(ValueError):
                worker.bind_hardware(path,{**context,'gpus':['different device']},server,99,{'version':'gpu-v2'})
            with self.assertRaises(ValueError):
                worker.bind_hardware(path,context,server,16,{'version':'gpu-v2'})
            unbound=Path(directory)/'old.jsonl';unbound.write_text('old answer\n')
            with self.assertRaises(ValueError):
                worker.bind_hardware(unbound,context,server,99,{'version':'gpu-v2'})

    def test_partial_dataset_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'partial.jsonl'
            path.write_text('{"id":"one"}\n')
            with self.assertRaises(ValueError):
                package.dataset(path,240)

    def test_l2_unreleased(self):
        with self.assertRaises(ValueError):
            worker.check_dataset({'datasets':{'2':None}},2)

    def test_manifest_drift_and_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve(); source=root/'source.py';source.write_text('original')
            spec={'files_sha256':{'source.py':file_hash(source)}}
            manifest=root/'manifest.json';manifest.write_text(json.dumps({'manifest':spec,'sha256':digest(spec)}))
            with patch.object(worker,'ROOT',root):
                self.assertEqual(worker.check_manifest(manifest),spec)
                source.write_text('changed')
                with self.assertRaises(ValueError):
                    worker.check_manifest(manifest)
                spec={'files_sha256':{'../outside': 'invalid'}}
                manifest.write_text(json.dumps({'manifest':spec,'sha256':digest(spec)}))
                with self.assertRaises(ValueError):
                    worker.check_manifest(manifest)

    def test_cuda_requires_this_model_and_positive_layers(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);out=root/'run';logs=out/'server_logs'/'launch';logs.mkdir(parents=True)
            runtime=logs/'runtime.json'
            runtime.write_text(json.dumps({'model':'other','command':['server','-ngl','99']}))
            log=logs/'llama-server-target.log';log.write_text('ggml_cuda_init\noffloaded 10/10 layers to GPU')
            with patch.object(worker,'ROOT',root):
                with self.assertRaises(ValueError):
                    worker.cuda_evidence(out,'target',99)
                runtime.write_text(json.dumps({'model':'target','command':['server','-ngl','99']}))
                self.assertEqual(worker.cuda_evidence(out,'target',99)[0]['offloaded_layers'],10)
                log.write_text('ggml_cuda_init\noffloaded 0/10 layers to GPU')
                with self.assertRaises(ValueError):
                    worker.cuda_evidence(out,'target',99)
                with self.assertRaises(ValueError):
                    worker.cuda_evidence(out,'target',16)

    def test_cuda_allocation_without_initialization_banner(self):
        body = 'offloaded 16/49 layers to GPU\nCUDA0 model buffer size = 2739.88 MiB\n'
        self.assertEqual(worker.cuda_log_summary(body),
                         {'offloaded_layers':16,'cuda_model_buffer_mib':2739.88})
        self.assertEqual(worker.cuda_log_summary(body.replace('CUDA0','CUDA1'))['offloaded_layers'],16)
        for bad in (body.replace('16/49','0/49'),body.replace('16/49','50/49'),
                    body.replace('CUDA0','CPU'),body.replace('2739.88','0'),
                    'system_info: CUDA architecture 750\noffloaded 16/49 layers to GPU'):
            with self.assertRaises(ValueError):
                worker.cuda_log_summary(bad)

    def test_tele_verbosity_three_requires_exact_live_server_gpu_memory_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);out=root/'run';logs=out/'server_logs'/'launch';logs.mkdir(parents=True)
            runtime=logs/'runtime.json'
            process=dict(method='nvidia-smi-compute-pid',server_pid=321,
                         gpu_inventory=['NVIDIA test GPU'],process_memory_mib=2048.0,
                         sampled_utc='2026-10-12T00:00:00+00:00')
            runtime.write_text(json.dumps({'model':'target','command':['server','-ngl','99','-c','8192','-t','6','-np','1'],
                                           'process_id':321,'cuda_process_evidence':process}))
            log=logs/'llama-server-target.log';log.write_text('template startup at verbosity 3\n')
            with patch.object(worker,'ROOT',root):
                entry=worker.cuda_evidence(out,'target',99,3)[0]
            self.assertEqual(entry['evidence_rule'],'nvidia-smi-compute-pid-v1')
            self.assertIsNone(entry['offloaded_layers'])
            source=out/'target.jsonl';source.write_text('{}\n')
            runtime_rel=str(runtime.relative_to(root));log_rel=str(log.relative_to(root))
            spec={'gpu_models':{'2':['target']},'llama_cpp_commit_prefix':'pinned',
                  'files_sha256':{'scripts/phase1_gpu_worker.py':'worker-hash'},
                  'serving_overrides':{'log_verbosity':3}}
            identity={'serving':{'server_sha256':'server-hash','ngl':99,'threads':6}}
            receipt={'smoke':False,'n':240,'level':2,'model':'target','server_sha256':'server-hash',
                     'ngl':99,'threads':6,'server_version':'pinned build','worker_source_sha256':'worker-hash',
                     'tier':'NVIDIA-CUDA-single-stream','hardware':{'gpus':['NVIDIA test GPU']},
                     'log_verbosity':3}
            entry.update(log=log_rel,runtime=runtime_rel,sha256=file_hash(log),runtime_sha256=file_hash(runtime))
            receipt['cuda_log_evidence']=[entry]
            with patch.dict(os.environ,{},clear=True):
                receipt_evidence(receipt,spec,identity,root)
                runtime.write_text(json.dumps({'model':'target','command':['server','-ngl','99','-c','8192','-t','6','-np','1'],
                    'process_id':321,'cuda_process_evidence':{**process,'server_pid':999}}))
                receipt['cuda_log_evidence'][0]['runtime_sha256']=file_hash(runtime)
                with self.assertRaisesRegex(ValueError,'does not bind'):
                    receipt_evidence(receipt,spec,identity,root)

    def test_televerb3_process_vram_samples_are_hash_and_command_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            launch=root/'results/phase1/gpu_worker/launch';launch.mkdir(parents=True)
            command=['/opt/llama-server','-m','/models/tele.gguf','--port','8080',
                     '-ngl','99','-c','8192','-t','6','-np','1']
            runtime=launch/'runtime.json'
            runtime.write_text(json.dumps({'model':'llama3.2-1b-tele','command':command}))
            log=launch/'llama-server-llama3.2-1b-tele.log';log.write_text('verbosity 3\n')
            samples=launch/'llama3.2-1b-tele.jsonl.gpu_samples.jsonl'
            sample={'pid':1234,'used_mib':1024.0,'gpu_uuid':'GPU-test','command':command}
            samples.write_text(json.dumps(sample)+'\n')
            serving=dict(server_sha256='server-hash',ngl=99,threads=6)
            exception={'rule':'televerb3-smi-v1','note':'documented reason'}
            identity={'serving':serving,'serving_exception':exception}
            evidence={'log':str(log.relative_to(root)),'sha256':file_hash(log),
                      'runtime':str(runtime.relative_to(root)),'runtime_sha256':file_hash(runtime),
                      'evidence_rule':'nvidia-smi-process-vram-v1','offloaded_layers':None,
                      'samples_file':str(samples.relative_to(root)),'samples_sha256':file_hash(samples),
                      'samples':1,'max_process_vram_mib':1024.0,'pids':[1234], 'gpu_uuid':'GPU-test'}
            receipt={'smoke':False,'n':240,'level':2,'model':'llama3.2-1b-tele',
                     'server_sha256':'server-hash','ngl':99,'threads':6,
                     'server_version':'pinned build','worker_source_sha256':'worker-hash',
                     'tier':'NVIDIA-CUDA-single-stream','hardware':{'gpus':['NVIDIA test GPU']},
                     'log_verbosity':3,'cuda_evidence_rule':'nvidia-smi-process-vram-v1',
                     'serving_exception':exception,'cuda_log_evidence':[evidence]}
            spec={'gpu_models':{'2':['llama3.2-1b-tele']},'llama_cpp_commit_prefix':'pinned',
                  'files_sha256':{'scripts/phase1_gpu_worker.py':'worker-hash'},
                  'serving_overrides':{'log_verbosity':4}}
            receipt_evidence(receipt,spec,identity,root)
            samples.write_text(json.dumps({**sample,'command':command[:-1]+['2']})+'\n')
            with self.assertRaisesRegex(ValueError,'hash'):
                receipt_evidence(receipt,spec,identity,root)

    def test_supplied_cuda_log_regression(self):
        root=ROOT/'results/phase1/gpu_transfers/gpu-v1-partial-db254cbaf6a7'
        logs=list(root.glob('worker/gpu-v1/results/phase1/gpu_worker/gpu-v1/ngl16/l1/smoke/server_logs/*/llama-server-gemma3-12b.log'))
        self.assertEqual(len(logs),1)
        self.assertEqual(worker.cuda_log_summary(logs[0].read_text())['offloaded_layers'],16)

    def test_importer_validates_supplied_cuda_allocation(self):
        # Exercise evidence validation only; smoke rows are never imported as a full run.
        root=ROOT/'results/phase1/gpu_transfers/gpu-v1-partial-db254cbaf6a7'
        path=next(root.glob('worker/gpu-v1/results/phase1/gpu_worker/gpu-v1/ngl16/l1/smoke/*.receipt.json'))
        receipt=json.loads(path.read_text())
        receipt.update(smoke=False,n=600)
        spec=json.loads((ROOT/'handoff/gpu-v1/manifest.json').read_text())['manifest']
        sidecar=Path(str(path).removesuffix('.receipt.json')+'.meta.json')
        identity=json.loads(sidecar.read_text())['identity']
        transfer=root/'worker/gpu-v1'
        receipt_evidence(receipt,spec,identity,transfer)
        receipt['cuda_log_evidence'][0]['cuda0_model_buffer_mib']=999
        with self.assertRaises(ValueError):
            receipt_evidence(receipt,spec,identity,transfer)

    def test_copy_never_replaces_different_result(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'source';target=Path(directory)/'target';source.write_text('original')
            copy_once(source,target);copy_once(source,target)
            source.write_text('replacement')
            with self.assertRaises(ValueError):
                copy_once(source,target)
            self.assertEqual(target.read_text(),'original')

    def test_answer_foreign_and_protocol_refused(self):
        with self.assertRaises(ValueError):
            worker.validate_rows([{'id':'foreign'}],[{'id':'expected'}],1)
        with self.assertRaises(ValueError):
            worker.validate_rows([{'id':'expected','parser':2,'max_tokens':1024,'prompt_variant':0}],
                                 [{'id':'expected','label':'normal'}],1)


if __name__=='__main__':
    unittest.main()
