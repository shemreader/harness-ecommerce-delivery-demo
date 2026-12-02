import pytest

from app.models import CartItem
from app.pricing import (
    BULK_THRESHOLD_CENTS,
    CartError,
    discount_for,
    line_total_cents,
    percent_of,
    price_lines,
    promo_percent,
    quote_cart,
)


def test_line_total_multiplies_unit_price_by_quantity():
    assert line_total_cents(1200, 3) == 3600


def test_line_total_rejects_zero_quantity():
    with pytest.raises(CartError):
        line_total_cents(1200, 0)


def test_percent_of_rounds_down():
    assert percent_of(999, 10) == 99
    assert percent_of(0, 10) == 0


def test_promo_percent_is_case_insensitive_and_trims_whitespace():
    assert promo_percent(" demo10 ") == 10


def test_promo_percent_none_and_blank_mean_no_discount():
    assert promo_percent(None) == 0
    assert promo_percent("   ") == 0


def test_unknown_promo_code_is_rejected():
    with pytest.raises(CartError, match="unknown promo code"):
        promo_percent("NOPE")


def test_no_discount_below_bulk_threshold_without_promo():
    discount = discount_for(BULK_THRESHOLD_CENTS - 1, None)
    assert discount.amount_cents == 0
    assert discount.reasons == ()


def test_bulk_discount_applies_at_threshold():
    discount = discount_for(BULK_THRESHOLD_CENTS, None)
    assert discount.amount_cents == 500  # 5% of $100.00
    assert len(discount.reasons) == 1


def test_promo_and_bulk_stack_on_the_subtotal():
    discount = discount_for(10_000, "DEMO10")
    # 10% promo = 1000, 5% bulk = 500, total discount = 1500
    assert discount.amount_cents == 1500
    assert len(discount.reasons) == 2


def test_price_lines_uses_catalog_prices():
    lines = price_lines([CartItem(sku="MUG-CER-01", quantity=2)])
    assert len(lines) == 1
    assert lines[0].unit_price_cents == 1200
    assert lines[0].line_total_cents == 2400


def test_price_lines_rejects_unknown_sku():
    with pytest.raises(CartError, match="unknown sku"):
        price_lines([CartItem(sku="DOES-NOT-EXIST", quantity=1)])


def test_quote_without_discount():
    quote = quote_cart([CartItem(sku="MUG-CER-01", quantity=2)])
    assert quote.subtotal_cents == 2400
    assert quote.discount_cents == 0
    assert quote.total_cents == 2400
    assert quote.discount_reasons == []


def test_quote_with_promo_only():
    quote = quote_cart([CartItem(sku="HOODIE-GRY-L", quantity=1)], "DEMO10")
    assert quote.subtotal_cents == 5900
    assert quote.discount_cents == 590
    assert quote.total_cents == 5310


def test_quote_total_is_never_negative():
    quote = quote_cart([CartItem(sku="STICKER-PK", quantity=1)])
    assert quote.total_cents == 500
