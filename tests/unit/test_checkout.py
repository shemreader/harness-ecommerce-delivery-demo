from app.checkout import order_id_for, simulate_checkout
from app.models import CartItem, CartRequest
from app.pricing import quote_cart


def _request(promo: str | None = None) -> CartRequest:
    return CartRequest(items=[CartItem(sku="CAP-NVY-01", quantity=2)], promo_code=promo)


def test_checkout_returns_simulated_result():
    result = simulate_checkout(_request())
    assert result.status == "simulated"
    assert result.simulated is True
    assert result.currency == "USD"
    assert result.total_cents == 3600


def test_order_id_is_deterministic_for_the_same_cart():
    request = _request("DEMO10")
    quote = quote_cart(request.items, request.promo_code)
    assert order_id_for(request, quote) == order_id_for(request, quote)


def test_order_id_format():
    result = simulate_checkout(_request())
    assert result.order_id.startswith("SIM-")
    assert len(result.order_id) == len("SIM-") + 12


def test_order_id_changes_when_cart_changes():
    first = simulate_checkout(_request())
    other = simulate_checkout(CartRequest(items=[CartItem(sku="CAP-NVY-01", quantity=3)]))
    assert first.order_id != other.order_id


def test_checkout_normalises_promo_case_in_order_id():
    upper = simulate_checkout(_request("DEMO10"))
    lower = simulate_checkout(_request("demo10"))
    assert upper.order_id == lower.order_id
