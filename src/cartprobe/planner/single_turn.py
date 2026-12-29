"""Single-turn tool-call exchange with provider-agnostic interfaces."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol

from pydantic import ValidationError

from cartprobe.planner.tools import TOOL_HANDLERS, TOOL_SPECS, ToolSpec


@dataclass(frozen=True)
class ToolCall:
    """A structured request from the LLM asking our code to invoke one tool."""

    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class ModelResponse:
    """Minimal provider-agnostic response from one LLM HTTP call."""

    content: str | None = None
    tool_call: ToolCall | None = None


@dataclass(frozen=True)
class SingleTurnResult:
    """Traceable outcome of a single-turn exchange (used directly by evals!)."""

    final_answer: str
    called_tool: str | None
    tool_args: dict[str, Any] | None
    tool_result: dict[str, Any] | None
    messages: list[dict[str, Any]]


class ModelClient(Protocol):
    """Any LLM backend (Replay, Ollama, Gemini, Groq, OpenRouter) implements this."""

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelResponse: ...


def execute_tool_call(
    tool_call: ToolCall,
    specs: list[ToolSpec] = TOOL_SPECS,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Validate tool name and JSON arguments with Pydantic, returning errors as data.

    Requirements:
      1. Find the matching ToolSpec by `tool_call.name` and handler in TOOL_HANDLERS.
         If unknown tool: return (None, {"error": "unknown_tool", "tool_name": tool_call.name}).
      2. Parse `tool_call.arguments_json` with `json.loads`.
         If invalid JSON: return (None, {"error": "invalid_json", "raw": tool_call.arguments_json}).
      3. Validate parsed dict with `spec.args_model.model_validate(raw_args)`.
         If ValidationError: return (None, {"error": "invalid_args", "details": exc.errors()}).
      4. Call `handler(**validated.model_dump())` and return `(validated.model_dump(), result)`.
    """
    spec_by_name = {spec.name: spec for spec in specs}
    spec = spec_by_name.get(tool_call.name)
    handler = TOOL_HANDLERS.get(tool_call.name)
    if spec is None or handler is None:
        return None, {"error": "unknown_tool", "tool_name": tool_call.name}

    try:
        raw_args = json.loads(tool_call.arguments_json)
    except json.JSONDecodeError:
        return None, {"error": "invalid_json", "raw": tool_call.arguments_json}

    if not isinstance(raw_args, dict):
        return None, {"error": "invalid_args", "details": "Tool arguments must be a JSON object."}

    try:
        validated = spec.args_model.model_validate(raw_args)
    except ValidationError as exc:
        return None, {
            "error": "invalid_args",
            "details": json.loads(exc.json(include_url=False)),
        }

    args_dict = validated.model_dump()
    result = handler(**args_dict)
    return args_dict, result


def run_single_turn(
    user_prompt: str,
    client: ModelClient,
    specs: list[ToolSpec] = TOOL_SPECS,
) -> SingleTurnResult:
    """Execute one user turn with at most ONE tool call (no loop yet!)."""
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]
    tools_schema = [spec.to_openai_schema() for spec in specs]

    first = client.complete(messages, tools_schema)

    # Case 2b: Model answered directly without calling any tool.
    if first.tool_call is None:
        answer = first.content or ""
        messages.append({"role": "assistant", "content": answer})
        return SingleTurnResult(
            final_answer=answer,
            called_tool=None,
            tool_args=None,
            tool_result=None,
            messages=messages,
        )

    # Case 2a: Model requested a tool call — OUR code runs it safely!
    call = first.tool_call
    messages.append(
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments_json},
                }
            ],
        }
    )

    validated_args, tool_result = execute_tool_call(call, specs=specs)
    messages.append(
        {
            "role": "tool",
            "tool_call_id": call.id,
            "name": call.name,
            "content": json.dumps(tool_result),
        }
    )

    second = client.complete(messages, tools_schema)
    final_answer = second.content or ""
    messages.append({"role": "assistant", "content": final_answer})

    return SingleTurnResult(
        final_answer=final_answer,
        called_tool=call.name,
        tool_args=validated_args,
        tool_result=tool_result,
        messages=messages,
    )


class ScriptedReplayClient:
    """Deterministic zero-API-key client for offline tests and replay mode."""

    def __init__(self, responses: list[ModelResponse]) -> None:
        self._responses = list(responses)
        self._idx = 0

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> ModelResponse:
        if self._idx >= len(self._responses):
            raise RuntimeError(f"ScriptedReplayClient ran out of responses at call {self._idx}")
        resp = self._responses[self._idx]
        self._idx += 1
        return resp


__all__ = [
    "ModelClient",
    "ModelResponse",
    "ScriptedReplayClient",
    "SingleTurnResult",
    "ToolCall",
    "ValidationError",
    "execute_tool_call",
    "run_single_turn",
]
