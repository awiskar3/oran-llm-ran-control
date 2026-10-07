"""Experimental LongRoPE repack: preserve all learned tensor bytes unchanged."""
import hashlib
import math
import os
import struct
from pathlib import Path


def layout(path):
    with Path(path).open('rb') as stream:
        def unpack(fmt):
            size=struct.calcsize('<'+fmt);data=stream.read(size)
            if len(data)!=size:
                raise ValueError('Truncated GGUF layout')
            return struct.unpack('<'+fmt,data)[0]
        def string():
            size=unpack('Q')
            if size>10000000:
                raise ValueError('Unbounded GGUF string')
            data=stream.read(size)
            if len(data)!=size:
                raise ValueError('Truncated GGUF string')
            return data.decode('utf8')
        sizes={0:1,1:1,2:2,3:2,4:4,5:4,6:4,7:1,10:8,11:8,12:8}
        def skip(kind):
            if kind in sizes:
                stream.seek(sizes[kind],1)
            elif kind==8:
                string()
            elif kind==9:
                element=unpack('I');count=unpack('Q')
                if count>10000000:
                    raise ValueError('Unbounded GGUF array')
                if element in sizes:
                    stream.seek(sizes[element]*count,1)
                else:
                    for _ in range(count):
                        skip(element)
            else:
                raise ValueError('Unknown GGUF metadata type')
        if stream.read(4)!=b'GGUF':
            raise ValueError('Not GGUF')
        version=unpack('I');nt=unpack('Q');nm=unpack('Q')
        if version!=3 or nt>100000 or nm>100000:
            raise ValueError('Unsupported GGUF layout')
        keys=[]
        for _ in range(nm):
            key=string()
            if key in keys:
                raise ValueError('Duplicate GGUF key')
            keys.append(key);skip(unpack('I'))
        metadata_end=stream.tell();tensors=[]
        for _ in range(nt):
            name=string();nd=unpack('I')
            if nd>4:
                raise ValueError('Invalid GGUF tensor dimensions')
            dimensions=[unpack('Q') for _ in range(nd)];kind=unpack('I');offset=unpack('Q')
            tensors.append(dict(name=name,dimensions=dimensions,type=kind,offset=offset))
        return dict(version=version,metadata_count=nm,metadata_end=metadata_end,
                    tensor_end=stream.tell(),keys=keys,tensors=tensors)


def pack_string(value):
    data=value.encode('utf8');return struct.pack('<Q',len(data))+data


def repack(source,target,long_factors,short_factors,original_context,attention_factor):
    """Diagnostic only; never overwrite either original or existing target."""
    from oranllm.gguf_meta import read
    source=Path(source);target=Path(target)
    if target.exists() or source.resolve()==target.resolve():
        raise ValueError('New diagnostic target required')
    meta=read(source)['metadata'];arch=meta.get('general.architecture')
    info=layout(source);names={t['name'] for t in info['tensors']}
    if arch!='llama' or any('rope_factors' in name for name in names):
        raise ValueError('Only the missing-factor Llama-layout diagnostic is supported')
    factors=[list(long_factors),list(short_factors)];dims=meta['llama.rope.dimension_count']//2
    if any(len(f)!=dims or any(not math.isfinite(x) or x<=0 for x in f) for f in factors):
        raise ValueError('Invalid LongRoPE factors')
    if not isinstance(original_context,int) or original_context<=0 or not math.isfinite(attention_factor) or attention_factor<=0:
        raise ValueError('Invalid LongRoPE configuration')
    alignment=meta.get('general.alignment',32)
    if not isinstance(alignment,int) or alignment<=0 or alignment>4096:
        raise ValueError('Invalid GGUF alignment')
    aligned=lambda size:(size+alignment-1)//alignment*alignment
    old_start=aligned(info['tensor_end']);old_size=source.stat().st_size-old_start
    if old_size<=0 or any(t['offset']>=old_size for t in info['tensors']):
        raise ValueError('Missing original GGUF tensor payload')
    additions=[('llama.rope.scaling.type',8,pack_string('longrope')),
               ('llama.rope.scaling.original_context_length',4,struct.pack('<I',original_context)),
               ('llama.rope.scaling.attn_factor',6,struct.pack('<f',attention_factor))]
    if any(key in info['keys'] for key,_,_ in additions) or 'llama.rope.scaling.factor' in info['keys']:
        raise ValueError('Existing scaling must not be silently replaced')
    extra_metadata=b''.join(pack_string(key)+struct.pack('<I',kind)+value for key,kind,value in additions)
    offset=aligned(old_size);extra_info=b'';extra_data=b''
    for name,values in zip(('rope_factors_long.weight','rope_factors_short.weight'),factors):
        extra_info+=pack_string(name)+struct.pack('<I',1)+struct.pack('<Q',dims)+struct.pack('<I',0)+struct.pack('<Q',offset)
        data=struct.pack('<'+'f'*dims,*values);extra_data+=data+b'\0'*(aligned(len(data))-len(data));offset+=aligned(len(data))
    target.parent.mkdir(parents=True,exist_ok=True);temporary=target.with_name(target.name+f'.{os.getpid()}.tmp')
    original_hash=hashlib.sha256()
    try:
        with source.open('rb') as incoming,temporary.open('xb') as outgoing:
            outgoing.write(b'GGUF'+struct.pack('<IQQ',3,len(info['tensors'])+2,info['metadata_count']+3))
            incoming.seek(24);outgoing.write(incoming.read(info['metadata_end']-24));outgoing.write(extra_metadata)
            outgoing.write(incoming.read(info['tensor_end']-info['metadata_end']));outgoing.write(extra_info)
            new_start=aligned(outgoing.tell());outgoing.write(b'\0'*(new_start-outgoing.tell()))
            incoming.seek(old_start)
            while chunk:=incoming.read(4*1024*1024):
                original_hash.update(chunk);outgoing.write(chunk)
            outgoing.write(b'\0'*(aligned(old_size)-old_size));outgoing.write(extra_data)
            outgoing.flush();os.fsync(outgoing.fileno())
        check=hashlib.sha256()
        with temporary.open('rb') as stream:
            stream.seek(new_start);remaining=old_size
            while remaining:
                chunk=stream.read(min(remaining,4*1024*1024))
                if not chunk:
                    raise ValueError('Truncated repacked original payload')
                check.update(chunk);remaining-=len(chunk)
        if check.digest()!=original_hash.digest():
            raise ValueError('Original learned payload changed')
        temporary.replace(target)
    except BaseException:
        temporary.unlink(missing_ok=True);raise
    return dict(original_payload_sha256=check.hexdigest(),original_payload_bytes=old_size,
                old_data_offset=old_start,new_data_offset=new_start,
                learned_payload_unchanged=True,added_tensors=2,attention_factor=attention_factor,
                original_context=original_context,
                note='Experimental configuration sensitivity, not a validated faithful reconstruction or a replacement primary model. No learned tensors requantized or trained.')
