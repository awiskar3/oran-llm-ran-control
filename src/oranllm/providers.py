"""Explicit vendor adapters; unsupported decoding controls are never silently retried."""
import os
import time
from datetime import datetime, timezone
import requests


class ProviderModel:
    def __init__(self, spec, **kwargs):
        self.spec=spec
        self.provider=spec['provider']
        self.key=spec['key']
        self.key_env=spec['credential_env']

    def __enter__(self):
        if not os.environ.get(self.key_env):
            raise RuntimeError(f'missing credential environment variable {self.key_env}')
        return self

    def __exit__(self, *exc):
        pass

    def chat(self, prompt, max_tokens=16, temperature=0., stop=None):
        key=os.environ[self.key_env]
        model=self.spec['model_id']
        if self.provider=='openai':
            url=self.spec.get('endpoint','https://api.openai.com/v1/chat/completions')
            headers={'Authorization':f'Bearer {key}'}
            body=dict(model=model,messages=[dict(role='user',content=prompt)],max_completion_tokens=max_tokens)
            if self.spec.get('supports_temperature',True):
                body['temperature']=temperature
            if self.spec.get('reasoning_effort'):
                body['reasoning_effort']=self.spec['reasoning_effort']
        elif self.provider=='anthropic':
            url=self.spec.get('endpoint','https://api.anthropic.com/v1/messages')
            headers={'x-api-key':key,'anthropic-version':'2023-06-01'}
            body=dict(model=model,messages=[dict(role='user',content=prompt)],max_tokens=max_tokens,temperature=temperature)
        elif self.provider=='google':
            url=self.spec.get('endpoint',f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent')
            headers={'x-goog-api-key':key}
            body=dict(contents=[dict(role='user',parts=[dict(text=prompt)])],
                      generationConfig=dict(maxOutputTokens=max_tokens,temperature=temperature))
        else:
            raise ValueError('unsupported provider')
        t0=time.perf_counter()
        response=requests.post(url,headers=headers,json=body,timeout=1800)
        response.raise_for_status()
        j=response.json()
        if self.provider=='openai':
            c=j['choices'][0]; text=c['message'].get('content') or ''; finish=c.get('finish_reason')
            usage=j.get('usage',{}); input_tokens=usage.get('prompt_tokens'); output_tokens=usage.get('completion_tokens')
        elif self.provider=='anthropic':
            text=''.join(c.get('text','') for c in j.get('content',[]) if c.get('type')=='text')
            finish=j.get('stop_reason'); usage=j.get('usage',{}); input_tokens=usage.get('input_tokens'); output_tokens=usage.get('output_tokens')
        else:
            c=j.get('candidates',[{}])[0]
            text=''.join(p.get('text','') for p in c.get('content',{}).get('parts',[]) if not p.get('thought'))
            finish=c.get('finishReason'); usage=j.get('usageMetadata',{})
            input_tokens=usage.get('promptTokenCount'); output_tokens=usage.get('candidatesTokenCount')
        returned_model=j.get('model',j.get('modelVersion'))
        allowed=self.spec.get('allowed_response_model_ids',[model])
        if returned_model is not None and returned_model not in allowed:
            raise RuntimeError(f'Unexpected provider model identity: {returned_model!r}; expected {allowed!r}')
        provider_finish=finish
        if finish in ('max_tokens','MAX_TOKENS'):
            finish='length'
        return dict(provider_finish_reason=provider_finish,text=text,latency_s=time.perf_counter()-t0,prompt_tokens=input_tokens,
                    completion_tokens=output_tokens,finish_reason=finish,provider=self.provider,
                    configured_model_id=model,response_model_id=returned_model,usage=usage,
                    reasoning_tokens=usage.get('thoughtsTokenCount',usage.get('completion_tokens_details',{}).get('reasoning_tokens')),
                    access_date=datetime.now(timezone.utc).isoformat(),
                    timing_semantics='API request wall-clock; not hardware-comparable',
                    decoding=dict(requested_temperature=temperature,applied_temperature=body.get('temperature',body.get('generationConfig',{}).get('temperature'))))
