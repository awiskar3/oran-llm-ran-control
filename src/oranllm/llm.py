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
"""

import os
import socket
import subprocess
import time

import requests
import yaml

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LLAMA_SERVER = os.path.expanduser(os.environ.get(
    "LLAMA_SERVER", "~/llm/llama-b11270/llama-server"))


def load_registry(path=None):
    path = path or os.path.join(REPO, "configs", "models.yaml")
    cfg = yaml.safe_load(open(path))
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

    def __enter__(self):
        if self.remote:
            return self
        if not os.path.exists(self.spec["path"]):
            raise FileNotFoundError(self.spec["path"])
        os.makedirs(self.log_dir, exist_ok=True)
        log = open(os.path.join(self.log_dir, f"llama-server-{self.key}.log"), "w")
        cmd = [LLAMA_SERVER, "-m", self.spec["path"], "--port", str(self.port),
               "-c", str(self.ctx), "-t", str(self.threads), "--jinja",
               "--no-webui", "-np", "1", "-ngl", os.environ.get("LLM_NGL", "0")]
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
            body["model"] = os.environ.get("LLM_MODEL_NAME", self.key)
        if stop:
            body["stop"] = stop
        if self.spec.get("no_think"):
            body["chat_template_kwargs"] = {"enable_thinking": False}
        t0 = time.time()
        r = requests.post(self.url + "/v1/chat/completions", json=body, timeout=1800)
        if r.status_code != 200:
            # e.g. prompt longer than context: record as an empty answer rather than crash
            return {"text": "", "error": r.text[:500], "latency_s": time.time() - t0,
                    "prompt_tokens": None, "completion_tokens": 0}
        j = r.json()
        msg = j["choices"][0]["message"]
        text = msg.get("content") or ""
        return {
            "text": text,
            "latency_s": round(time.time() - t0, 3),
            "prompt_tokens": j.get("usage", {}).get("prompt_tokens"),
            "completion_tokens": j.get("usage", {}).get("completion_tokens"),
        }
