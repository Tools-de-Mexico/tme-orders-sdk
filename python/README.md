# `tme-orders-sdk` (Python)

Official, zero-dependency Python SDK for the Tools de México (`tme-orders-laravel`) `/api/v1` API.

## Features

- Full coverage of `/api/v1`: `auth`, `catalog` (all 16 catalog & ERP resources), `orders` & `order-items`, `sync` (templates, file imports, hot sync, runs, queues), and `api_keys`.
- Supports Sanctum Bearer tokens, scoped `tme_` API keys (`X-API-Key` or `Bearer`), and unauthenticated public catalog reads.
- Automatic `{ data, meta }` envelope unwrapping, `request_id` correlation, and lazy pagination iterators (`iterate()`).
- Strongly typed exception hierarchy (`TmeSdkError` -> `TransportError` / `ApiError` subclasses).
- Safe retry logic with `Retry-After` support and exponential backoff with jitter.
- Pluggable `Transport` protocol for deterministic offline unit testing.

## Installation (Local Virtual Environment)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Quickstart

### Public or API Key Catalog Access

```python
from tme_orders_sdk import TmeClient

client = TmeClient(
    base_url="https://orders.toolsdemexico.com",
    api_key="tme_your_api_key_here",
)

# Fetch a single page
page = client.catalog.products.list(
    page=1,
    per_page=20,
    filters={"is_active": True},
    include=["brand", "category"],
    sort=["name"],
)
for product in page.items:
    print(product["id"], product["name"])

# Or iterate lazily across all pages
for variant in client.catalog.product_variants.iterate(per_page=50):
    print(variant["sku"], variant.get("unit_price"))
```

### User Authentication (Sanctum Token)

```python
from tme_orders_sdk import TmeClient

anon_client = TmeClient(base_url="https://orders.toolsdemexico.com")
login_result = anon_client.auth.login(
    email="buyer@example.com",
    password="secret-password",
    device_name="erp-connector",
)

authed = anon_client.with_token(login_result["token"])
profile = authed.auth.me()
```

### Orders & Line Items

```python
order = client.orders.create(
    {
        "organization_id": 10,
        "order_type": "sales_order",
        "currency": "MXN",
    },
    idempotency_key="order-2026-0001",
)
item = client.orders.add_item(
    order["id"],
    product_variant_id=42,
    ordered_quantity=3,
)
submitted = client.orders.transition(order["id"], order_status="submitted")
```

### Sync & Templates

```python
ndjson_bytes = client.sync.download_template("products", "ndjson")
run = client.sync.import_file(
    file="catalog_updates.ndjson",
    source="erp",
    mode="queue",
)
```

### Error Handling

```python
from tme_orders_sdk import (
    AuthenticationError,
    DomainRuleError,
    PermissionError,
    RateLimitError,
    ValidationError,
)

try:
    client.orders.transition(123, order_status="confirmed")
except ValidationError as exc:
    print("Validation errors:", exc.errors)
except DomainRuleError as exc:
    print("Domain rule failed:", exc.error_code, exc.message)
except RateLimitError as exc:
    print("Retry after seconds:", exc.retry_after)
except (AuthenticationError, PermissionError) as exc:
    print("Auth failure:", exc.status_code, exc.error_code)
```

## Running Tests

```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
```
