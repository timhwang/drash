"""Calling Claude.

Every stage of the pipeline talks to the model through :class:`LLM`.  It has
two methods: ``ask``, where a system prompt, a user message and a JSON schema
go in and a dict comes back; and ``explore``, a conversation in which the model
may call tools before it answers.  :class:`Claude` is the real implementation.
Tests use a scripted stand-in, so the pipeline can be exercised without the API.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

import anthropic

DEFAULT_MODEL = "claude-opus-5-5"

#: Lets the API re-run a request on another model if a safety classifier declines it.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ModelRefused(RuntimeError):
    """The model declined the request, and so did its fallback."""


class ModelCutOff(RuntimeError):
    """The answer ran past the output limit and is incomplete."""


@dataclass
class Usage:
    """Tokens spent, by stage."""

    stages: dict = field(default_factory=dict)

    def add(self, stage: str, model: str, usage: Any) -> None:
        entry = self.stages.setdefault(stage, {"calls": 0, "model": model, "input": 0, "output": 0,
                                               "cache_read": 0, "cache_write": 0})
        entry["calls"] += 1
        entry["input"] += usage.input_tokens or 0
        entry["output"] += usage.output_tokens or 0
        entry["cache_read"] += getattr(usage, "cache_read_input_tokens", 0) or 0
        entry["cache_write"] += getattr(usage, "cache_creation_input_tokens", 0) or 0

    def totals(self) -> dict:
        keys = ("calls", "input", "output", "cache_read", "cache_write")
        return {key: sum(stage[key] for stage in self.stages.values()) for key in keys}


class LLM(Protocol):
    usage: Usage

    def ask(self, stage: str, system: str, user: str, schema: dict, *, model: str, effort: str) -> dict:
        """One request.  The reply is JSON that fits ``schema``."""

    def explore(self, stage: str, system: str, user: str, tools: list, run_tool: Callable[[str, dict], dict], *,
                model: str, effort: str, limit: int) -> dict:
        """A conversation in which the model may call ``tools``, at most ``limit`` times, before it answers.

        Returns ``{"notes": the model's closing text, "calls": [{"tool", "input", "result"}, ...]}``.
        """


class Claude:
    """The Claude API, through the official SDK.

    Credentials come from the environment (``ANTHROPIC_API_KEY``, or a profile
    from ``ant auth login``).  Requests stream, so a long answer cannot time
    out, and they opt in to server-side fallbacks, so a request a safety
    classifier declines is re-run on another model instead of failing.
    """

    def __init__(self, client: anthropic.Anthropic | None = None, max_tokens: int = 64000) -> None:
        self.client = client or anthropic.Anthropic()
        self.max_tokens = max_tokens
        self.usage = Usage()

    def ask(self, stage: str, system: str, user: str, schema: dict, *, model: str = DEFAULT_MODEL,
            effort: str = "high") -> dict:
        with self.client.beta.messages.stream(
            model=model,
            max_tokens=self.max_tokens,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            thinking={"type": "adaptive"},
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            # The system prompt is the stable part of every request, so it is cached.
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
        ) as stream:
            message = stream.get_final_message()
        self.usage.add(stage, message.model, message.usage)
        if message.stop_reason == "refusal":
            category = getattr(message.stop_details, "category", None) if message.stop_details else None
            raise ModelRefused(f"the model declined the {stage} request" + (f" ({category})" if category else ""))
        if message.stop_reason == "max_tokens":
            raise ModelCutOff(f"the {stage} answer was cut off at {self.max_tokens:,} tokens")
        text = next(block.text for block in message.content if block.type == "text")
        return json.loads(text)

    def explore(self, stage: str, system: str, user: str, tools: list, run_tool: Callable[[str, dict], dict], *,
                model: str = DEFAULT_MODEL, effort: str = "high", limit: int = 12) -> dict:
        messages: list = [{"role": "user", "content": user}]
        calls: list = []
        while True:
            spent = len(calls) >= limit
            with self.client.beta.messages.stream(
                model=model,
                max_tokens=self.max_tokens,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                thinking={"type": "adaptive"},
                output_config={"effort": effort},
                # The tools and the system prompt never change, so they are cached together; the
                # conversation grows by appending only, and the top-level marker caches it as it grows.
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                cache_control={"type": "ephemeral"},
                tools=tools,
                tool_choice={"type": "none" if spent else "auto"},
                messages=messages,
            ) as stream:
                message = stream.get_final_message()
            self.usage.add(stage, message.model, message.usage)
            if message.stop_reason == "refusal":
                category = getattr(message.stop_details, "category", None) if message.stop_details else None
                raise ModelRefused(f"the model declined the {stage} request" + (f" ({category})" if category else ""))
            if message.stop_reason == "max_tokens":
                raise ModelCutOff(f"the {stage} answer was cut off at {self.max_tokens:,} tokens")
            wanted = [block for block in message.content if block.type == "tool_use"]
            if not wanted:
                notes = "\n".join(block.text for block in message.content if block.type == "text").strip()
                return {"notes": notes, "calls": calls}
            # Everything the model said goes back unchanged, and every call gets its answer in one message.
            messages.append({"role": "assistant", "content": message.content})
            answers: list = []
            for block in wanted:
                if len(calls) >= limit:
                    answers.append({"type": "tool_result", "tool_use_id": block.id, "is_error": True,
                                    "content": "Not run: no tool calls are left."})
                    continue
                result = run_tool(block.name, dict(block.input))
                calls.append({"tool": block.name, "input": dict(block.input), "result": result})
                answers.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": json.dumps(result, ensure_ascii=False)})
            if len(calls) >= limit:
                answers.append({"type": "text", "text": "That was the last tool call. Write your findings now."})
            messages.append({"role": "user", "content": answers})
