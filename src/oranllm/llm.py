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

Registry entries with `provider: anthropic` go to the Claude API instead
(`AnthropicModel`, chosen by `open_model`): the same single user turn, with
no system prompt, no tools and no other context. The key comes from
ANTHROPIC_API_KEY or the git-ignored file `.anthropic_api_key`. Entries with
`provider: claude-cli` use the Claude Code CLI on the user's login instead
(`ClaudeCLIModel`; no key, but less control, see its docstring).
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
        if "file" in m:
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
            "finish_reason": choice.get("finish_reason"),  # "length" = cut off at max_tokens
        }


class AnthropicModel:
    """Claude through the Messages API, with the same interface as LocalModel.

    Registry fields:
      api_model   model ID sent to the API
      thinking    "off": no reasoning before the answer, like the local models
                  (how to switch it off differs per model, see `thinking_param`);
                  "on": the model cannot switch it off, so it runs adaptive
                  thinking at low effort and gets `think_tokens` on top of the
                  answer budget. Such rows are a separate reasoning configuration.
      thinking_param  request field that switches thinking off: "omit" (default;
                  models that don't think unless asked), "disabled" or
                  "between_tools" (thinking-off form on models that think by default)
      sampling    false for models that reject temperature (Opus 4.7 and later,
                  Sonnet 5 and later); they run at their fixed default sampling
    """

    def __init__(self, spec, **_):
        import anthropic
        self.spec = spec
        self.key = spec["key"]
        key = os.environ.get("ANTHROPIC_API_KEY")
        path = os.path.join(REPO, ".anthropic_api_key")
        if not key and os.path.exists(path):
            key = open(path).read().strip()
        if not key:
            raise RuntimeError("no Anthropic API key: set ANTHROPIC_API_KEY or write .anthropic_api_key")
        self.client = anthropic.Anthropic(api_key=key, max_retries=8, timeout=600)

    def __enter__(self):
        self.client.models.retrieve(self.spec["api_model"])  # fail fast on an unknown model ID
        return self

    def __exit__(self, *exc):
        self.client.close()

    def chat(self, prompt, max_tokens=16, temperature=0.0, stop=None):
        import anthropic
        spec = self.spec
        body = {"model": spec["api_model"], "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}]}
        if spec.get("thinking", "off") == "on":
            # thinking tokens count against max_tokens; give them their own allowance
            body["max_tokens"] = max_tokens + spec.get("think_tokens", 16000)
            body["output_config"] = {"effort": spec.get("effort", "low")}
        elif spec.get("thinking_param", "omit") != "omit":
            body["thinking"] = {"type": spec["thinking_param"]}
        if spec.get("sampling", True):
            body["temperature"] = temperature
        if stop:
            body["stop_sequences"] = stop
        t0 = time.time()
        try:
            r = self.client.messages.create(**body)
        except anthropic.BadRequestError as e:
            return {"text": "", "error": str(e)[:500], "latency_s": time.time() - t0,
                    "prompt_tokens": None, "completion_tokens": 0, "finish_reason": None}
        text = "".join(b.text for b in r.content if b.type == "text")
        finish = {"max_tokens": "length", "end_turn": "stop", "stop_sequence": "stop"}.get(
            r.stop_reason, r.stop_reason)  # "refusal" is kept as is
        return {
            "text": text,
            "latency_s": round(time.time() - t0, 3),
            "prompt_tokens": r.usage.input_tokens,
            "completion_tokens": r.usage.output_tokens,
            "finish_reason": finish,
            "api_model": r.model,
        }


class ClaudeCLIModel:
    """Claude through the Claude Code CLI (`claude -p`), on the user's own login.

    Used when there is no API key. Each prompt is a fresh one-turn session run
    from an empty directory with the default system prompt replaced by an empty
    one, no tools, no skills, no settings files, no MCP servers, no session
    saved and thinking off. What still reaches the model is a short generic
    harness context (about 500 tokens: working directory, OS, date, model name;
    nothing about this study). Differences from LocalModel / AnthropicModel,
    recorded per row and reported:
      * max_tokens cannot be enforced: replies longer than the budget are kept
        whole and flagged with finish_reason "over_budget";
      * temperature cannot be set (the model's default sampling);
      * thinking is requested off; the thinking tokens actually used are recorded.
    Registry field: cli_model (model ID passed to --model).
    """

    def __init__(self, spec, **_):
        import tempfile
        self.spec = spec
        self.key = spec["key"]
        self.cwd = tempfile.mkdtemp(prefix="oranllm-blank-")
        self.cmd = [os.environ.get("CLAUDE_CLI", "claude"), "-p", "--model", spec["cli_model"],
                    "--system-prompt", "", "--tools", "", "--disable-slash-commands",
                    "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
                    "--settings", '{"alwaysThinkingEnabled": false}', "--output-format", "json"]
        self.env = {**os.environ, "MAX_THINKING_TOKENS": "0"}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        import shutil
        shutil.rmtree(self.cwd, ignore_errors=True)

    def _run(self, prompt):
        """One CLI call; retry outages and usage limits instead of recording errors."""
        import json
        deadline = time.time() + float(os.environ.get("LLM_RETRY_S", "21600"))
        wait = 30
        while True:
            p = subprocess.run(self.cmd, input=prompt, cwd=self.cwd, env=self.env,
                               capture_output=True, text=True, timeout=1800)
            try:
                j = json.loads(p.stdout)
            except ValueError:
                j = {"is_error": True, "result": (p.stdout + p.stderr)[:300]}
            if not j.get("is_error"):
                return j
            if time.time() > deadline:
                raise RuntimeError(f"claude CLI keeps failing: {j.get('result')}")
            print(f"[{self.key}] CLI error ({str(j.get('result'))[:150]}); retrying in {wait}s", flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 900)

    def chat(self, prompt, max_tokens=16, temperature=0.0, stop=None):
        t0 = time.time()
        j = self._run(prompt)
        u = j.get("usage", {})
        out = u.get("output_tokens", 0)
        finish = {"max_tokens": "length", "end_turn": "stop"}.get(j.get("stop_reason"), j.get("stop_reason"))
        if out > max_tokens:
            finish = "over_budget"
        return {
            "text": j.get("result") or "",
            "latency_s": round(time.time() - t0, 3),
            "prompt_tokens": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                             + u.get("cache_creation_input_tokens", 0),
            "completion_tokens": out,
            "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"),
            "finish_reason": finish,
            "api_model": ",".join(j.get("modelUsage", {})),
        }


def open_model(spec, **kw):
    """LocalModel for GGUF entries; AnthropicModel or ClaudeCLIModel by `provider`."""
    cls = {"anthropic": AnthropicModel, "claude-cli": ClaudeCLIModel}.get(spec.get("provider"), LocalModel)
    return cls(spec, **kw)
