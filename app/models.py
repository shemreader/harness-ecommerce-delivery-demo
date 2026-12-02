"""Request and response schemas for ecommerce-api."""

from pydantic import BaseModel, ConfigDict, Field


class Product(BaseModel):
    sku: str
    name: str
    price_cents: int = Field(ge=0)


class CartItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=99)


class CartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CartItem] = Field(min_length=1, max_length=50)
    promo_code: str | None = Field(default=None, max_length=32)


class LineQuote(BaseModel):
    sku: str
    name: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class Quote(BaseModel):
    lines: list[LineQuote]
    subtotal_cents: int
    discount_cents: int
    discount_reasons: list[str]
    total_cents: int
    currency: str = "USD"


class CheckoutResult(BaseModel):
    order_id: str
    status: str
    total_cents: int
    currency: str
    simulated: bool = True
