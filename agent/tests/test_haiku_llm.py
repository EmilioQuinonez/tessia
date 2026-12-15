"""Haiku: espacio para el thinking, caché de prompts y modo de thinking (ADR-06)."""

from tessia.providers.haiku_llm import DEFAULT_MAX_TOKENS, HaikuLLM


def test_max_tokens_leaves_room_for_thinking():
    """Con 400 el thinking a veces se acababa el límite y Tessia no contestaba."""
    haiku = HaikuLLM(model="claude-haiku-5-5", api_key="sk-test")

    assert haiku._opts.max_tokens == DEFAULT_MAX_TOKENS >= 2048


def test_cache_on_by_default_and_can_be_turned_off():
    assert HaikuLLM(model="claude-haiku-5-5", api_key="sk-test")._opts.caching == "ephemeral"
    assert HaikuLLM(model="claude-haiku-5-5", api_key="sk-test", cache=False)._opts.caching != "ephemeral"
