"""Provider-agnostic model layer.

Every model is addressed as "provider/model" (e.g. "groq/openai/gpt-oss-120b").
- http providers speak the OpenAI-compatible /chat/completions API (stdlib only, no SDK).
- cli providers run a locally logged-in subscription CLI (codex, gemini, claude).
A chain of models is tried in order: providers without a key are skipped, rate limits
or errors move on to the next model, and over-budget offices only use free models.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .config import OfficeConfig

_VAR = re.compile(r"\$\{(\w+)\}")
_DEFAULTS = {"OLLAMA_HOST": "http://localhost:11434", "OLLAMA_MODEL": "qwen3:8b"}


def _cli_path(spec: dict) -> str | None:
    """The CLI on PATH, or at the install path the provider names (agy lives in ~/.gemini/bin)."""
    return shutil.which(spec["command"]) or (shutil.which(expand(spec["path"])) if spec.get("path") else None)


def expand(value: str) -> str:
    return _VAR.sub(lambda m: os.environ.get(m.group(1)) or _DEFAULTS.get(m.group(1), ""), value)


class AllModelsFailed(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    model: str
    tool_calls: list[dict] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0
    latency: float = 0.0
    tried: list[str] = field(default_factory=list)
    raw_tool_calls: list[dict] = field(default_factory=list)  # echoed back verbatim (Gemini thought signatures)
    effort: str | None = None
    cache_read: int = 0  # only when the provider reports it


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _flatten(messages: list[dict]) -> str:
    parts = []
    for m in messages:
        content = m.get("content") or ""
        if m.get("role") == "tool":
            parts.append(f"[tool result: {m.get('name', '')}]\n{content}")
        else:
            parts.append(f"[{m.get('role', 'user')}]\n{content}")
    return "\n\n".join(parts)


class ModelRouter:
    """Tries a chain of models with fallback, key detection, circuit breaker and budget guard."""

    def __init__(self, cfg: OfficeConfig, memory=None, mock: bool | None = None):
        self.cfg = cfg
        self.memory = memory
        self.mock = mock if mock is not None else os.environ.get("OFFICE_MOCK") == "1"
        self._down: dict[str, float] = {}  # provider -> retry-after timestamp
        self._ollama_ok: tuple[float, bool] | None = None
        self.mock_responder = None  # set by the secretary in mock mode
        self.quota: dict[str, tuple[float, str]] = {}  # provider -> (time, message) of its last quota/limit error
        from .policy import ModelPolicy
        conf = (cfg.raw or {}).get("model_policy")
        self.policy = ModelPolicy(conf, memory, self.is_free) if conf else None

    # ---- discovery -------------------------------------------------------
    def split(self, ref: str) -> tuple[str, str]:
        ref = expand(ref)
        provider, _, model = ref.partition("/")
        return provider, model

    def provider_status(self, provider: str) -> tuple[bool, str]:
        spec = self.cfg.providers.get(provider)
        if not spec:
            return False, "unknown provider"
        if self._down.get(provider, 0) > time.time():
            return False, "temporarily down (rate limit / error)"
        if spec.get("kind") == "cli":
            flag = os.environ.get(spec.get("enable_env", ""), "1")
            if flag != "1":
                return False, f"disabled ({spec.get('enable_env')}!=1)"
            if not _cli_path(spec):
                return False, f"`{spec['command']}` CLI not installed"
            return True, "subscription CLI"
        if spec.get("local"):
            return (True, "local") if self._ollama_alive() else (False, "ollama not running")
        key_env = spec.get("key_env")
        if key_env and not os.environ.get(key_env):
            return False, f"no {key_env}"
        for extra in spec.get("requires_env") or []:
            if not os.environ.get(extra):
                return False, f"no {extra}"
        return True, "api key"

    def _ollama_alive(self) -> bool:
        now = time.time()
        if self._ollama_ok and now - self._ollama_ok[0] < 30:
            return self._ollama_ok[1]
        try:
            host = expand("${OLLAMA_HOST}")
            with urllib.request.urlopen(f"{host}/api/tags", timeout=1.5):
                ok = True
        except Exception:
            ok = False
        self._ollama_ok = (now, ok)
        return ok

    def price(self, ref: str) -> dict:
        ref = expand(ref)
        provider, _ = self.split(ref)
        return self.cfg.pricing.get(ref) or self.cfg.pricing.get(f"{provider}/*") or {}

    def is_free(self, ref: str) -> bool:
        return bool(self.price(ref).get("free"))

    def cost(self, ref: str, tokens_in: int, tokens_out: int) -> float:
        p = self.price(ref)
        if not p or p.get("free"):
            return 0.0
        return (tokens_in * p.get("in", 0) + tokens_out * p.get("out", 0)) / 1_000_000

    def over_budget(self) -> bool:
        if not self.memory:
            return False
        return self.memory.month_spend() >= self.cfg.monthly_budget_usd

    # private context (mail, chats, anything from a private agent) may only reach the user's own machine or the
    # user's paid subscriptions, never a free tier or another third-party API
    PRIVATE_SAFE = {"ollama", "claude_cli", "codex", "antigravity"}
    PRIVATE_DEFAULT = ["claude_cli/sonnet", "ollama/${OLLAMA_MODEL}"]

    def full_chain(self, chain: list[str], private: bool = False) -> list[str]:
        refs = [*chain, *self.cfg.free_chain] if not private else \
            [r for r in chain if expand(r).split("/")[0] in self.PRIVATE_SAFE] or self.PRIVATE_DEFAULT
        seen, out = set(), []
        for ref in refs:
            ref = expand(ref)
            if ref not in seen:
                seen.add(ref)
                out.append(ref)
        return out

    # ---- main entry ------------------------------------------------------
    def complete(self, chain: list[str], messages: list[dict], tools: list[dict] | None = None,
                 json_mode: bool = False, cli_workdir: str | None = None, cli_write: bool = False,
                 timeout: int = 180, private: bool = False, force_free: bool = False, purpose: str = "hard",
                 strong: bool = False, task_id: int | None = None, agent: str = "", skip_local: bool = False) -> LLMResult:
        refs = self.full_chain(chain, private)
        if self.policy:
            planned, notes = self.policy.plan(refs, purpose, strong, task_id, skip_local)
        else:
            planned, notes = [(r, None, "") for r in refs], []
        if self.mock:
            res = self._mock([planned[0][0]] if planned else chain, messages, tools, json_mode)
            if planned:
                res.effort = planned[0][1]
                self._record(task_id, agent, purpose, strong, planned[0][2], res, notes)
            return res
        tried: list[str] = list(notes)
        budget_exceeded = force_free or self.over_budget()
        for ref, effort, tier in planned:
            provider, model = self.split(ref)
            ok, why = self.provider_status(provider)
            if not ok:
                tried.append(f"{ref}: skipped ({why})")
                continue
            if budget_exceeded and not self.is_free(ref):
                tried.append(f"{ref}: skipped (budget reached → free models only)")
                continue
            spec = self.cfg.providers.get(provider)
            if spec is None:
                tried.append(f"{ref}: skipped (unknown provider {provider})")
                continue
            start = time.time()
            try:
                if spec["kind"] == "cli":
                    res = self._cli(provider, spec, model, messages, tools, cli_workdir, cli_write, timeout, effort)
                else:
                    res = self._http(provider, spec, model, messages, tools, json_mode, timeout)
            except Exception as exc:  # noqa: BLE001 — any failure → next model
                msg = str(exc)[:200]
                tried.append(f"{ref}: error ({msg})")
                cli_auth = spec.get("kind") == "cli" and any(
                    w in msg.lower() for w in ("auth", "not supported", "ineligible", "login"))
                if cli_auth or any(code in msg for code in ("429", "401", "402", "403", "quota", "rate", "balance", "limit")):
                    self._down[provider] = time.time() + 300
                    self.quota[provider] = (time.time(), msg)  # a quota error moves on along the same or a lighter class only
                continue
            res.model = ref
            res.latency = time.time() - start
            res.cost = self.cost(ref, res.tokens_in, res.tokens_out)
            res.tried = tried
            res.effort = effort
            self._record(task_id, agent, purpose, strong, tier, res, tried)
            return res
        raise AllModelsFailed("No model in the chain could answer:\n  " + "\n  ".join(tried))

    def _record(self, task_id, agent, purpose, strong, tier, res, why) -> None:
        if self.policy:
            info = {"purpose": purpose, "model": res.model, "tier": tier, "effort": res.effort,
                    "strong_requested": strong, "fallback": why[-6:]}
            if res.cache_read:
                info["cache_read_tokens"] = res.cache_read
            self.policy.record(task_id, agent, info)

    # ---- http (OpenAI compatible) ---------------------------------------
    def _http(self, provider, spec, model, messages, tools, json_mode, timeout) -> LLMResult:
        url = expand(spec["base_url"]).rstrip("/") + "/chat/completions"
        if provider == "gemini":
            messages = _gemini_signatures(messages)
        body: dict = {"model": model, "messages": messages}
        if getattr(self, "temperature", None) is not None:  # set by the benchmark only
            body["temperature"] = self.temperature
        if tools:
            body["tools"] = tools
        if json_mode and provider not in {"anthropic", "ollama"}:
            body["response_format"] = {"type": "json_object"}
        headers = {"Content-Type": "application/json", "User-Agent": "agent-office/0.1"}
        key_env = spec.get("key_env")
        if key_env:
            headers["Authorization"] = f"Bearer {os.environ[key_env]}"
        if provider == "openrouter":
            headers["X-Title"] = "agent-office"
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode())
        except urllib.error.HTTPError as err:
            detail = err.read().decode(errors="ignore")[:200]
            raise RuntimeError(f"HTTP {err.code}: {detail}") from None
        msg = data["choices"][0]["message"]
        usage = data.get("usage") or {}
        calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append({"id": tc.get("id", ""), "name": fn.get("name", ""), "arguments": args})
        # some local fine-tunes (Qwen3 chat template) put the whole answer in the reasoning field
        text = msg.get("content") or ("" if calls else (msg.get("reasoning") or msg.get("reasoning_content") or ""))
        return LLMResult(
            text=text, model="", tool_calls=calls, raw_tool_calls=msg.get("tool_calls") or [],
            tokens_in=int(usage.get("prompt_tokens") or _estimate_tokens(json.dumps(messages))),
            tokens_out=int(usage.get("completion_tokens") or _estimate_tokens(text)),
        )

    # ---- cli (subscriptions) --------------------------------------------
    def _cli(self, provider, spec, model, messages, tools, workdir, write, timeout, effort=None) -> LLMResult:
        # fixed instructions and tool schemas first, the changing conversation last: the provider's prompt
        # cache can reuse the stable prefix. Subscription caches are per account, never shared with others.
        static = [m for m in messages if m.get("role") == "system"]
        prompt = "\n\n".join(p for p in (_flatten(static), text_tool_protocol(tools) if tools else "",
                                         _flatten([m for m in messages if m.get("role") != "system"])) if p)
        workdir = workdir or tempfile.gettempdir()
        model = "" if model in {"", "default"} else model
        if provider == "codex":
            with tempfile.NamedTemporaryFile("r", suffix=".txt", delete=False) as out:
                out_path = out.name
            cmd = ["codex", "exec", "--skip-git-repo-check", "--ephemeral", "--color", "never",
                   "-s", "workspace-write" if write else "read-only", "-C", workdir, "-o", out_path]
            if model:
                cmd += ["-m", model]
            if effort:
                cmd += ["-c", f'model_reasoning_effort="{effort}"']
            cmd.append("-")
            proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
            text = open(out_path, encoding="utf-8").read().strip() if os.path.exists(out_path) else ""
            os.unlink(out_path)
            if proc.returncode != 0 and not text:
                raise RuntimeError(f"codex exit {proc.returncode}: {proc.stderr[-200:]}")
            used = re.search(r"tokens used\s*\n?\s*([\d,]+)", proc.stderr)
            if used:  # codex reports the real total; split it roughly 80/20 in/out
                total = int(used.group(1).replace(",", ""))
                calls = parse_text_tool_calls(text) if tools else []
                return LLMResult(text=text, model="", tool_calls=calls,
                                 tokens_in=int(total * 0.8), tokens_out=total - int(total * 0.8))
        elif provider == "antigravity":  # Google AI subscription (Gemini) through the Antigravity CLI
            # agy ignores stdin, and argv is visible to every local process: the prompt goes in a 0600 file
            # inside a 0700 folder, and argv only names that file
            box = tempfile.mkdtemp(prefix="agy-")
            task = os.path.join(box, "task.md")
            with open(os.open(task, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as fh:
                fh.write(prompt)
            ask = (f"Read the file {task if write else 'task.md'} and do exactly what it asks. "
                   "Reply with the answer only.")
            cmd = [_cli_path(spec), "-p", ask, "--output-format", "json"]
            cmd += ["--mode", "accept-edits"] if write else ["--sandbox"]
            if model and effort:  # agy model names carry the effort: gemini-4-carbon-low -> gemini-4-carbon-medium
                model = re.sub(r"-(none|low|medium|high|xhigh|max)$", f"-{effort}", model)
            if model:
                cmd += ["--model", model]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                                      cwd=workdir if write else box)
            finally:
                shutil.rmtree(box, ignore_errors=True)
            if proc.returncode != 0:
                raise RuntimeError(f"agy exit {proc.returncode}: {(proc.stderr or proc.stdout)[-200:]}")
            text = _json_field(proc.stdout, "response")
            try:
                usage = json.loads(proc.stdout).get("usage") or {}
                calls = parse_text_tool_calls(text) if tools else []
                return LLMResult(text=text, model="", tool_calls=calls, tokens_in=_estimate_tokens(prompt),
                                 tokens_out=int(usage.get("output_tokens") or _estimate_tokens(text)))
            except (json.JSONDecodeError, AttributeError):
                pass
        elif provider == "claude_cli":
            # the user's own Claude connectors (a real Gmail, say) must never stand in for the office's tools;
            # project-only settings keep the user's hooks and extra tools (e.g. an advisor) out of the agent
            cmd = ["claude", "-p", "--output-format", "json", "--strict-mcp-config", "--setting-sources", "project"]
            if write:  # edit files only inside the sandbox workdir
                cmd += ["--permission-mode", "acceptEdits"]
            else:  # the office's tools arrive in the prompt; the CLI's own tools stay off
                cmd += ["--tools", ""]
            if model:
                cmd += ["--model", model]
            if effort:
                cmd += ["--effort", effort]
            proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=workdir)
            if proc.returncode != 0:
                raise RuntimeError(f"claude exit {proc.returncode}: {(proc.stderr or proc.stdout)[-200:]}")
            text = _json_field(proc.stdout, "result")
            try:
                usage = json.loads(proc.stdout).get("usage") or {}
                tin = int(usage.get("input_tokens", 0)) + int(usage.get("cache_read_input_tokens", 0)) + \
                    int(usage.get("cache_creation_input_tokens", 0))
                tout = int(usage.get("output_tokens", 0))
                if tin or tout:
                    calls = parse_text_tool_calls(text) if tools else []
                    return LLMResult(text=text, model="", tool_calls=calls, tokens_in=tin, tokens_out=tout,
                                     cache_read=int(usage.get("cache_read_input_tokens", 0)))
            except (json.JSONDecodeError, AttributeError):
                pass
        else:
            raise RuntimeError(f"unsupported cli provider {provider}")
        calls = parse_text_tool_calls(text) if tools else []
        return LLMResult(text=text, model="", tool_calls=calls,
                         tokens_in=_estimate_tokens(prompt), tokens_out=_estimate_tokens(text))

    # ---- mock (tests / CI) ----------------------------------------------
    def _mock(self, chain, messages, tools, json_mode) -> LLMResult:
        text = ""
        if self.mock_responder:
            text = self.mock_responder(messages, json_mode) or ""
        if not text:
            last = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
            text = f"[mock] {last[:200]}"
        prompt = json.dumps(messages, ensure_ascii=False)
        ref = expand(chain[0]) if chain else "none"
        tin, tout = _estimate_tokens(prompt), _estimate_tokens(text)
        return LLMResult(text=text, model=f"mock/{ref}", tokens_in=tin, tokens_out=tout,
                         tool_calls=parse_text_tool_calls(text) if tools else [],
                         cost=self.cost(ref, tin, tout))


def _gemini_signatures(messages: list[dict]) -> list[dict]:
    """Gemini requires a thought signature on every earlier tool call. Calls made by another model
    (after a fallback) have none, so they get Google's documented placeholder value."""
    out = []
    for m in messages:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            calls = []
            for tc in m["tool_calls"]:
                if not (tc.get("extra_content") or {}).get("google", {}).get("thought_signature"):
                    tc = {**tc, "extra_content": {"google": {"thought_signature": "skip_thought_signature_validator"}}}
                calls.append(tc)
            m = {**m, "tool_calls": calls}
        out.append(m)
    return out


def _json_field(stdout: str, key: str) -> str:
    try:
        return str(json.loads(stdout).get(key, "")).strip()
    except json.JSONDecodeError:
        return stdout.strip()


_TOOL_BLOCK = re.compile(r"```tool\s*(\{.*?\})\s*```", re.S)
_INVOKE = re.compile(r'<invoke name="([\w.-]+)">(.*?)</invoke>', re.S)
_PARAM = re.compile(r'<parameter name="([\w.-]+)">(.*?)</parameter>', re.S)


def text_tool_protocol(tools: list[dict]) -> str:
    lines = ["You can call tools. To call one, reply ONLY with a block like:",
             '```tool\n{"name": "<tool_name>", "arguments": {...}}\n```',
             "After the result comes back, continue. When finished, answer normally without a tool block.",
             "Available tools:"]
    for t in tools:
        fn = t["function"]
        lines.append(f"- {fn['name']}: {fn['description']} | params: {json.dumps(fn['parameters'].get('properties', {}))}")
    return "\n".join(lines)


def parse_text_tool_calls(text: str) -> list[dict]:
    calls = []
    for i, block in enumerate(_TOOL_BLOCK.findall(text or "")):
        try:
            data = json.loads(block)
            calls.append({"id": f"t{i}", "name": data["name"], "arguments": data.get("arguments", {})})
        except (json.JSONDecodeError, KeyError):
            continue
    # Claude models sometimes answer in their native <invoke> form instead of the ```tool block asked for
    for i, (name, body) in enumerate(_INVOKE.findall(text or "") if not calls else []):
        args = {}
        for key, val in _PARAM.findall(body):
            val = val.strip()
            try:
                args[key] = json.loads(val) if val[:1] in "[{" or val in ("true", "false") or val.lstrip("-").isdigit() else val
            except json.JSONDecodeError:
                args[key] = val
        calls.append({"id": f"x{i}", "name": name, "arguments": args})
    # a bare call with a broken fence, e.g. '{"name": "mail_list", "arguments": {}}' then ``` or </invoke>
    head = re.sub(r"^\s*(```\s*)?(tool\s*)?", "", text or "")
    if not calls and head.startswith("{"):
        try:
            data, _ = json.JSONDecoder().raw_decode(head)
            if isinstance(data, dict) and isinstance(data.get("name"), str) and isinstance(data.get("arguments", {}), dict):
                calls.append({"id": "b0", "name": data["name"], "arguments": data.get("arguments", {})})
        except json.JSONDecodeError:
            pass
    return calls
