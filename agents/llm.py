"""LLM backends with a common function-calling interface.

Messages use the OpenAI shape internally, with tool-call arguments kept as dicts:
    {"role": "assistant", "content": str, "tool_calls": [{"id", "type": "function", "function": {"name", "arguments": dict}}]}
    {"role": "tool", "tool_call_id": str, "name": str, "content": str}

Providers (``llm.provider``):
    ollama         local Ollama server (PRD default family: Qwen / Llama)
    openai_compat  any OpenAI-compatible endpoint (Groq, OpenRouter, Gemini, vLLM, LM Studio)
    hf_local       transformers model on the local GPU/CPU (Qwen2.5-Instruct recommended)
    mock           deterministic heuristic "LLM" for tests and plumbing dry-runs only
Every provider can be wrapped in a disk cache (``llm.cache: true``) so repeated runs are
free and reproducible (risk mitigation for API rate limits).
"""

from __future__ import annotations

import difflib
import hashlib
import json
import logging
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from core.paths import CACHE, ensure
from core.tokens import count_tokens

log = logging.getLogger(__name__)
_TOOL_USE_RETRIES = 3  # resamples after a provider rejects a tool call that could not be repaired


class ContextOverflow(RuntimeError):
    """The prompt does not fit in the model's context window."""


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = field(default_factory=lambda: f"call_{uuid.uuid4().hex[:8]}")


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: float = 0.0
    cached: bool = False

    def to_message(self) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": "assistant", "content": self.content or ""}
        if self.tool_calls:
            msg["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}} for c in self.tool_calls
            ]
        return msg


def _parse_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {"value": val}
    except (json.JSONDecodeError, TypeError):
        return {"_unparsed": str(raw)}


class BaseLLM:
    provider = "base"

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.model = cfg.get("model", "")
        self.temperature = float(cfg.get("temperature", 0.0))
        self.max_tokens = int(cfg.get("max_tokens", 512))
        self.max_context = int(cfg.get("max_context", 32768))
        self.seed = int(cfg.get("seed", 0))
        self.tokenizer_spec = cfg.get("tokenizer", "tiktoken:cl100k_base")

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None, max_tokens: int | None = None) -> LLMResponse:
        raise NotImplementedError

    def complete(self, prompt: str, max_tokens: int = 256) -> str:
        return self.chat([{"role": "user", "content": prompt}], None, max_tokens=max_tokens).content

    def complete_batch(self, prompts: list[str], max_tokens: int = 256) -> list[str]:
        return [self.complete(p, max_tokens) for p in prompts]

    def estimate_tokens(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None) -> int:
        return count_tokens(json.dumps(messages, default=str) + json.dumps(tools or []), self.tokenizer_spec)


# --------------------------------------------------------------------------- Ollama
class OllamaLLM(BaseLLM):
    provider = "ollama"

    def __init__(self, cfg):
        super().__init__(cfg)
        self.host = cfg.get("host") or os.environ.get("OLLAMA_HOST", "http://localhost:11434")

    @staticmethod
    def _convert(messages):
        out = []
        for m in messages:
            if m["role"] == "tool":
                out.append({"role": "tool", "content": m["content"], "tool_name": m.get("name", "")})
            elif m["role"] == "assistant" and m.get("tool_calls"):
                out.append({"role": "assistant", "content": m.get("content", ""),
                            "tool_calls": [{"function": {"name": c["function"]["name"], "arguments": c["function"]["arguments"]}} for c in m["tool_calls"]]})
            else:
                out.append({"role": m["role"], "content": m.get("content", "")})
        return out

    def chat(self, messages, tools=None, max_tokens=None):
        import httpx

        body = {
            "model": self.model, "messages": self._convert(messages), "stream": False,
            "options": {"temperature": self.temperature, "seed": self.seed, "num_ctx": self.max_context, "num_predict": max_tokens or self.max_tokens},
        }
        if tools:
            body["tools"] = tools
        t0 = time.perf_counter()
        r = httpx.post(f"{self.host}/api/chat", json=body, timeout=600)
        r.raise_for_status()
        data = r.json()
        msg = data.get("message", {})
        calls = [ToolCall(c["function"]["name"], _parse_args(c["function"].get("arguments"))) for c in msg.get("tool_calls") or []]
        prompt_tokens = data.get("prompt_eval_count", 0)
        if prompt_tokens >= self.max_context:
            raise ContextOverflow(f"prompt ({prompt_tokens} tokens) filled the {self.max_context}-token context")
        return LLMResponse(msg.get("content", ""), calls, prompt_tokens, data.get("eval_count", 0), (time.perf_counter() - t0) * 1000)


# --------------------------------------------------------------------------- OpenAI-compatible
class OpenAICompatLLM(BaseLLM):
    provider = "openai_compat"

    def __init__(self, cfg):
        super().__init__(cfg)
        self.base_url = cfg.get("base_url", "https://api.groq.com/openai/v1").rstrip("/")
        self.api_key = os.environ.get(cfg.get("api_key_env", "OPENAI_API_KEY"), "")

    @staticmethod
    def _convert(messages):
        out = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                out.append({"role": "assistant", "content": m.get("content") or None,
                            "tool_calls": [{"id": c["id"], "type": "function", "function": {"name": c["function"]["name"], "arguments": json.dumps(c["function"]["arguments"])}} for c in m["tool_calls"]]})
            elif m["role"] == "tool":
                out.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
            else:
                out.append({"role": m["role"], "content": m.get("content", "")})
        return out

    def chat(self, messages, tools=None, max_tokens=None):
        import httpx

        body: dict[str, Any] = {"model": self.model, "messages": self._convert(messages), "temperature": self.temperature,
                                "max_tokens": max_tokens or self.max_tokens, "seed": self.seed}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        tool_use_failures = 0
        for attempt in range(8):
            t0 = time.perf_counter()  # time only the request that succeeds, not rate-limit waits
            r = httpx.post(f"{self.base_url}/chat/completions", json=body, headers=headers, timeout=300)
            text = r.text.lower()
            # a single request bigger than the provider's per-request / per-minute token cap can
            # never succeed; record it like a context overflow instead of retrying forever
            # (also: OpenAI-style APIs cap `tools` at 128 items, so the all-tools baseline cannot even be sent)
            if r.status_code == 413 or (r.status_code in (400, 429) and ("too large" in text or "context" in text
                                                                          or "maximum number of items" in text)):
                raise ContextOverflow(r.text[:300])
            if r.status_code == 429 or r.status_code >= 500:
                try:
                    wait = float(r.headers.get("retry-after", ""))
                except ValueError:
                    wait = 2 ** attempt * 2
                time.sleep(min(60, wait + 0.5))
                continue
            if r.status_code == 400 and "tool_use_failed" in text and tools:
                # The model meant to call a tool but garbled its own tool-call markup (e.g. Qwen on Groq
                # writing `<function=search_function>` or `< parameter name="name">`), and the provider
                # rejected the whole request. Resample a couple of times, then try to repair the output.
                # Repair first (the intent is usually unambiguous and resampling costs a full request
                # against the rate limit), then resample a few times with some temperature.
                calls = repair_tool_calls(_failed_generation(r), tools)
                if calls:
                    log.warning("repaired malformed tool call from %s: %s", self.model, [c.name for c in calls])
                    # the provider reports no usage for rejected requests, so estimate the prompt size
                    est = count_tokens(json.dumps(body["messages"]) + json.dumps(tools), "tiktoken:cl100k_base")
                    return LLMResponse("", calls, est, 0, (time.perf_counter() - t0) * 1000)
                tool_use_failures += 1
                if tool_use_failures <= _TOOL_USE_RETRIES:
                    body["temperature"] = max(self.temperature, 0.7)
                    body["seed"] = self.seed + tool_use_failures
                    continue
            if r.status_code >= 400:
                raise RuntimeError(f"{self.base_url} returned {r.status_code}: {r.text[:500]}")
            break
        else:
            raise RuntimeError(f"{self.base_url} still failing after retries ({r.status_code}): {r.text[:500]}")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        data = r.json()
        msg = data["choices"][0]["message"]
        calls = [ToolCall(c["function"]["name"], _parse_args(c["function"].get("arguments")), c.get("id") or f"call_{i}") for i, c in enumerate(msg.get("tool_calls") or [])]
        usage = data.get("usage", {})
        return LLMResponse(msg.get("content") or "", calls, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), elapsed_ms)


def _failed_generation(r) -> str:
    try:
        return r.json()["error"].get("failed_generation") or ""
    except (ValueError, KeyError, TypeError, AttributeError):
        return ""


_FUNC_RE = re.compile(r"<\s*function\s*=\s*([^>\n]+?)\s*>(.*?)(?:<\s*/\s*function\s*>|$)", re.S)
_PARAM_RES = [
    re.compile(r"<\s*parameter\s*=\s*([\w.-]+)\s*>(.*?)<\s*/\s*parameters?\s*>", re.S),               # <parameter=k>v</parameter>
    re.compile(r"<\s*parameter\s+name\s*=\s*[\"']?([\w.-]+)[\"']?\s*>(.*?)<\s*/\s*parameters?\s*>", re.S),  # < parameter name="k">v</parameter>
]
_JSON_RE = re.compile(r"\{.*\}", re.S)
_LONE_VALUE_RE = re.compile(r"=\s*[\"']([^\"'\n<>]+)")


def _resolve_name(raw: str, names: list[str]) -> str | None:
    """Map a garbled function name onto exactly one offered tool, or give up."""
    raw = raw.strip().strip("\"'")
    if raw in names:
        return raw
    norm = re.sub(r"[\s-]+", "_", raw)
    if norm in names:
        return norm
    low = norm.lower()
    # search_function / searchductory -> search_tools, load_task / loadTT -> load_tool
    by_stem = [n for n in names if len(n.split("_")[0]) >= 4 and low.startswith(n.split("_")[0].lower())]
    if len(by_stem) == 1:
        return by_stem[0]
    close = difflib.get_close_matches(norm, names, n=2, cutoff=0.75)
    return close[0] if len(close) == 1 else None


def _coerce(value: str, prop: dict[str, Any]) -> Any:
    value = value.strip()
    if prop.get("type", "string") == "string":
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def repair_tool_calls(text: str, tools: list[dict[str, Any]]) -> list[ToolCall] | None:
    """Recover tool calls from a provider-rejected generation (Qwen-style ``<function=...>`` markup).

    Strict on purpose: each call must resolve to one offered tool and end up with every required
    parameter, otherwise None is returned and the original error stands.
    """
    specs = {t["function"]["name"]: t["function"].get("parameters") or {} for t in tools if "function" in t}
    calls: list[ToolCall] = []
    for raw_name, inner in _FUNC_RE.findall(text or ""):
        name = _resolve_name(raw_name, list(specs))
        if name is None:
            return None
        schema = specs[name]
        props = schema.get("properties", {})
        args: dict[str, Any] = {}
        for rx in _PARAM_RES:
            for k, v in rx.findall(inner):
                args.setdefault(k, _coerce(v, props.get(k, {})))
        if not args and (m := _JSON_RE.search(inner)):
            try:
                blob = json.loads(m.group(0))
                args = blob if isinstance(blob, dict) else {}
            except json.JSONDecodeError:
                pass
        required = schema.get("required", [])
        if not args and len(required) == 1 and (m := _LONE_VALUE_RE.search(inner)):
            # e.g. `< parameter="utility__get_current_weather">` or `<Cat name="utility__get_current_weather`
            args = {required[0]: _coerce(m.group(1), props.get(required[0], {}))}
        unknown = [k for k in args if k not in props]
        missing = [k for k in schema.get("required", []) if k not in args]
        if len(unknown) == 1 and len(missing) == 1:  # e.g. load_tool(tool=...) -> load_tool(name=...)
            args[missing[0]] = _coerce(str(args.pop(unknown[0])), props.get(missing[0], {}))
            missing = []
        if missing:
            return None
        calls.append(ToolCall(name, {k: v for k, v in args.items() if k in props} if props else args))
    return calls or None


# --------------------------------------------------------------------------- Hugging Face local
_HF_CACHE: dict[str, tuple[Any, Any]] = {}
_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)


class HFLocalLLM(BaseLLM):
    """Runs a chat model with transformers. Tool calls are parsed from the Hermes /
    Qwen2.5 ``<tool_call>{json}</tool_call>`` format produced by its chat template."""

    provider = "hf_local"

    def __init__(self, cfg):
        super().__init__(cfg)
        self.tokenizer_spec = cfg.get("tokenizer", self.model)

    def _load(self):
        if self.model not in _HF_CACHE:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            tok = AutoTokenizer.from_pretrained(self.model)
            dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
            model = AutoModelForCausalLM.from_pretrained(self.model, dtype=dtype)
            if torch.cuda.is_available():
                model = model.to("cuda")
            model.eval()
            _HF_CACHE[self.model] = (tok, model)
        return _HF_CACHE[self.model]

    def _render(self, messages, tools):
        tok, _ = self._load()
        msgs = []
        for m in messages:
            if m["role"] == "tool":
                msgs.append({"role": "tool", "name": m.get("name", ""), "content": m["content"]})
            else:
                msgs.append(m)
        return tok.apply_chat_template(msgs, tools=tools or None, add_generation_prompt=True, tokenize=False)

    def estimate_tokens(self, messages, tools):
        tok, _ = self._load()
        return len(tok(self._render(messages, tools), add_special_tokens=False)["input_ids"])

    def complete_batch(self, prompts: list[str], max_tokens: int = 256) -> list[str]:
        """Greedy generation for many independent prompts at once (left-padded batch)."""
        import torch

        tok, model = self._load()
        tok.padding_side = "left"
        texts = [self._render([{"role": "user", "content": p}], None) for p in prompts]
        inputs = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
        with torch.inference_mode():
            out = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False, pad_token_id=tok.pad_token_id or tok.eos_token_id)
        n_in = inputs["input_ids"].shape[1]
        return [tok.decode(o[n_in:], skip_special_tokens=True) for o in out]

    def chat(self, messages, tools=None, max_tokens=None):
        import torch

        tok, model = self._load()
        prompt = self._render(messages, tools)
        inputs = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
        n_in = inputs["input_ids"].shape[1]
        if n_in + (max_tokens or self.max_tokens) > self.max_context:
            raise ContextOverflow(f"prompt has {n_in} tokens; context is {self.max_context}")
        t0 = time.perf_counter()
        gen_kwargs: dict[str, Any] = {"max_new_tokens": max_tokens or self.max_tokens, "pad_token_id": tok.eos_token_id}
        if tools and self.cfg.get("single_tool_call", True):
            # one tool call per turn: stop right after it instead of generating up to max_tokens
            gen_kwargs.update(stop_strings=["</tool_call>"], tokenizer=tok)
        if self.temperature > 0:
            torch.manual_seed(self.seed)
            gen_kwargs.update(do_sample=True, temperature=self.temperature, top_p=0.9)
        else:
            gen_kwargs.update(do_sample=False)
        with torch.inference_mode():
            out = model.generate(**inputs, **gen_kwargs)
        text = tok.decode(out[0][n_in:], skip_special_tokens=True)
        calls = []
        for m in _TOOL_CALL_RE.finditer(text):
            try:
                obj = json.loads(m.group(1))
                calls.append(ToolCall(obj.get("name", ""), _parse_args(obj.get("arguments", {}))))
            except json.JSONDecodeError:
                continue
        content = _TOOL_CALL_RE.sub("", text).strip()
        return LLMResponse(content, calls, n_in, int(out.shape[1] - n_in), (time.perf_counter() - t0) * 1000)


# --------------------------------------------------------------------------- mock
_ID_RE = re.compile(r"\b([tnm]_\d{3}|ev_\d{3})\b")
_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_CURRENCIES = {"usd": "USD", "dollar": "USD", "inr": "INR", "rupee": "INR", "euro": "EUR", "eur": "EUR", "pound": "GBP", "gbp": "GBP", "yen": "JPY"}


class MockLLM(BaseLLM):
    """A deterministic stand-in used to test the plumbing without a real model.

    Meta mode: search_tools(user text) -> load_tool(top hit) -> call it -> answer.
    Baseline mode: pick the tool whose name/description overlaps the query most.
    Not a benchmark subject: never report its numbers as LLM results.
    """

    provider = "mock"

    def chat(self, messages, tools=None, max_tokens=None):
        from retrieval.text import tokenize

        t0 = time.perf_counter()
        tools = tools or []
        user = next((m["content"] for m in messages if m["role"] == "user"), "")
        called = [c["function"]["name"] for m in messages if m["role"] == "assistant" for c in m.get("tool_calls", [])]
        names = [t["function"]["name"] for t in tools]
        resp = LLMResponse()
        if "search_tools" in names:
            domain = [t for t in tools if t["function"]["name"] not in ("search_tools", "load_tool")]
            uncalled = [t for t in domain if t["function"]["name"] not in called]
            if "search_tools" not in called:
                resp.tool_calls = [ToolCall("search_tools", {"query": user, "k": 5})]
            elif uncalled:
                resp.tool_calls = [ToolCall(uncalled[0]["function"]["name"], self._args(uncalled[0], user))]
            elif "load_tool" not in called:
                last = next(m for m in reversed(messages) if m["role"] == "tool" and m.get("name") == "search_tools")
                try:
                    hits = json.loads(last["content"])["results"]
                    resp.tool_calls = [ToolCall("load_tool", {"name": hits[0]["name"]})] if hits else []
                except (json.JSONDecodeError, KeyError, IndexError):
                    pass
            if not resp.tool_calls:
                resp.content = "Done."
        elif tools and not called:
            q = set(tokenize(user))
            best = max(tools, key=lambda t: len(q & set(tokenize(t["function"]["name"] + " " + t["function"]["description"]))))
            resp.tool_calls = [ToolCall(best["function"]["name"], self._args(best, user))]
        else:
            resp.content = "Done."
        resp.prompt_tokens = self.estimate_tokens(messages, tools)
        resp.completion_tokens = 20
        resp.latency_ms = (time.perf_counter() - t0) * 1000
        return resp

    def complete(self, prompt, max_tokens=256):
        return ""

    @staticmethod
    def _args(tool: dict, text: str) -> dict[str, Any]:
        params = tool["function"]["parameters"].get("properties", {})
        required = tool["function"]["parameters"].get("required", [])
        args: dict[str, Any] = {}
        low = text.lower()
        nums = _NUM_RE.findall(text)
        currencies = [code for word, code in _CURRENCIES.items() if re.search(rf"\b{word}s?\b", low)]
        caps = [w.strip("?,.!'") for w in text.split()[1:] if w[:1].isupper()]
        for name in required:
            spec = params.get(name, {})
            typ = spec.get("type", "string")
            if "enum" in spec:
                args[name] = next((e for e in spec["enum"] if str(e).lower() in low), spec["enum"][0])
            elif typ in ("integer", "number"):
                args[name] = (int if typ == "integer" else float)(float(nums[0])) if nums else 1
            elif typ == "array":
                args[name] = [text]
            elif typ == "boolean":
                args[name] = True
            elif name.endswith("_id") and _ID_RE.search(text):
                args[name] = _ID_RE.search(text).group(1)
            elif name in ("from_currency", "base") and currencies:
                args[name] = currencies[0]
            elif name in ("to_currency", "target") and len(currencies) > 1:
                args[name] = currencies[1]
            elif name in ("city", "location") and caps:
                args[name] = caps[-1]
            else:
                args[name] = text
        return args


# --------------------------------------------------------------------------- cache
class CachedLLM:
    """Disk cache around any backend, keyed on everything that affects the output."""

    def __init__(self, inner: BaseLLM, cache_dir: Path | None = None):
        self.inner = inner
        self.dir = ensure(cache_dir or CACHE / "llm")

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def _key(self, kind: str, payload: Any) -> Path:
        blob = json.dumps({"kind": kind, "provider": self.inner.provider, "model": self.inner.model, "temperature": self.inner.temperature,
                           "seed": self.inner.seed, "payload": payload}, sort_keys=True, default=str)
        return self.dir / f"{hashlib.sha256(blob.encode()).hexdigest()[:32]}.json"

    def chat(self, messages, tools=None, max_tokens=None):
        path = self._key("chat", [messages, tools, max_tokens])
        if path.exists():
            d = json.loads(path.read_text(encoding="utf-8"))
            return LLMResponse(d["content"], [ToolCall(**c) for c in d["tool_calls"]], d["prompt_tokens"], d["completion_tokens"], d["latency_ms"], cached=True)
        resp = self.inner.chat(messages, tools, max_tokens)
        path.write_text(json.dumps(asdict(resp)), encoding="utf-8")
        return resp

    def complete(self, prompt, max_tokens=256):
        path = self._key("complete", [prompt, max_tokens])
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["text"]
        text = self.inner.complete(prompt, max_tokens)
        path.write_text(json.dumps({"text": text}), encoding="utf-8")
        return text

    def complete_batch(self, prompts, max_tokens=256):
        paths = [self._key("complete", [p, max_tokens]) for p in prompts]
        todo = [i for i, p in enumerate(paths) if not p.exists()]
        if todo:
            texts = self.inner.complete_batch([prompts[i] for i in todo], max_tokens)
            for i, t in zip(todo, texts):
                paths[i].write_text(json.dumps({"text": t}), encoding="utf-8")
        return [json.loads(p.read_text(encoding="utf-8"))["text"] for p in paths]


PROVIDERS = {"ollama": OllamaLLM, "openai_compat": OpenAICompatLLM, "hf_local": HFLocalLLM, "mock": MockLLM}


def build_llm(cfg: dict[str, Any]):
    from core.env import load_dotenv

    load_dotenv()
    provider = cfg.get("provider", "mock")
    if provider not in PROVIDERS:
        raise ValueError(f"unknown llm.provider {provider!r}; choose from {sorted(PROVIDERS)}")
    llm = PROVIDERS[provider](cfg)
    if cfg.get("cache", True) and provider != "mock":
        return CachedLLM(llm)
    return llm
