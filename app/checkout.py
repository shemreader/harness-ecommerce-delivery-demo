"""Checkout simulation. Nothing is charged and no payment provider is contacted."""

import hashlib
import json

from app.models import CartRequest, CheckoutResult, Quote, dollars
from app.pricing import quote_cart


def order_id_for(request: CartRequest, quote: Quote) -> str:
    """Deterministic order id: the same cart always yields the same id."""
    payload = json.dumps(
        {
            "items": [item.model_dump() for item in request.items],
            "promo_code": (request.promo_code or "").strip().upper(),
            "total_cents": quote.total_cents,
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"SIM-{digest[:12].upper()}"


def simulate_checkout(request: CartRequest) -> CheckoutResult:
    quote = quote_cart(request.items, request.promo_code)
    return CheckoutResult(
        order_id=order_id_for(request, quote),
        status="simulated",
        total=dollars(quote.total_cents),
        currency=quote.currency,
        simulated=True,
    )
