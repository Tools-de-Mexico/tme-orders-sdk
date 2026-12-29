# TME Orders SDK — Multi-Language Engineering & Code Generation Standard

This document defines the canonical architecture, API contract semantics, error hierarchy, retry rules, documentation standards, and verification requirements for every SDK inside `Tools-de-Mexico/tme-orders-sdk` (`python`, `typescript`, `go`, `swift`, `csharp`, `php`, etc.).

All code, identifiers, docstrings, comments, error messages, and documentation in this repository MUST be written in **English**.

---

## 1. Repository Layout & Language Directories

Each language implementation lives in its own top-level directory (`python/`, `typescript/`, `go/`, `swift/`, `csharp/`, `php/`) with idiomatic packaging, build manifests, README, source files, and automated test suite.

Every language SDK MUST:
- Target the `/api/v1` HTTP surface of `tme-orders-laravel`.
- Expose a clean, resource-grouped client with zero hidden global mutable state.
- Provide an injectable/pluggable HTTP transport abstraction so 100% of API endpoints, error paths, retries, and pagination can be tested offline without live network calls.
- Have zero unnecessary third-party runtime dependencies where the language standard library provides reliable HTTP/JSON/TLS support (or use only the single canonical ecosystem HTTP client when required).

---

## 2. Client Architecture & Resource Modules

Every language SDK MUST expose a top-level client (`TmeClient` or idiomatic equivalent such as `Client` in Go) initialized with an explicit configuration object (`ClientConfig`) and optional custom transport.

### 2.1 Configuration (`ClientConfig`)
- `base_url` (string, first config field, default `http://toolsdemexico.net/catalog`): Base origin/path URL of the target server (defaulting to HTTP `http://toolsdemexico.net/catalog`, which normalizes to `http://toolsdemexico.net/catalog/api/v1`; the client MUST allow callers to override it in `ClientConfig`, normalize trailing slashes, and ensure `/api/v1` is not duplicated).
- `api_key` (optional string): Scoped TME API key (`tme_...`) sent exclusively via `X-API-Key: <key>`.
- `timeout_seconds` / `timeout` (float/duration, default `30.0` seconds).
- `max_retries` (int, default `2`): Number of retry attempts after the initial request fails with a retryable status or transient transport error.
- `retry_backoff_base_seconds` (float, default `0.5`): Base delay for exponential backoff with jitter.
- `retry_max_delay_seconds` (float, default `30.0`): Upper cap for backoff and `Retry-After` waits.
- `user_agent` (string, default `tme-orders-sdk-{lang}/{version}`).
- `default_headers` (map/dict of extra headers; MUST NOT allow `Authorization: Bearer ...`).

### 2.2 Resource Modules
Every client MUST organize endpoints into four cohesive resource modules for system-to-system integrations. User/customer session routes under `/api/v1/auth/*` (login, register, profile, password, email verification) are exclusively for end-user clients and MUST NOT be exposed by this SDK:

1. **`catalog`** (Catalog, Master Data, Inventory & Logs):
   - Covers REST resources:
     - Public-read + authenticated-write catalog: `brands`, `product-lines`, `categories`, `products`, `product-variants`, `variant-packagings`, `warehouses`, `settings`
     - Authenticated ERP / Master data: `organizations`, `persons`, `users`, `addresses`, `price-lists`, `inventory-stocks`
     - Insert-only / immutable resources: `inventory-movements` (`list`, `get`, `create`), `activity-logs` (`list`, `get`, `create`)
   - Operations: `list`, `iterate` (lazy auto-paginator), `get`, `create`, `update`, `delete`, and `upload_image` (`POST /api/v1/{resource}/{id}/image` multipart/form-data for `brands`, `products`, `product-variants`).
   - Ergonomic entity accessors (e.g. `client.catalog.products.list(...)`, `client.catalog.list("products", ...)`).

2. **`orders`**:
   - Order CRUD: `list`, `iterate`, `get`, `create`, `update`, `delete` (`/api/v1/orders`).
   - Domain actions:
     - `duplicate(order_id, order_type=None)` -> `POST /api/v1/orders/{order}/duplicate`
     - `create_child(order_id, order_type, copy_items=True)` -> `POST /api/v1/orders/{order}/children`
     - `transition(order_id, order_status, reason=None)` -> `POST /api/v1/orders/{order}/transition`
     - `add_item(order_id, product_variant_id, ordered_quantity=1, product_variant_packaging_id=None)` -> `POST /api/v1/orders/{order}/items`
   - Line items (`/api/v1/order-items`):
     - `list_items`, `iterate_items`, `get_item`, `create_item`, `update_item`, `delete_item`.

3. **`sync`**:
   - `download_template(resource, format)` -> `GET /api/v1/sync/templates/{resource}/{format}` (`ndjson`, `csv`, `xlsx`). MUST return raw binary bytes (`bytes` / `Uint8Array` / `[]byte`), NEVER attempting JSON envelope parsing.
   - `import_file(file, source, format=None, entity=None, mode=None)` -> `POST /api/v1/sync/import` (`multipart/form-data`).
   - `hot_sync(source, rows, mode=None)` -> `POST /api/v1/sync/hot`.
   - `list_runs(...)`, `iterate_runs(...)`, `get_run(sync_run_id)` -> `/api/v1/sync-runs`.
   - `dispatch_run(sync_run_id, mode=None)` -> `POST /api/v1/sync/runs/{syncRun}/dispatch`.
   - `cancel_run(sync_run_id)` -> `POST /api/v1/sync/runs/{syncRun}/cancel`.
   - `list_run_items(...)`, `iterate_run_items(...)`, `get_run_item(item_id)` -> `/api/v1/sync-run-items` (immutable).
   - `get_queues()` -> `GET /api/v1/sync/queues`.
   - `queue_action(action, queue=None)` -> `POST /api/v1/sync/queues/action`.

4. **`api_keys`**:
   - `list`, `iterate`, `get`, `create`, `update`, `revoke` (`POST /api/v1/api-keys/{id}/revoke`), `delete` (`/api/v1/api-keys`).
   - Note: `create` returns `plain_text_key` once alongside the created key record; SDKs must preserve `plain_text_key` without caching or logging it.

---

## 3. Authentication Semantics

This SDK is designed exclusively for external system-to-system integrations and MUST use scoped API keys only:

1. **Scoped API Key (`ApiKey`, prefixed `tme_`)**:
   - Sent exclusively as `X-API-Key: tme_...`.
   - Supported on all protected `/api/v1` resource, order, sync, and API-key endpoints, as well as optional-auth public catalog reads (where presenting a key reveals authenticated fields such as pricing and enforces key scopes/rate limits).
2. **Bearer Tokens Disallowed**:
   - Sanctum personal access tokens and any `Authorization: Bearer ...` authentication are strictly reserved for end-user / customer sessions and MUST NOT be permitted by the SDK.
   - Attempting to pass an `Authorization: Bearer ...` header in `default_headers` or per-request headers MUST raise a validation/value error.

SDKs MUST:
- Allow configuring `api_key` or unauthenticated (public catalog) usage.
- Provide immutable/scoped helper constructors (e.g., `client.with_api_key(...)`) or clean client instantiation without mutating sibling clients.
- Never log `X-API-Key` or `plain_text_key` values.

---

## 4. `/api/v1` Response Envelope, Query Pipeline & Pagination

### 4.1 JSON Envelope (`WrapApiResponse`)
All 2xx JSON responses from `/api/v1` follow:
```json
{
  "data": "<object | array | scalar>",
  "meta": {
    "request_id": "uuid-or-echoed-x-request-id",
    "timestamp": "2026-01-01T00:00:00Z",
    "pagination": {
      "current_page": 1,
      "per_page": 15,
      "total": 42,
      "last_page": 3,
      "from": 1,
      "to": 15,
      "path": "https://.../api/v1/products",
      "next_page_url": "https://.../api/v1/products?page=2",
      "prev_page_url": null
    }
  }
}
```
- **204 No Content** (`DELETE` endpoints): returns empty body (`None` / `void` / `nil`).
- **Binary responses** (`GET /api/v1/sync/templates/{resource}/{format}`): return raw file bytes; do NOT unwrap JSON.
- **Unwrapping**: SDK resource methods unwrap `data` by default and attach or return `meta` (`request_id`, `timestamp`, `pagination`) via structured response objects (`Page` for paginated lists, `ApiResponse` when metadata is requested).
- **Correlation**: Send `X-Request-Id` when supplied by caller (or preserve response `X-Request-Id` / `meta.request_id` on both returned responses and raised `ApiError` exceptions).

### 4.2 Query Pipeline Parameters
Resource `list` / `iterate` and `get` methods support:
- `page` (int), `per_page` (int)
- `filter` (map of `field -> value | list[value]`, serialized as `filter[field]=a,b` or `filter[field][]=a`)
- `search` (string)
- `sort` (string or list of strings, e.g. `["position", "-id"]` -> `sort=position,-id`)
- `include` (string or list of relation paths, e.g. `["brand", "variants.packagings"]` -> `include=brand,variants.packagings`)
- `fields` (string or map of resource/relation -> list of columns, e.g. `{"products": ["id", "name"], "brand": ["id", "name"]}` -> `fields[products]=id,name&fields[brand]=id,name`)

### 4.3 Pagination
Every SDK MUST provide:
- `list(...) -> Page<T>`: fetches a single page containing `items`, `pagination` (`PaginationMeta`), and `meta` (`ApiMeta`), plus helpers `has_next_page` / `next_page`.
- `iterate(...) -> Iterator<T> / AsyncIterable<T>`: lazily fetches pages starting from `page` until `current_page >= last_page` or empty results.

---

## 5. Structured Error Hierarchy

Every SDK MUST translate transport failures and HTTP 4xx/5xx responses into a consistent, strongly typed exception/error hierarchy rooted at `TmeSdkError`:

```text
TmeSdkError (base error)
├── TransportError (no valid HTTP response or connection/IO failure)
│   ├── NetworkError (DNS, connection refused, TLS, socket reset)
│   └── TimeoutError (connect or read timeout)
└── ApiError (HTTP status >= 400; carries status_code, message, error_code, request_id, response_body, headers)
    ├── AuthenticationError (HTTP 401; e.g. INVALID_API_KEY, API_KEY_REVOKED, API_KEY_INACTIVE, API_KEY_EXPIRED, unauthenticated)
    ├── PermissionError (HTTP 403; insufficient scope, policy denial, tenant mismatch)
    ├── NotFoundError (HTTP 404)
    ├── ValidationError (HTTP 422 with `errors` field-map and no overriding domain `error_code`, or HTTP 422 validation failure)
    ├── DomainRuleError (HTTP 400, 409, or 422 carrying an `error_code` such as OrderDomainException)
    │   └── ConflictError (HTTP 409 specifically, or DomainRuleError alias when 409)
    ├── RateLimitError (HTTP 429; parses `retry_after` from JSON `retry_after` or `Retry-After` header, plus `rate_limit` / `rate_limit_remaining`)
    └── ServerError (HTTP 500–599)
```

### Error Mapping Rules
1. Inspect HTTP status code and JSON body `{ message, error_code?, errors?, retry_after? }`.
2. Extract `request_id` from `X-Request-Id` response header (or body `meta.request_id` if present).
3. `401` -> `AuthenticationError`.
4. `403` -> `PermissionError`.
5. `404` -> `NotFoundError`.
6. `409` -> `ConflictError` (subclass of `DomainRuleError`).
7. `422`:
   - If `error_code` is present (and `errors` is absent/empty) -> `DomainRuleError`.
   - Otherwise -> `ValidationError` with `errors: dict[str, list[str]]` (preserving `error_code` if also present).
8. `400` -> `DomainRuleError` if `error_code` is present, else `ApiError`.
9. `429` -> `RateLimitError` (`retry_after: float | None` parsed from JSON `retry_after` or numeric `Retry-After` header).
10. `>= 500` -> `ServerError`.
11. `405` / other `4xx` -> `ApiError`.

---

## 6. Retry & Rate-Limit Policy

To remain safe under concurrent load and strict per-key rate limits without duplicating side effects:

1. **Retryable Methods**:
   - Safe/idempotent HTTP methods (`GET`, `HEAD`, `PUT`, `DELETE`, `OPTIONS`) MAY retry automatically.
   - Non-idempotent `POST` requests MUST NOT retry automatically **unless** the caller explicitly supplies an `Idempotency-Key` header (or `idempotency_key` parameter).
2. **Retryable Conditions**:
   - `TransportError` (`NetworkError`, `TimeoutError`) when the method is retryable.
   - HTTP `429` (`RateLimitError`), honoring `Retry-After` / JSON `retry_after` (clamped to `retry_max_delay_seconds`).
   - HTTP `502`, `503`, `504` (`ServerError` gateway/availability errors) with exponential backoff + full/equal jitter:
     `delay = min(retry_max_delay_seconds, retry_backoff_base_seconds * (2 ** attempt)) * jitter_factor` (where `jitter_factor` is in `[0.5, 1.0]`).
   - Never retry `400`, `401`, `403`, `404`, `409`, `422`, or `500` (unless explicitly configured otherwise, `500` is non-retryable by default to surface server bugs promptly).
3. **Observability**:
   - Preserve `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `Retry-After` headers on `RateLimitError` and response metadata when present.

---

## 7. Idiomatic Language Semantics, Typing & Documentation

- **Naming**: Follow each language's official style guide (`snake_case` in Python/Rust/Ruby, `camelCase` in TypeScript/Swift/Java, `PascalCase` exported symbols in Go/C#). Keep API field names and `ResourceKey` wire values (`"product-variants"`, `"order-items"`, etc.) exact.
- **Typing**: Use full static type annotations (`from __future__ import annotations`, dataclasses/`TypedDict` in Python, strict TS types, Go structs, etc.) so IDE autocomplete and static analyzers (`mypy`/`pyright`, `tsc`, `go vet`) succeed cleanly.
- **Docstrings**: Document every public class, method, parameter, return type, and raised error class in English, including short usage notes for non-obvious parameters (`download_template` raw bytes, `hot_sync` row envelope format).
- **No Unbounded State**: Do not retain unbounded caches of requests, responses, or tokens in client instances.

---

## 8. Mandatory Automated Verification Per Language

Before any language SDK is considered complete:
1. **Isolated environment**: Use a language-local isolated environment (e.g. Python `.venv`, Node local `node_modules`, Go module cache).
2. **Comprehensive unit & mock-transport tests**:
   - Every endpoint across `catalog`, `orders`, `sync`, and `api_keys`.
   - Default `base_url` (`http://toolsdemexico.net/catalog`) and explicit custom `base_url` normalization.
   - Rejection of `Authorization: Bearer ...` headers.
   - Envelope unwrapping (`{ data, meta }`), `request_id` propagation, and 204 empty responses.
   - Query string encoding (`filter`, `sort`, `include`, `fields`, `search`, `page`, `per_page`).
   - Lazy pagination across multiple pages and edge cases (`total == 0`, single page).
   - Full error hierarchy mapping (`401`, `403`, `404`, `409`, `422` validation vs `422` domain rule, `429`, `5xx`, network/timeout).
   - Retry behavior: `429` honoring `Retry-After`, `503` exponential backoff, `POST` NOT retried without `Idempotency-Key`, `POST` retried WITH `Idempotency-Key`.
   - Multipart file upload formatting (`upload_image`, `import_file`).
   - Binary download (`sync.download_template`) returning raw `bytes`.
3. **Zero failures**: All tests and packaging/editable-install checks MUST pass cleanly inside the isolated environment.
