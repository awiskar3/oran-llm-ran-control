"""Local LLM access through llama.cpp's OpenAI-compatible `llama-server`.

`LocalModel` starts a server for one GGUF file, waits for it to load and
exposes `chat()`. All prompts are sent as a single user turn (no system turn)
because some chat templates, e.g. Gemma-2, reject system messages; this keeps
the prompt identical across models.

Decoding is greedy (temperature 0, fixed seed) so runs are reproducible.

Environment variables:
  LLAMA_SERVER   path to llama-server (use a CUDA build for GPU)
  LLM_NGL        layers to offload to GPU (-ngl); 0 = CPU only (default), 99 = all
  LLM_THREADS    CPU threads (default 6)
  LLM_BASE_URL   use an already-running OpenAI-compatible server instead of
                 spawning llama-server (e.g. vLLM/Ollama on a GPU box); the
                 model name sent is the registry key, or LLM_MODEL_NAME if set.
                 With a llama-server router (scripts/l2_host_models.sh) the name
                 selects the model. Connection errors and 5xx replies are retried
                 for up to LLM_RETRY_S seconds (default 3600).
  LLM_API_KEY    bearer token for a remote server started with --api-key
"""

import os
import socket
import subprocess
import time

import requests
import yaml

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LLAMA_SERVER = os.path.expanduser(os.environ.get(
    "LLAMA_SERVER", "/opt/homebrew/bin/llama-server"))


def load_registry(path=None):
    path = path or os.path.join(REPO, "configs", "models.yaml")
    with open(path) as stream:
        cfg = yaml.safe_load(stream)
    model_dir = os.path.expanduser(cfg["model_dir"])
    for k, m in cfg["models"].items():
        m["key"] = k
        m["path"] = os.path.join(model_dir, m["file"])
    return cfg["models"]


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class LocalModel:
    def __init__(self, spec, ctx=8192, threads=None, log_dir=None):
        self.spec = spec
        self.key = spec["key"]
        self.ctx = ctx
        self.threads = threads or int(os.environ.get("LLM_THREADS", "6"))
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.log_dir = log_dir or os.path.join(REPO, "results", "logs")
        self.proc = None
        self.remote = os.environ.get("LLM_BASE_URL")
        if self.remote:
            self.url = self.remote.rstrip("/").removesuffix("/v1")

    def _headers(self):
        key = os.environ.get("LLM_API_KEY")
        return {"Authorization": f"Bearer {key}"} if key else {}

    def _model_name(self):
        return os.environ.get("LLM_MODEL_NAME", self.key)

    def _post(self, body):
        """POST a chat request; on a remote server retry outages instead of failing."""
        deadline = time.time() + float(os.environ.get("LLM_RETRY_S", "3600"))
        wait = 5
        while True:
            try:
                r = requests.post(self.url + "/v1/chat/completions", json=body,
                                  headers=self._headers(), timeout=1800)
                if not (self.remote and r.status_code >= 500):
                    return r
                why = f"HTTP {r.status_code}: {r.text[:200]}"
            except requests.RequestException as e:
                if not self.remote:
                    raise
                why = repr(e)
            if time.time() > deadline:
                raise RuntimeError(f"remote LLM server unavailable: {why}")
            print(f"[{self.key}] server problem ({why}); retrying in {wait}s", flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 120)

    def __enter__(self):
        if self.remote:
            # fail fast on a model the server does not offer, rather than
            # recording every answer as an error
            r = requests.get(self.url + "/v1/models", headers=self._headers(), timeout=30)
            r.raise_for_status()
            ids = {m["id"] for m in r.json().get("data", [])}
            if self._model_name() not in ids:
                raise RuntimeError(f"server {self.url} has no model {self._model_name()!r}; "
                                   f"it offers: {', '.join(sorted(ids))}")
            return self
        if not os.path.exists(self.spec["path"]):
            raise FileNotFoundError(self.spec["path"])
        os.makedirs(self.log_dir, exist_ok=True)
        log = open(os.path.join(self.log_dir, f"llama-server-{self.key}.log"), "w")
        cmd = [LLAMA_SERVER, "-m", self.spec["path"], "--port", str(self.port),
               "-c", str(self.ctx), "-t", str(self.threads), "--jinja",
               "--no-webui", "-np", "1", "-ngl", os.environ.get("LLM_NGL", "0")]
        if self.spec.get('chat_template_file'):
            template=os.path.join(REPO,self.spec['chat_template_file'])
            if not os.path.isfile(template):
                raise FileNotFoundError(template)
            cmd.extend(['--chat-template-file',template])
        self.proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        deadline = time.time() + 600
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early; see {log.name}")
            try:
                if requests.get(self.url + "/health", timeout=2).status_code == 200:
                    return self
            except requests.RequestException:
                pass
            time.sleep(1)
        raise TimeoutError("llama-server did not become healthy")

    def __exit__(self, *exc):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def chat(self, prompt, max_tokens=16, temperature=0.0, stop=None):
        body = {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "seed": 1234,
            "cache_prompt": True,
        }
        if self.remote:
            body["model"] = self._model_name()
        if stop:
            body["stop"] = stop
        if self.spec.get("no_think"):
            body["chat_template_kwargs"] = {"enable_thinking": False}
        t0 = time.time()
        r = self._post(body)
        if r.status_code != 200:
            # e.g. prompt longer than context: record as an empty answer rather than crash
            return {"text": "", "error": r.text[:500], "latency_s": time.time() - t0,
                    "prompt_tokens": None, "completion_tokens": 0, "finish_reason": None}
        j = r.json()
        choice = j["choices"][0]
        msg = choice["message"]
        text = msg.get("content") or ""
        return {
            "text": text,
            "latency_s": round(time.time() - t0, 3),
            "prompt_tokens": j.get("usage", {}).get("prompt_tokens"),
            "completion_tokens": j.get("usage", {}).get("completion_tokens"),
            "reasoning_text": msg.get("reasoning_content"),
            "response_model_id": j.get("model"),
            "timings": j.get("timings", {}),
            "latency_kind": "inference_request_wall_clock",
            "finish_reason": choice.get("finish_reason"),  # "length" = cut off at max_tokens
        }
