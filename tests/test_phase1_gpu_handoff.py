import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import phase1_gpu_worker as worker
import phase1_gpu_package as package
from phase1_gpu_import import copy_once
from oranllm.provenance import digest,file_hash


class GPUHandoffTests(unittest.TestCase):
    def test_archive_deterministic(self):
        self.assertEqual(package.archive({'b':b'two','a':b'one'}),
                         package.archive({'a':b'one','b':b'two'}))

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
