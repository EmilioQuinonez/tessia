"""Claude Haiku con thinking adaptativo y effort `low` (lo medido en el experimento 01, ADR-06).

- `max_tokens` incluye el thinking: con 400, a veces el thinking se lo acababa y no quedaba texto
  (Tessia no contestaba). 2,048 deja espacio; solo se pagan los tokens que se usan.
- Caché de prompts (`ephemeral`, 5 min; se apaga con `LLM_CACHE=0`): instrucciones, herramientas e historial
  no se reprocesan en cada turno.
- `thinking="disabled"` (variable `LLM_THINKING`) apaga el pensamiento para comparar latencia; Haiku 5.5 lo acepta
  con effort `low`.
"""

from __future__ import annotations

from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import is_given
from livekit.plugins import anthropic

from tessia.config import LlmThinking

DEFAULT_MAX_TOKENS = 2048


class HaikuLLM(anthropic.LLM):
    def __init__(
        self,
        model: str,
        api_key: str,
        thinking: LlmThinking = "adaptive",
        cache: bool = True,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> None:
        super().__init__(
            model=model, api_key=api_key, max_tokens=max_tokens, caching="ephemeral" if cache else NOT_GIVEN
        )
        self._thinking = thinking

    def chat(self, *args, extra_kwargs: NotGivenOr[dict] = NOT_GIVEN, **kwargs):  # type: ignore[override]
        extra = dict(extra_kwargs) if is_given(extra_kwargs) else {}
        extra.setdefault("thinking", {"type": self._thinking})
        extra.setdefault("output_config", {"effort": "low"})
        return super().chat(*args, extra_kwargs=extra, **kwargs)
