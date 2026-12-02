"""Pricing rules: line totals, promo codes, bulk discount, and cart quotes.

All money is integer cents. Percentage discounts round down (floor) so the
result is deterministic and never over-discounts.

Rules:
- Promo code DEMO10 takes 10% off the subtotal.
- Bulk rule: a subtotal of 10000 cents ($100.00) or more takes 5% off.
- Promo and bulk discounts stack, each calculated on the subtotal.
- Total is never negative.
"""

from dataclasses import dataclass

from app.catalog import get_product
from app.models import CartItem, LineQuote, Quote

PROMO_CODES: dict[str, int] = {"DEMO10": 10}
BULK_THRESHOLD_CENTS = 10_000
BULK_PERCENT = 5


class CartError(ValueError):
    """Raised when a cart cannot be priced (unknown SKU or unknown promo code)."""


@dataclass(frozen=True)
class Discount:
    amount_cents: int
    reasons: tuple[str, ...]


def line_total_cents(unit_price_cents: int, quantity: int) -> int:
    if quantity < 1:
        raise CartError("quantity must be at least 1")
    return unit_price_cents * quantity


def percent_of(amount_cents: int, percent: int) -> int:
    return amount_cents * percent // 100


def promo_percent(promo_code: str | None) -> int:
    if promo_code is None or promo_code.strip() == "":
        return 0
    percent = PROMO_CODES.get(promo_code.strip().upper())
    if percent is None:
        raise CartError(f"unknown promo code: {promo_code}")
    return percent


def discount_for(subtotal_cents: int, promo_code: str | None) -> Discount:
    reasons: list[str] = []
    amount = 0

    promo = promo_percent(promo_code)
    if promo:
        amount += percent_of(subtotal_cents, promo)
        reasons.append(f"promo {promo_code.strip().upper()} ({promo}% off)")

    if subtotal_cents >= BULK_THRESHOLD_CENTS:
        amount += percent_of(subtotal_cents, BULK_PERCENT)
        reasons.append(f"bulk ({BULK_PERCENT}% off orders of $100.00 or more)")

    return Discount(amount_cents=amount, reasons=tuple(reasons))


def price_lines(items: list[CartItem]) -> list[LineQuote]:
    lines: list[LineQuote] = []
    for item in items:
        product = get_product(item.sku)
        if product is None:
            raise CartError(f"unknown sku: {item.sku}")
        lines.append(
            LineQuote(
                sku=product.sku,
                name=product.name,
                unit_price_cents=product.price_cents,
                quantity=item.quantity,
                line_total_cents=line_total_cents(product.price_cents, item.quantity),
            )
        )
    return lines


def quote_cart(items: list[CartItem], promo_code: str | None = None) -> Quote:
    lines = price_lines(items)
    subtotal = sum(line.line_total_cents for line in lines)
    discount = discount_for(subtotal, promo_code)
    total = max(subtotal - discount.amount_cents, 0)
    return Quote(
        lines=lines,
        subtotal_cents=subtotal,
        discount_cents=discount.amount_cents,
        discount_reasons=list(discount.reasons),
        total_cents=total,
    )
