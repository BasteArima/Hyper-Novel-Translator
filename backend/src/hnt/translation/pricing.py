"""Token pricing for cost estimation.

Built-in defaults (USD per 1M tokens). Stage 1.7 makes these user-editable and
adds per-chapter/book aggregation and forecasting. Unknown models cost 0.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Price:
    input_per_m: float
    output_per_m: float


DEFAULT_PRICES: dict[str, Price] = {
    "claude-opus-4-8": Price(5.0, 25.0),
    "claude-opus-4-7": Price(5.0, 25.0),
    "claude-opus-4-6": Price(5.0, 25.0),
    "claude-sonnet-4-6": Price(3.0, 15.0),
    "claude-haiku-4-5": Price(1.0, 5.0),
    "claude-fable-5": Price(10.0, 50.0),
    "gpt-4o": Price(2.5, 10.0),
    "gpt-4o-mini": Price(0.15, 0.6),
    "deepseek-chat": Price(0.27, 1.10),
    "deepseek-reasoner": Price(0.55, 2.19),
}

# User overrides, loaded from the app DB on startup (task 1.7).
_OVERRIDES: dict[str, Price] = {}


def set_overrides(overrides: dict[str, Price]) -> None:
    global _OVERRIDES
    _OVERRIDES = dict(overrides)


def get_overrides() -> dict[str, Price]:
    return dict(_OVERRIDES)


def effective_prices() -> dict[str, Price]:
    merged = dict(DEFAULT_PRICES)
    merged.update(_OVERRIDES)
    return merged


def lookup_price(model: str) -> Price | None:
    """Match a model id against the effective price table (exact, then prefix)."""
    prices = effective_prices()
    if model in prices:
        return prices[model]
    for key, price in prices.items():
        if model.startswith(key) or key in model:
            return price
    return None


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    price = lookup_price(model)
    if price is None:
        return 0.0
    return (
        prompt_tokens / 1_000_000 * price.input_per_m
        + completion_tokens / 1_000_000 * price.output_per_m
    )
