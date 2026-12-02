"""Static, in-memory product catalog. No database, no network access."""

from app.models import Product

PRODUCTS: tuple[Product, ...] = (
    Product(sku="TSHIRT-BLK-M", name="Black T-Shirt (M)", price_cents=2500),
    Product(sku="MUG-CER-01", name="Ceramic Mug", price_cents=1200),
    Product(sku="HOODIE-GRY-L", name="Grey Hoodie (L)", price_cents=5900),
    Product(sku="STICKER-PK", name="Sticker Pack", price_cents=500),
    Product(sku="CAP-NVY-01", name="Navy Cap", price_cents=1800),
)

_BY_SKU: dict[str, Product] = {p.sku: p for p in PRODUCTS}


def list_products() -> list[Product]:
    return list(PRODUCTS)


def get_product(sku: str) -> Product | None:
    return _BY_SKU.get(sku)
