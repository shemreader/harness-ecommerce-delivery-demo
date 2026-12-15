"""FastAPI application for ecommerce-api."""

import json
import logging
import os
import sys
import time
from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.catalog import list_products
from app.checkout import simulate_checkout
from app.models import CartRequest, CheckoutResult, ProductOut, QuoteOut
from app.pricing import CartError, quote_cart


class JsonFormatter(logging.Formatter):
    """Write one JSON object per log line to stdout."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("method", "path", "status", "duration_ms"):
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        return json.dumps(entry)


def configure_logging() -> logging.Logger:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("ecommerce-api")
    logger.handlers = [handler]
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    logger.propagate = False
    return logger


log = configure_logging()

app = FastAPI(title="ecommerce-api", version=__version__)


@app.middleware("http")
async def access_log(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    log.info(
        "request completed",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response


@app.exception_handler(CartError)
async def cart_error_handler(_: Request, exc: CartError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness: the process is running."""
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, str]:
    """Readiness: the service can serve catalog and pricing requests."""
    if not list_products():
        return JSONResponse(status_code=503, content={"status": "catalog-empty"})
    return {"status": "ready"}


@app.get("/api/products", response_model=list[ProductOut])
def products() -> list[ProductOut]:
    return [ProductOut.from_product(product) for product in list_products()]


@app.post("/api/cart/quote", response_model=QuoteOut)
def cart_quote(request: CartRequest) -> QuoteOut:
    return QuoteOut.from_quote(quote_cart(request.items, request.promo_code))


@app.post("/api/checkout", response_model=CheckoutResult)
def checkout(request: CartRequest) -> CheckoutResult:
    return simulate_checkout(request)
