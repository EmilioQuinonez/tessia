"""Claude Haiku con thinking adaptativo y effort `low` (lo medido en el experimento 01, ADR-06)."""

from __future__ import annotations

from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import is_given
from livekit.plugins import anthropic


class HaikuLLM(anthropic.LLM):
    def __init__(self, model: str, api_key: str, max_tokens: int = 400) -> None:
        super().__init__(model=model, api_key=api_key, max_tokens=max_tokens)

    def chat(self, *args, extra_kwargs: NotGivenOr[dict] = NOT_GIVEN, **kwargs):  # type: ignore[override]
        extra = dict(extra_kwargs) if is_given(extra_kwargs) else {}
        extra.setdefault("thinking", {"type": "adaptive"})
        extra.setdefault("output_config", {"effort": "low"})
        return super().chat(*args, extra_kwargs=extra, **kwargs)
