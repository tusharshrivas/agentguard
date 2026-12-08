"""The ONLY file that talks to an LLM provider. To swap providers, implement LLMClient and edit get_llm()."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import lru_cache

from .config import get_settings


class LLMError(Exception):
    status_code = 502


class LLMRateLimited(LLMError):
    status_code = 429


@dataclass
class ToolSpec:
    name: str
    description: str
    schema: dict  # JSON Schema of the tool's arguments


@dataclass
class ToolCall:
    name: str
    args: dict


@dataclass
class LLMTurn:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMSession(ABC):
    @abstractmethod
    def send(self, text: str) -> LLMTurn: ...

    @abstractmethod
    def send_tool_results(self, results: list[tuple[ToolCall, dict]]) -> LLMTurn: ...


class LLMClient(ABC):
    @abstractmethod
    def start(self, system: str, history: list[dict], tools: list[ToolSpec]) -> LLMSession:
        """history: [{'role': 'user'|'assistant', 'content': str}] in order."""


# ---------------- Gemini (free tier, native function calling) ----------------
_DROP = {"title", "default", "$defs", "additionalProperties"}


def _clean(node):
    if isinstance(node, list):
        return [_clean(v) for v in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for k, v in node.items():
        if k in _DROP:
            continue
        out[k] = {n: _clean(sub) for n, sub in v.items()} if k == "properties" and isinstance(v, dict) else _clean(v)
    return out


class _GeminiSession(LLMSession):
    def __init__(self, client, model: str, system: str, history: list[dict], tools: list[ToolSpec]) -> None:
        from google.genai import types

        self._types, self._client, self._model = types, client, model
        self._contents = self._build(history)
        decls = [types.FunctionDeclaration(name=t.name, description=t.description,
                                           parameters_json_schema=_clean(t.schema)) for t in tools]
        self._config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[types.Tool(function_declarations=decls)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    def _build(self, history: list[dict]) -> list:
        t, out = self._types, []
        for m in history:
            role = "user" if m["role"] == "user" else "model"
            if out and out[-1].role == role:  # Gemini wants alternating roles
                out[-1].parts[0].text += "\n\n" + m["content"]
            else:
                out.append(t.Content(role=role, parts=[t.Part(text=m["content"])]))
        while out and out[0].role == "model":
            out.pop(0)
        return out

    def send(self, text: str) -> LLMTurn:
        t = self._types
        self._contents.append(t.Content(role="user", parts=[t.Part(text=text)]))
        return self._generate()

    def send_tool_results(self, results: list[tuple[ToolCall, dict]]) -> LLMTurn:
        t = self._types
        parts = [t.Part.from_function_response(name=c.name, response=r) for c, r in results]
        self._contents.append(t.Content(role="user", parts=parts))
        return self._generate()

    def _generate(self) -> LLMTurn:
        from google.genai import errors

        try:
            resp = self._client.models.generate_content(model=self._model, contents=self._contents,
                                                        config=self._config)
        except errors.APIError as e:
            if getattr(e, "code", None) == 429:
                raise LLMRateLimited("The free Gemini quota is used up for now. Wait a bit and retry, "
                                     "or set GEMINI_MODEL to another free Flash model.") from e
            raise LLMError(f"Gemini error {getattr(e, 'code', '?')}: {getattr(e, 'message', e)}") from e
        cands = resp.candidates or []
        content = cands[0].content if cands else None
        if content is None or not content.parts:
            return LLMTurn()
        self._contents.append(content)  # keep the raw content (thought signatures) for the next round
        text = "".join(p.text for p in content.parts if p.text and not p.thought)
        calls = [ToolCall(p.function_call.name, dict(p.function_call.args or {}))
                 for p in content.parts if p.function_call]
        return LLMTurn(text, calls)


class GeminiClient(LLMClient):
    def __init__(self, api_key: str, model: str) -> None:
        if not api_key:
            raise LLMError("GEMINI_API_KEY is not set.")
        from google import genai

        self._client, self._model = genai.Client(api_key=api_key), model

    def start(self, system: str, history: list[dict], tools: list[ToolSpec]) -> LLMSession:
        return _GeminiSession(self._client, self._model, system, history, tools)


@lru_cache
def get_llm() -> LLMClient:
    cfg = get_settings()
    if cfg.llm_provider == "gemini":
        return GeminiClient(cfg.gemini_api_key, cfg.gemini_model)
    raise LLMError(f"Unknown LLM_PROVIDER '{cfg.llm_provider}'. Implement LLMClient and add it here.")
