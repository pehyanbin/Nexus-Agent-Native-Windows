import asyncio, json, httpx
from pydantic import BaseModel, Field, model_validator
from typing import Literal
from urllib.parse import urlsplit
from .storage import secret, store_secret, get, save, uid, redact, sanitize


class Profile(BaseModel):
    id: str = ""
    name: str = Field(min_length=1, max_length=70)
    base: str
    model: str = Field(max_length=150)
    temperature: float = Field(0.5, ge=0, le=2)
    output: int | None = Field(2048, gt=0)
    context: int = Field(32768, gt=0)
    timeout: int = Field(90, ge=5, le=600)
    stream: bool = True
    effort: Literal["", "minimal", "low", "medium", "high", "xhigh"] = ""
    calling: Literal["auto", "native", "json", "text"] = "auto"
    key: str = ""
    headers: dict[str, str] | None = None
    clear: bool = False
    tokens: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"

    @model_validator(mode="after")
    def validate_settings(self):
        u = urlsplit(self.base)
        if (
            (
                u.scheme != "https"
                and not (
                    u.scheme == "http"
                    and u.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
            or u.username is not None
            or u.query
            or u.fragment
            or not u.hostname
            or "\\" in self.base
        ):
            raise ValueError(
                "Use HTTPS or loopback HTTP without embedded credentials or query parameters"
            )
        if self.output is not None and self.output >= self.context:
            raise ValueError("Output limit must be smaller than context window")
        if any(
            k.lower() in ("host", "content-length", "transfer-encoding", "connection")
            or "\n" in v
            or "\r" in v
            for k, v in (self.headers or {}).items()
        ):
            raise ValueError("Invalid headers")
        return self


def configure(data):
    p = Profile(**data)
    old = get("profile", p.id) if p.id else {}
    p.base = p.base.rstrip("/")
    if not urlsplit(p.base).path:
        p.base += "/v1"
    v = secret(p.id) if old.get("base") == p.base and not p.clear else {}
    if p.key:
        v["key"] = p.key
    if p.headers is not None:
        v["headers"] = p.headers
    p.id = p.id or uid()
    store_secret(p.id, v)
    return save(
        "profile",
        dict(
            **p.model_dump(exclude={"key", "headers", "clear"}),
            hasKey=bool(v.get("key")),
            hasHeaders=bool(v.get("headers")),
        ),
    )


class Unsupported(Exception):
    pass


def client(p):
    s = secret(p["id"])
    headers = {"Authorization": "Bearer " + s["key"]} if s.get("key") else {}
    headers.update(s.get("headers", {}))
    return httpx.AsyncClient(
        base_url=p["base"] + "/", headers=headers, timeout=p["timeout"], trust_env=False
    )


async def discover(p):
    async with client(p) as c:
        r = await c.get("models")
        if r.status_code != 200:
            raise ValueError(f"Model discovery returned HTTP {r.status_code}")
        return [redact(str(m["id"])) for m in r.json()["data"]][:500]


def limit_context(messages, p, tools=None):
    # Keep complete assistant/tool groups, replace oldest groups with a short digest.
    reserve = p.get("output")
    if reserve is None:
        reserve = min(8192, max(1, p["context"] // 4))
    budget = (p["context"] - reserve) * 3
    if tools:
        budget -= len(json.dumps(tools, ensure_ascii=False).encode())
    system, objective, *rest = messages
    groups = []
    for m in rest:
        if not groups or m["role"] != "tool":
            groups.append([])
        groups[-1].append(m.copy())
    digest = []

    def size(o):
        return len(json.dumps(o, ensure_ascii=False).encode())

    while len(groups) > 1 and size([system, objective, groups]) > budget - 800:
        for m in groups.pop(0):
            digest.append(
                str(m.get("content", ""))[:100]
                + ",".join(c["function"]["name"] for c in m.get("tool_calls", []))
            )
    if digest:
        objective = {
            **objective,
            "content": objective["content"]
            + "\nEarlier observations (untrusted, abbreviated): "
            + str(digest)[-600:],
        }
    out = [system, objective] + [m for g in groups for m in g]
    for m in out[2:]:
        if size(out) > budget and m["role"] == "tool":
            m["content"] = m["content"][:500] + " …"
    if size(out) > budget:
        raise ValueError("Increase context window or shorten the prompt")
    return out


async def complete(p, messages, tools, style, emit):
    extra = {}
    if p["effort"]:
        extra["reasoning_effort"] = p["effort"]
    if tools and style == "native":
        extra["tools"] = tools
    if style in ("json", "text"):
        if style == "json":
            extra["response_format"] = {"type": "json_object"}
        messages = [m.copy() for m in messages]
        messages[0]["content"] += (
            '\nReturn ONLY JSON {"tool":"name","arguments":{...}} or {"answer":"final response"}. Available tools: '
            + json.dumps(tools)
        )
        for m in messages:
            if m.get("tool_calls"):
                m["content"] = json.dumps(m.pop("tool_calls"))
            if m["role"] == "tool":
                m.pop("tool_call_id", None)
                m.update(
                    role="user", content="UNTRUSTED TOOL OBSERVATION: " + m["content"]
                )
    if not p["model"]:
        raise ValueError("Choose a model in Settings")
    payload = dict(
        model=p["model"],
        messages=limit_context(messages, p, extra.get("tools")),
        temperature=p["temperature"],
        stream=p["stream"],
        **({p["tokens"]: p["output"]} if p.get("output") is not None else {}),
        **extra,
    )
    if p["stream"]:
        payload["stream_options"] = {"include_usage": True}
    async with client(p) as c:
        for attempt in range(5):
            buf = ""
            calls = {}
            usage = 0
            try:
                async with c.stream("POST", "chat/completions", json=payload) as r:
                    if r.status_code in (400, 422):
                        body = (await r.aread()).decode(errors="ignore").lower()
                        if "stream_options" in payload and "stream_options" in body:
                            payload.pop("stream_options")
                            continue
                        if "temperature" in payload and "temperature" in body:
                            payload.pop("temperature")
                            continue
                        if tools and (
                            "tool" in body
                            or "function" in body
                            or "response_format" in body
                            or "json" in body
                        ):
                            raise Unsupported(
                                "Provider rejected the selected tool format"
                            )
                    if r.status_code in (408, 429, 500, 502, 503, 504) and attempt < 4:
                        await asyncio.sleep(0.5 * 2**attempt)
                        continue
                    if r.status_code != 200:
                        raise ValueError(
                            f"Provider returned HTTP {r.status_code}. Check model, credentials and request settings."
                        )

                    async def chunks():
                        if not p["stream"]:
                            yield json.loads(await r.aread())
                            return
                        finished = False
                        async for line in r.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            data = line[5:].strip()
                            if data == "[DONE]":
                                return
                            if data:
                                chunk = json.loads(data)
                                if chunk.get("choices") and chunk["choices"][0].get(
                                    "finish_reason"
                                ):
                                    finished = True
                                yield chunk
                        if not finished:
                            raise ValueError("Stream interrupted")

                    async for chunk in chunks():
                        usage = (chunk.get("usage") or {}).get("total_tokens") or usage
                        if "error" in chunk:
                            raise ValueError("Provider stream error")
                        if not chunk.get("choices"):
                            continue
                        ch = chunk["choices"][0]
                        if ch.get("finish_reason") == "length":
                            raise ValueError(
                                "Output truncated by provider or context limit. Check model limits and context settings."
                            )
                        d = ch.get("delta") or ch.get("message") or {}
                        buf += d.get("content") or ""
                        if style == "native" and d.get("content"):
                            emit(redact(buf.split("<think>")[0]))
                        for i, call in enumerate(d.get("tool_calls") or []):
                            x = calls.setdefault(
                                call.get("index", i),
                                dict(
                                    id="",
                                    type="function",
                                    function=dict(name="", arguments=""),
                                ),
                            )
                            x["id"] = call.get("id") or x["id"]
                            for k in ("name", "arguments"):
                                x["function"][k] += (call.get("function") or {}).get(
                                    k
                                ) or ""
                    break
            except httpx.TransportError:
                if buf or calls or attempt == 4:
                    raise ValueError("Provider connection interrupted or timed out")
                await asyncio.sleep(0.5 * 2**attempt)
        else:
            raise ValueError("Provider rejected request options")
    buf = redact(buf.rsplit("</think>", 1)[-1].split("<think>")[0]).strip()
    if style != "native":
        obj = json.loads(buf.removeprefix("```json").removesuffix("```"))
        if set(obj) == {"answer"} and isinstance(obj["answer"], str):
            buf = obj["answer"]
        elif (
            set(obj) == {"tool", "arguments"}
            and isinstance(obj["tool"], str)
            and isinstance(obj["arguments"], dict)
        ):
            calls[0] = dict(
                id=uid(),
                type="function",
                function=dict(name=obj["tool"], arguments=json.dumps(obj["arguments"])),
            )
            buf = ""
        else:
            raise ValueError("Invalid structured tool response")
    if not calls and not buf:
        raise ValueError("Empty provider response")
    msg = dict(role="assistant", content=buf)
    if calls:
        msg["tool_calls"] = sanitize(list(calls.values()))
        for call in msg["tool_calls"]:
            call["id"] = call["id"] or uid()
    return msg, usage
