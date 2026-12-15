import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


def test_health_is_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_is_ok(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_products_lists_catalog(client):
    response = client.get("/api/products")
    assert response.status_code == 200
    skus = {product["sku"] for product in response.json()}
    assert "MUG-CER-01" in skus
    assert all(product["price"] >= 0 for product in response.json())
    assert "price_cents" not in response.json()[0]


def test_cart_quote_with_promo(client):
    response = client.post(
        "/api/cart/quote",
        json={"items": [{"sku": "HOODIE-GRY-L", "quantity": 1}], "promo_code": "DEMO10"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["subtotal"] == 59.0
    assert body["discount"] == 5.9
    assert body["total"] == 53.1
    assert body["lines"][0]["unit_price"] == 59.0
    assert body["lines"][0]["line_total"] == 59.0
    assert body["currency"] == "USD"


def test_cart_quote_unknown_sku_returns_400(client):
    response = client.post(
        "/api/cart/quote",
        json={"items": [{"sku": "NOPE", "quantity": 1}]},
    )
    assert response.status_code == 400
    assert "unknown sku" in response.json()["detail"]


def test_cart_quote_unknown_promo_returns_400(client):
    response = client.post(
        "/api/cart/quote",
        json={"items": [{"sku": "MUG-CER-01", "quantity": 1}], "promo_code": "FAKE"},
    )
    assert response.status_code == 400
    assert "unknown promo code" in response.json()["detail"]


def test_cart_quote_rejects_empty_cart(client):
    response = client.post("/api/cart/quote", json={"items": []})
    assert response.status_code == 422


def test_cart_quote_rejects_quantity_out_of_range(client):
    response = client.post(
        "/api/cart/quote",
        json={"items": [{"sku": "MUG-CER-01", "quantity": 100}]},
    )
    assert response.status_code == 422


def test_cart_quote_rejects_unknown_fields(client):
    response = client.post(
        "/api/cart/quote",
        json={"items": [{"sku": "MUG-CER-01", "quantity": 1}], "admin": True},
    )
    assert response.status_code == 422


def test_checkout_is_simulated(client):
    response = client.post(
        "/api/checkout",
        json={"items": [{"sku": "CAP-NVY-01", "quantity": 2}], "promo_code": "DEMO10"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "simulated"
    assert body["simulated"] is True
    assert body["order_id"].startswith("SIM-")
    assert body["total"] == 32.4


def test_checkout_unknown_sku_returns_400(client):
    response = client.post(
        "/api/checkout",
        json={"items": [{"sku": "NOPE", "quantity": 1}]},
    )
    assert response.status_code == 400
