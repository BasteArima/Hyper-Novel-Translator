"""Settings endpoints: model price overrides."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from hnt.settings.prices import set_price
from hnt.translation.pricing import effective_prices, get_overrides

router = APIRouter(prefix="/settings", tags=["settings"])


class PriceRow(BaseModel):
    model: str
    input_per_m: float
    output_per_m: float
    overridden: bool


class SetPriceRequest(BaseModel):
    model: str
    input_per_m: float
    output_per_m: float


@router.get("/prices", response_model=list[PriceRow])
async def list_prices() -> list[PriceRow]:
    overrides = get_overrides()
    return [
        PriceRow(
            model=model,
            input_per_m=price.input_per_m,
            output_per_m=price.output_per_m,
            overridden=model in overrides,
        )
        for model, price in sorted(effective_prices().items())
    ]


@router.put("/prices", response_model=list[PriceRow])
async def update_price(data: SetPriceRequest) -> list[PriceRow]:
    set_price(data.model, data.input_per_m, data.output_per_m)
    return await list_prices()
