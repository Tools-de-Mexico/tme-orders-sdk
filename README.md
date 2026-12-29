# TME Orders SDK (`tme-orders-sdk`)

Official multi-language SDK monorepo for the Tools de México (`tme-orders-laravel`) `/api/v1` platform.

## Repository Layout

```text
tme-orders-sdk/
├── AGENTS.md          # Multi-language SDK architecture, error, auth, retry, and verification specification
├── README.md          # This file
└── python/            # Official Python SDK (`tme-orders-sdk`, Python >= 3.11)
```

## Available SDKs

| Language | Directory | Package | Status |
|---|---|---|---|
| Python | [`python/`](./python) | `tme-orders-sdk` (`tme_orders_sdk`) | Available |

## Contributing / Generating New Language SDKs

Every SDK in this repository MUST strictly adhere to [`AGENTS.md`](./AGENTS.md) so authentication, `/api/v1` envelope handling, structured error hierarchies, pagination, retries, documentation, and test coverage remain consistent across languages.
