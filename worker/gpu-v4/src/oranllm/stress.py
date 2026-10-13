"""Explicit multi-cause output schema, separate from the primary L1 parser."""
import json
from .scenarios import CLASSES


def parse_multiple(text):
    decoder=json.JSONDecoder()
    candidates=[]
    for index,char in enumerate(text):
        if char!='[':
            continue
        try:
            value,_=decoder.raw_decode(text[index:])
        except ValueError:
            continue
        if isinstance(value,list) and value and all(isinstance(v,str) and v in CLASSES for v in value):
            if len(value)!=len(set(value)) or ('normal' in value and len(value)>1):
                continue
            candidates.append(sorted(value))
    unique={tuple(v) for v in candidates}
    return list(next(iter(unique))) if len(unique)==1 else None
