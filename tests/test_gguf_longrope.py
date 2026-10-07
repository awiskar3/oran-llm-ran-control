import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from oranllm.gguf_longrope import repack,layout,pack_string
from oranllm.gguf_meta import read


class LongropeDiagnosticTests(unittest.TestCase):
    def test_repack_preserves_payload_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'source.gguf';target=Path(directory)/'new.gguf'
            metadata=(pack_string('general.architecture')+struct.pack('<I',8)+pack_string('llama')+
                      pack_string('llama.rope.dimension_count')+struct.pack('<II',4,96))
            tensor=pack_string('weight')+struct.pack('<IQIQ',1,1,0,0)
            header=b'GGUF'+struct.pack('<IQQ',3,1,2)+metadata+tensor
            payload=struct.pack('<f',1.25)
            source.write_bytes(header+b'\0'*((-len(header))%32)+payload)
            before=source.read_bytes();result=repack(source,target,[2.]*48,[1.]*48,4096,1.19)
            self.assertEqual(source.read_bytes(),before)
            self.assertEqual(result['original_payload_sha256'],hashlib.sha256(payload).hexdigest())
            with target.open('rb') as stream:
                stream.seek(result['new_data_offset']);self.assertEqual(stream.read(len(payload)),payload)
            self.assertEqual(len(layout(target)['tensors']),3)
            meta=read(target)['metadata']
            self.assertEqual(meta['llama.rope.scaling.type'],'longrope')
            self.assertEqual(meta['llama.rope.scaling.original_context_length'],4096)
            with self.assertRaisesRegex(ValueError,'New diagnostic target'):
                repack(source,target,[2.]*48,[1.]*48,4096,1.19)
            with self.assertRaisesRegex(ValueError,'Invalid LongRoPE factors'):
                repack(source,Path(directory)/'bad.gguf',[2.]*47,[1.]*48,4096,1.19)
            with self.assertRaisesRegex(ValueError,'Invalid LongRoPE configuration'):
                repack(source,Path(directory)/'bad.gguf',[2.]*48,[1.]*48,4096,float('nan'))


if __name__=='__main__':
    unittest.main()
