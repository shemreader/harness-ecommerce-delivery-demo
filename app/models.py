"""Request and response schemas for ecommerce-api.

Internally all money is integer cents (see app/pricing.py). The API responses
below expose dollar amounts, rounded to two decimals, under plain field names.
"""

from pydantic import BaseModel, ConfigDict, Field


def dollars(cents: int) -> float:
    """Convert integer cents to a dollar amount with two decimal places."""
    return round(cents / 100, 2)


class Product(BaseModel):
    """Catalog entry. Internal only: the API returns ProductOut."""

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
    """Priced line in cents. Internal only: the API returns LineQuoteOut."""

    sku: str
    name: str
    unit_price_cents: int
    quantity: int
    line_total_cents: int


class Quote(BaseModel):
    """Priced cart in cents. Internal only: the API returns QuoteOut."""

    lines: list[LineQuote]
    subtotal_cents: int
    discount_cents: int
    discount_reasons: list[str]
    total_cents: int
    currency: str = "USD"


class ProductOut(BaseModel):
    sku: str
    name: str
    price: float

    @classmethod
    def from_product(cls, product: Product) -> "ProductOut":
        return cls(sku=product.sku, name=product.name, price=dollars(product.price_cents))


class LineQuoteOut(BaseModel):
    sku: str
    name: str
    unit_price: float
    quantity: int
    line_total: float


class QuoteOut(BaseModel):
    lines: list[LineQuoteOut]
    subtotal: float
    discount: float
    discount_reasons: list[str]
    total: float
    currency: str = "USD"

    @classmethod
    def from_quote(cls, quote: Quote) -> "QuoteOut":
        return cls(
            lines=[
                LineQuoteOut(
                    sku=line.sku,
                    name=line.name,
                    unit_price=dollars(line.unit_price_cents),
                    quantity=line.quantity,
                    line_total=dollars(line.line_total_cents),
                )
                for line in quote.lines
            ],
            subtotal=dollars(quote.subtotal_cents),
            discount=dollars(quote.discount_cents),
            discount_reasons=quote.discount_reasons,
            total=dollars(quote.total_cents),
            currency=quote.currency,
        )


class CheckoutResult(BaseModel):
    order_id: str
    status: str
    total: float
    currency: str
    simulated: bool = True
