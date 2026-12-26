"""Per-request routing for Ollama and Adaption. No automatic provider fallback."""
import asyncio
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import os
from pathlib import Path
from threading import Lock
from time import monotonic, perf_counter
from urllib.parse import urlsplit

import httpx

ADAPTION_API = "https://api.prod.adaptionlabs.ai/api/v1"
ADAPTION_URL = ADAPTION_API + "/responses"
ADAPTION_CHAT_URL = ADAPTION_API + "/chat/completions"
DEFAULT_HOSTED_MODEL = "gemma-4-31b-it"
OLLAMA_MODEL = "qwen3:8b"
LOCAL_TEXT_LIMIT = 2000
_ollama_url: ContextVar[str | None] = ContextVar("ollama_url", default=None)
_local_slot = asyncio.Lock()
MAX_OUTPUT = 1200
_lock = Lock()
_requests: deque[float] = deque()
_calls = 0
_adaption_hooks = {}


def enable_google_dns() -> None:
    """Opt in at launch only, never for a browser request or a custom endpoint."""
    from .hosted_dns import HostedDNS
    _adaption_hooks["request"] = [HostedDNS()]


class ProviderError(ValueError):
    """Safe for logs. Never include provider messages, user data or credentials."""


class LimitError(ProviderError):
    pass


@dataclass
class _Reservation:
    remaining: int


_web: ContextVar[_Reservation | None] = ContextVar("web", default=None)
_pilot: ContextVar[list[dict] | None] = ContextVar("pilot", default=None)


@contextmanager
def pilot_calls():
    """Only the synthetic pilot collects per-attempt metrics. Never collect model text."""
    metrics = []
    token = _pilot.set(metrics)
    try:
        yield metrics
    finally:
        _pilot.reset(token)


@dataclass(frozen=True)
class _Endpoint:
    model: str
    key: str = field(repr=False)
    url: str = field(repr=False)
    chat: bool = False


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def load_hosted_credentials(path: Path) -> None:
    """Only for explicit local launches. Ignore all other settings in the file."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    except (OSError, UnicodeError):
        raise ProviderError("Cannot read the local UTF-8 .env file.") from None
    for line in lines:
        name, separator, value = line.partition("=")
        name, value = name.strip(), value.strip()
        if separator and name in {"ADAPTION_API_KEY", "ADAPTION_BASE_MODEL"}:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1].strip()
            if value:
                os.environ.setdefault(name, value)
    os.environ.setdefault("ADAPTION_BASE_MODEL", DEFAULT_HOSTED_MODEL)


_usage: ContextVar[dict | None] = ContextVar("usage", default=None)


@contextmanager
def capture_usage():
    """Allowlisted counters for one direct benchmark response. Absent cost stays unknown."""
    record = {}
    token = _usage.set(record)
    try:
        yield record
    finally:
        _usage.reset(token)


def _flag(name: str, default: bool) -> bool:
    if name not in os.environ:
        return default
    value = _env(name).lower()
    if value not in {"0", "1", "true", "false", "yes", "no"}:
        raise ProviderError(f"Invalid {name}.")
    return value in {"1", "true", "yes"}


def _positive(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
        if value > 0:
            return value
    except ValueError:
        pass
    raise ProviderError(f"{name} must be a positive integer.")


def _endpoint(target: str) -> _Endpoint:
    if target == "student":
        target = "tuned" if _env("ADAPTION_FINETUNED_MODEL_ID") else "base"
    if target not in ("base", "tuned"):
        raise ProviderError("Unknown model target.")
    prefix = target.upper()
    model = _env("ADAPTION_BASE_MODEL" if target == "base" else "ADAPTION_FINETUNED_MODEL_ID")
    if not model or model.lower().startswith(("stack/", "stack:")):
        raise ProviderError("Configure a direct model ID for " + target + ".")
    url = _env(prefix + "_CHAT_URL")
    if url:
        try:
            parts = urlsplit(url)
            local = parts.hostname in {"127.0.0.1", "localhost", "::1"}
            valid = (parts.hostname and parts.port != 0
                     and (parts.scheme == "https" or (local and parts.scheme == "http"))
                     and not (parts.query or parts.fragment or parts.username or parts.password)
                     and parts.path.endswith("/chat/completions"))
        except ValueError:
            valid = False
        if not valid:
            raise ProviderError("Use a full HTTPS chat completions URL or a loopback server.")
        key = _env(prefix + "_CHAT_API_KEY")
        if not local and not key:
            raise ProviderError(f"Missing {prefix}_CHAT_API_KEY.")
        return _Endpoint(model, key, url, True)
    key = _env("ADAPTION_API_KEY")
    if not key:
        raise ProviderError("Missing ADAPTION_API_KEY.")
    if not key.isascii() or not key.isprintable() or " " in key:
        raise ProviderError("Invalid ADAPTION_API_KEY format.")
    return _Endpoint(model, key, ADAPTION_URL)


def preflight(target: str) -> str:
    """Check configuration locally. A valid config does not establish model access."""
    return _endpoint(target).model


async def check_hosted_access(*, base_only: bool = False) -> None:
    """Verify the key's direct model grants without submitting an inference request."""
    base = _endpoint("base")
    student = base if base_only else _endpoint("student")
    if base.chat:
        raise ProviderError("Adaption access check requires a direct base model.")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12, connect=6), trust_env=False,
                                     follow_redirects=False, event_hooks=_adaption_hooks) as client:
            response = await client.get(ADAPTION_API + "/models", params={"type": "hosted"},
                                        headers={"Authorization": "Bearer " + base.key})
        if response.status_code != 200:
            raise ProviderError(f"Adaption model access HTTP {response.status_code}.")
        data = response.json()
        if data["object"] != "list" or not isinstance(data["data"], list):
            raise ValueError
        available = {item["id"] for item in data["data"] if item["object"] == "model"}
    except ProviderError:
        raise
    except httpx.HTTPError:
        raise ProviderError("Cannot reach Adaption model catalogue.") from None
    except (KeyError, ValueError, TypeError, RecursionError):
        raise ProviderError("Invalid Adaption model catalogue.") from None
    if base.model not in available:
        raise ProviderError("ADAPTION_BASE_MODEL is unavailable for this key.")
    if not student.chat and student.model not in available:
        raise ProviderError("ADAPTION_FINETUNED_MODEL_ID is unavailable for this key.")


def web_mode() -> str:
    live = _flag("LIVE_ADAPTION_MODE", False)
    local = _flag("LOCAL_OLLAMA_MODE", False)
    mock = _flag("MOCK_MODE", not (live or local))
    if sum((live, local, mock)) != 1:
        raise ProviderError("Select one of MOCK_MODE, LOCAL_OLLAMA_MODE and LIVE_ADAPTION_MODE.")
    if local:
        if os.getenv("HOST", "127.0.0.1") not in ("127.0.0.1", "localhost", "::1"):
            raise ProviderError("Use a loopback HOST for local Qwen.")
        ollama_origin()
        return "local_ollama"
    if not live:
        return "mock"
    if _env("BASE_CHAT_URL"):
        raise ProviderError("BASE_CHAT_URL is for offline evaluation only. Use Adaption for the web base.")
    if _env("TUNED_CHAT_URL") and not _env("ADAPTION_FINETUNED_MODEL_ID"):
        raise ProviderError("Set ADAPTION_FINETUNED_MODEL_ID for the tuned endpoint.")
    preflight("base")
    preflight("student")
    _positive("LIVE_MAX_CALLS", 60)
    _positive("LIVE_REQUESTS_PER_MINUTE", 8)
    return "live_adaption"


def ollama_origin() -> str:
    port = _positive("LOCAL_OLLAMA_PORT", 11434)
    if port > 65535:
        raise ProviderError("Invalid LOCAL_OLLAMA_PORT.")
    return f"http://127.0.0.1:{port}"


def using_ollama() -> bool:
    return _ollama_url.get() is not None


@contextmanager
def local_request():
    """Scope local routing to this web request and its child tasks, never the CLI benchmark."""
    token = _ollama_url.set(ollama_origin() + "/api/chat")
    try:
        yield
    finally:
        _ollama_url.reset(token)


async def _local_complete(url: str, prompt: str, schema: dict | None) -> str:
    # Keep each generation stateless. The GPU on the demo laptop runs one at a time.
    size = len(prompt.encode("utf-8"))
    context = 4096 if size <= 3400 else 8192 if size <= 7500 else 16384
    payload = {
        "model": OLLAMA_MODEL, "think": False, "stream": False, "keep_alive": "10m",
        "messages": [{"role": "user", "content": prompt}],
        "options": {"temperature": 0, "num_predict": 512, "num_ctx": context},
    }
    if schema:
        payload["format"] = schema
    try:
        async with _local_slot, httpx.AsyncClient(
            timeout=httpx.Timeout(390, connect=4), trust_env=False, follow_redirects=False,
        ) as client:
            response = await client.post(url, json=payload)
        if response.status_code != 200:
            raise ProviderError(f"Local inference HTTP {response.status_code}.")
        data = response.json()
        message = data["message"]
        content = message["content"]
        if (data["model"] == OLLAMA_MODEL and data["done"] is True
                and data["done_reason"] == "stop" and not data.get("error")
                and message["role"] == "assistant" and not message.get("tool_calls")
                and not message.get("refusal") and isinstance(content, str) and content.strip()):
            return content
    except httpx.HTTPError:
        raise ProviderError("Ollama is unavailable on this device.") from None
    except ProviderError:
        raise
    except (ValueError, RecursionError, TypeError, KeyError, AttributeError):
        pass
    raise ProviderError("Invalid or incomplete Ollama response.")


@contextmanager
def reserved_calls(calls: int):
    """Bind the exact call ceiling to one route, including concurrent Student tasks."""
    reservation = _Reservation(calls)
    token = _web.set(reservation)
    try:
        yield reservation
    finally:
        _web.reset(token)


@contextmanager
def web_request(calls: int = 1):
    """Reserve an entire route before starting. The CLI has an independent cap."""
    global _calls
    now = monotonic()
    with _lock:
        while _requests and _requests[0] <= now - 60:
            _requests.popleft()
        if len(_requests) >= _positive("LIVE_REQUESTS_PER_MINUTE", 8):
            raise LimitError("Too many live requests.")
        if _calls + calls > _positive("LIVE_MAX_CALLS", 60):
            raise LimitError("Insufficient budget for this request.")
        _calls += calls
        _requests.append(now)
    with reserved_calls(calls) as reservation:
        try:
            yield
        finally:
            with _lock:
                _calls -= reservation.remaining
                reservation.remaining = 0


def _consume_call(reservation: _Reservation) -> None:
    with _lock:
        if not reservation.remaining:
            raise LimitError("Live request allowance exhausted.")
        reservation.remaining -= 1


def _reply(data: dict, chat: bool) -> str:
    try:
        if chat:
            if data.get("error"):
                raise ValueError
            choice, = data["choices"]
            message = choice["message"]
            if (choice["finish_reason"] != "stop" or message["role"] != "assistant"
                    or message.get("tool_calls") or message.get("refusal")):
                raise ValueError
            text = message["content"]
        else:
            if data["status"] != "completed" or data.get("error"):
                raise ValueError
            chunks = []
            for item in data.get("output", []):
                if item["type"] == "reasoning":
                    continue
                if (item["type"] != "message" or item["role"] != "assistant"
                        or item.get("status", "completed") != "completed"):
                    raise ValueError
                for part in item["content"]:
                    if part["type"] != "output_text":
                        raise ValueError
                    chunks.append(part["text"])
            text = "".join(chunks) if chunks else data.get("output_text")
        if isinstance(text, str) and text.strip():
            return text
    except (AttributeError, TypeError, KeyError, ValueError):
        pass
    raise ProviderError("Incomplete or unsupported provider response.")


def _chat_schema(schema: dict) -> dict:
    """Inline the finite Pydantic models. Keep length, regex and cross-field checks in Python."""
    def project(node: dict) -> dict:
        if "$ref" in node:
            return project(schema["$defs"][node["$ref"].rsplit("/", 1)[-1]])
        result = {key: node[key] for key in ("type", "enum", "required", "additionalProperties") if key in node}
        if "properties" in node:
            result["properties"] = {key: project(value) for key, value in node["properties"].items()}
        if "items" in node:
            result["items"] = project(node["items"])
        if "anyOf" in node:
            result["anyOf"] = [project(option) for option in node["anyOf"]]
        return result
    return project(schema)


async def complete(prompt: str, *, target: str = "base", schema: dict | None = None) -> str:
    if url := _ollama_url.get():
        if target not in ("base", "student"):
            raise ProviderError("Local inference cannot serve the tuned target.")
        return await _local_complete(url, prompt, schema)
    endpoint = _endpoint(target)
    headers = {"Authorization": "Bearer " + endpoint.key} if endpoint.key else {}
    payload = {"model": endpoint.model, "temperature": 0}
    url = endpoint.url
    if endpoint.chat:
        payload.update(messages=[{"role": "user", "content": prompt}], max_tokens=MAX_OUTPUT)
    elif schema is not None:
        url = ADAPTION_CHAT_URL
        # The hosted API rejects even tool_choice="none" unless tools is present.
        # These stateless lessons never register tools, so omit both fields.
        payload.update(
            messages=[{"role": "user", "content": prompt}],
            store=False, max_completion_tokens=MAX_OUTPUT,
            response_format={"type": "json_schema", "json_schema": {
                "name": schema.get("title", "LessonReply"), "strict": True, "schema": _chat_schema(schema),
            }},
        )
    else:
        payload.update(input=prompt, agentic_memory=False, self_improvement=False,
                       store=False, max_output_tokens=MAX_OUTPUT)
    metrics = _pilot.get()
    if metrics is not None and (len(metrics) >= 5 or url != ADAPTION_CHAT_URL or endpoint.chat):
        raise LimitError("Pilot only permits five direct Adaption chat calls.")
    if reservation := _web.get():
        _consume_call(reservation)
    if metrics is not None:
        start = perf_counter()
        record = {"target": target, "http": None, "valid_envelope": False}
        metrics.append(record)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(24, connect=6), trust_env=False,
                                     follow_redirects=False,
                                     event_hooks={} if endpoint.chat else _adaption_hooks) as client:
            response = await client.post(url, headers=headers, json=payload)
        if metrics is not None:
            record["http"] = response.status_code
        if response.status_code != 200:
            raise ProviderError(f"Inference HTTP {response.status_code}.")
        data = response.json()
        text = _reply(data, endpoint.chat or schema is not None)
        counters = _usage.get()
        if counters is not None and not endpoint.chat and isinstance(data.get("usage"), dict):
            usage = data["usage"]
            fields = {"input_tokens": "input_tokens", "output_tokens": "output_tokens", "total_tokens": "total_tokens"}
            if schema is not None:
                fields.update(input_tokens="prompt_tokens", output_tokens="completion_tokens")
            for name, source in fields.items():
                if type(usage.get(source)) is int and usage[source] >= 0:
                    counters[name] = usage[source]
            if (url == ADAPTION_URL and type(usage.get("cost")) in (int, float)
                    and 0 <= usage["cost"] < float("inf")):
                counters["cost_usd"] = usage["cost"]
        if metrics is not None:
            record["valid_envelope"] = True
            usage = data.get("usage")
            if isinstance(usage, dict):
                for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
                    if type(usage.get(field)) is int and usage[field] >= 0:
                        record[field] = usage[field]
        return text
    except httpx.TimeoutException:
        raise ProviderError("Inference timed out.") from None
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError):
        raise ProviderError("Inference connection failed.") from None
    except ProviderError:
        raise
    except (ValueError, RecursionError):
        raise ProviderError("Invalid inference response.") from None
    finally:
        if metrics is not None:
            record["elapsed_ms"] = round((perf_counter() - start) * 1000)
