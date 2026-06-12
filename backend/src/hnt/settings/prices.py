"""Persist user price overrides in the app DB and apply them to the runtime table."""

from __future__ import annotations

from hnt.db.app_models import Setting
from hnt.db.engine import get_app_sessionmaker
from hnt.translation import pricing
from hnt.translation.pricing import Price

_KEY = "model_prices"


def load_overrides() -> dict[str, Price]:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker() as session:
        row = session.get(Setting, _KEY)
        if row is None:
            return {}
        return {
            model: Price(float(v["input"]), float(v["output"])) for model, v in row.value.items()
        }


def save_overrides(overrides: dict[str, Price]) -> None:
    sessionmaker = get_app_sessionmaker()
    data = {
        model: {"input": price.input_per_m, "output": price.output_per_m}
        for model, price in overrides.items()
    }
    with sessionmaker.begin() as session:
        row = session.get(Setting, _KEY)
        if row is None:
            session.add(Setting(key=_KEY, value=data))
        else:
            row.value = data


def reload_runtime() -> None:
    """Load overrides from the DB into the in-memory pricing table."""
    pricing.set_overrides(load_overrides())


def set_price(model: str, input_per_m: float, output_per_m: float) -> None:
    overrides = load_overrides()
    overrides[model] = Price(input_per_m, output_per_m)
    save_overrides(overrides)
    pricing.set_overrides(overrides)
