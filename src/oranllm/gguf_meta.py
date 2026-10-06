"""Read small GGUF metadata without loading model weights or exposing vocab arrays."""
import hashlib
import struct

SIZES={0:('B',1),1:('b',1),2:('H',2),3:('h',2),4:('I',4),5:('i',4),
       6:('f',4),7:('?',1),10:('Q',8),11:('q',8),12:('d',8)}


def read(path):
    with open(path,'rb') as stream:
        def unpack(fmt):
            size=struct.calcsize('<'+fmt);data=stream.read(size)
            if len(data)!=size:
                raise ValueError('Truncated GGUF metadata')
            return struct.unpack('<'+fmt,data)[0]
        def string(keep=True):
            size=unpack('Q')
            data=stream.read(size)
            if len(data)!=size:
                raise ValueError('Truncated GGUF string')
            return data.decode('utf-8') if keep else None
        def value(kind,keep=True):
            if kind in SIZES:
                return unpack(SIZES[kind][0])
            if kind==8:
                return string(keep)
            if kind==9:
                element=unpack('I');count=unpack('Q')
                if element in SIZES:
                    stream.seek(SIZES[element][1]*count,1)
                elif element==8:
                    for _ in range(count):
                        string(False)
                else:
                    raise ValueError('Unsupported GGUF array type')
                return dict(element_type=element,count=count)
            raise ValueError('Unsupported GGUF metadata type')
        if stream.read(4)!=b'GGUF':
            raise ValueError('Not a GGUF artifact')
        version=unpack('I')
        if version not in (2,3):
            raise ValueError('Unsupported GGUF version')
        tensors=unpack('Q');count=unpack('Q');metadata={}
        for _ in range(count):
            key=string();kind=unpack('I');metadata[key]=value(kind)
        template=metadata.get('tokenizer.chat_template')
        return dict(version=version,tensor_count=tensors,metadata=metadata,
                    chat_template_sha256=hashlib.sha256(template.encode()).hexdigest() if isinstance(template,str) else None,
                    missing_template_policy='llama-server build-specific fallback; inspect runtime logs/properties' if template is None else 'GGUF native template')
