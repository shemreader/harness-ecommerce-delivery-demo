from app.models import LineQuote, Product, ProductOut, Quote, QuoteOut, dollars


def test_dollars_converts_cents_to_two_decimal_amounts():
    assert dollars(2500) == 25.0
    assert dollars(590) == 5.9
    assert dollars(5) == 0.05
    assert dollars(0) == 0.0


def test_product_out_uses_dollars():
    out = ProductOut.from_product(Product(sku="MUG-CER-01", name="Ceramic Mug", price_cents=1200))
    assert out.price == 12.0
    assert "price_cents" not in out.model_dump()


def test_quote_out_converts_every_amount():
    quote = Quote(
        lines=[
            LineQuote(
                sku="TSHIRT-BLK-M",
                name="Black T-Shirt (M)",
                unit_price_cents=2500,
                quantity=4,
                line_total_cents=10000,
            )
        ],
        subtotal_cents=10000,
        discount_cents=500,
        discount_reasons=["bulk (5% off orders of $100.00 or more)"],
        total_cents=9500,
    )
    out = QuoteOut.from_quote(quote)
    assert out.lines[0].unit_price == 25.0
    assert out.lines[0].line_total == 100.0
    assert out.subtotal == 100.0
    assert out.discount == 5.0
    assert out.total == 95.0
    assert out.currency == "USD"
    assert "total_cents" not in out.model_dump()
