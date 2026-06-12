"""Provider Layer: a uniform interface over LLM backends for translation.

Adapters wrap the official SDKs (``anthropic`` for Claude, ``openai`` for every
OpenAI-compatible backend: OpenAI, OpenRouter, DeepSeek, Mistral, Ollama). Both
SDKs auto-retry 429/5xx with backoff, so there is no separate retry library.

Note: Claude Opus 4.7/4.8 reject ``temperature``/``top_p``/``budget_tokens``
(400) — the Claude adapter deliberately omits sampling params.
"""
