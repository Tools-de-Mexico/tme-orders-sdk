from __future__ import annotations

import json
import random
import time
from typing import Any, Callable, Mapping, Sequence

from tme_orders_sdk.config import ClientConfig
from tme_orders_sdk.exceptions import (
    ApiError,
    RateLimitError,
    ServerError,
    TransportError,
    build_api_error,
)
from tme_orders_sdk.models import ApiMeta, ApiResponse
from tme_orders_sdk.resources.api_keys import ApiKeysResource
from tme_orders_sdk.resources.auth import AuthResource
from tme_orders_sdk.resources.catalog import CatalogResource
from tme_orders_sdk.resources.orders import OrdersResource
from tme_orders_sdk.resources.sync import SyncResource
from tme_orders_sdk.transport import (
    HttpResponse,
    MultipartFile,
    Transport,
    UrllibTransport,
    encode_multipart_form_data,
    encode_query_params,
)

_RETRYABLE_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "PUT", "DELETE", "OPTIONS"})
_RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504})


class TmeClient:
    """High-level synchronous client for the TME Orders ``/api/v1`` REST API.

    Resource groups:
        - ``client.auth``: Sanctum authentication, profile, password, and email verification.
        - ``client.catalog``: Catalog, ERP master data, inventory, and activity logs.
        - ``client.orders``: Orders, hierarchy/workflow actions, and order line items.
        - ``client.sync``: Templates, file/hot imports, sync runs, and queue controls.
        - ``client.api_keys``: Scoped API key management and revocation.

    Example::

        from tme_orders_sdk import TmeClient

        with TmeClient(base_url="https://orders.toolsdemexico.com", api_key="tme_...") as client:
            page = client.catalog.products.list(per_page=25)
            for product in page:
                print(product["name"])
    """

    def __init__(
        self,
        config: ClientConfig | None = None,
        *,
        base_url: str | None = None,
        token: str | None = None,
        api_key: str | None = None,
        api_key_header: str = "X-API-Key",
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        transport: Transport | None = None,
        sleep_fn: Callable[[float], None] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        if config is not None:
            self.config = config
        else:
            if base_url is None:
                raise ValueError("Either 'config' or 'base_url' must be provided.")
            self.config = ClientConfig(
                base_url=base_url,
                token=token,
                api_key=api_key,
                api_key_header=api_key_header,  # type: ignore[arg-type]
                timeout_seconds=timeout_seconds,
                max_retries=max_retries,
            )

        self._transport: Transport = transport if transport is not None else UrllibTransport()
        self._sleep = sleep_fn if sleep_fn is not None else time.sleep
        self._rng = rng if rng is not None else random.Random()

        self.auth = AuthResource(self)
        self.catalog = CatalogResource(self)
        self.orders = OrdersResource(self)
        self.sync = SyncResource(self)
        self.api_keys = ApiKeysResource(self)

    def with_token(self, token: str | None) -> TmeClient:
        """Return a new :class:`TmeClient` configured with a Sanctum Bearer ``token``."""
        new_cfg = self.config.clone_with(token=token, api_key=None)
        return TmeClient(
            new_cfg,
            transport=self._transport,
            sleep_fn=self._sleep,
            rng=self._rng,
        )

    def with_api_key(
        self,
        api_key: str | None,
        *,
        api_key_header: str | None = None,
    ) -> TmeClient:
        """Return a new :class:`TmeClient` configured with a scoped ``tme_`` API key."""
        changes: dict[str, Any] = {"api_key": api_key, "token": None}
        if api_key_header is not None:
            changes["api_key_header"] = api_key_header
        new_cfg = self.config.clone_with(**changes)
        return TmeClient(
            new_cfg,
            transport=self._transport,
            sleep_fn=self._sleep,
            rng=self._rng,
        )

    def close(self) -> None:
        """Close the underlying HTTP transport."""
        self._transport.close()

    def __enter__(self) -> TmeClient:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def request_json(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_body: Any = None,
        form_fields: Mapping[str, str | None] | None = None,
        files: Sequence[MultipartFile] | None = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
    ) -> ApiResponse[Any]:
        """Execute an HTTP request and unwrap the ``{ data, meta }`` JSON envelope.

        Returns:
            :class:`ApiResponse` with ``data`` unwrapped (or ``None`` for 204).
        """
        extra_headers = dict(headers or {})
        extra_headers.setdefault("Accept", "application/json")
        if idempotency_key is not None:
            extra_headers["Idempotency-Key"] = idempotency_key

        body_bytes: bytes | None = None
        if files is not None:
            body_bytes, content_type = encode_multipart_form_data(form_fields, files)
            extra_headers["Content-Type"] = content_type
        elif json_body is not None:
            body_bytes = json.dumps(json_body).encode("utf-8")
            extra_headers.setdefault("Content-Type", "application/json")

        response = self._send_with_retries(
            method=method,
            path=path,
            params=params,
            body=body_bytes,
            extra_headers=extra_headers,
        )

        if response.status_code == 204 or not response.body:
            req_id = response.get_header("X-Request-Id")
            return ApiResponse(
                data=None,
                meta=ApiMeta(request_id=req_id),
                status_code=response.status_code,
                headers=response.headers,
            )

        payload = self._decode_json_safe(response)
        if payload is None:
            return ApiResponse(
                data=response.text(),
                meta=ApiMeta(request_id=response.get_header("X-Request-Id")),
                status_code=response.status_code,
                headers=response.headers,
            )

        if isinstance(payload, Mapping) and "data" in payload and "meta" in payload:
            raw_meta = payload.get("meta")
            meta = ApiMeta.from_dict(
                raw_meta if isinstance(raw_meta, Mapping) else None,
                fallback_request_id=response.get_header("X-Request-Id"),
            )
            return ApiResponse(
                data=payload["data"],
                meta=meta,
                status_code=response.status_code,
                headers=response.headers,
            )

        return ApiResponse(
            data=payload,
            meta=ApiMeta(request_id=response.get_header("X-Request-Id")),
            status_code=response.status_code,
            headers=response.headers,
        )

    def request_bytes(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> tuple[bytes, ApiMeta]:
        """Execute an HTTP request returning raw binary bytes (without JSON unwrapping)."""
        extra_headers = dict(headers or {})
        extra_headers.setdefault("Accept", "*/*")

        response = self._send_with_retries(
            method=method,
            path=path,
            params=params,
            body=None,
            extra_headers=extra_headers,
        )
        meta = ApiMeta(request_id=response.get_header("X-Request-Id"))
        return response.body, meta

    def _build_url(self, path: str, params: Mapping[str, Any] | None) -> str:
        base = self.config.normalized_api_base_url()
        normalized_path = path if path.startswith("/") else f"/{path}"
        url = f"{base}{normalized_path}"
        query = encode_query_params(params)
        if query:
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}{query}"
        return url

    def _build_headers(self, extra_headers: Mapping[str, str]) -> dict[str, str]:
        headers: dict[str, str] = {
            "User-Agent": self.config.user_agent,
            **self.config.default_headers,
        }

        if self.config.api_key:
            if self.config.api_key_header == "bearer":
                headers["Authorization"] = f"Bearer {self.config.api_key}"
            else:
                headers["X-API-Key"] = self.config.api_key
        elif self.config.token:
            headers["Authorization"] = f"Bearer {self.config.token}"

        headers.update(extra_headers)
        return headers

    def _is_retryable_request(self, method: str, headers: Mapping[str, str]) -> bool:
        upper = method.upper()
        if upper in _RETRYABLE_IDEMPOTENT_METHODS:
            return True
        if upper == "POST":
            return any(k.lower() == "idempotency-key" and bool(v.strip()) for k, v in headers.items())
        return False

    def _compute_retry_delay(self, attempt: int, error: ApiError | None = None) -> float:
        max_delay = self.config.retry_max_delay_seconds
        if isinstance(error, RateLimitError) and error.retry_after is not None:
            return min(max_delay, max(0.0, error.retry_after))

        base = self.config.retry_backoff_base_seconds
        exponential = base * (2 ** attempt)
        jitter_factor = 0.5 + (0.5 * self._rng.random())
        return min(max_delay, exponential * jitter_factor)

    def _send_with_retries(
        self,
        *,
        method: str,
        path: str,
        params: Mapping[str, Any] | None,
        body: bytes | None,
        extra_headers: Mapping[str, str],
    ) -> HttpResponse:
        url = self._build_url(path, params)
        headers = self._build_headers(extra_headers)
        can_retry = self._is_retryable_request(method, headers)
        attempts = 1 + (self.config.max_retries if can_retry else 0)

        for attempt in range(attempts):
            is_last_attempt = attempt >= attempts - 1
            try:
                response = self._transport.send(
                    method.upper(),
                    url,
                    headers=headers,
                    body=body,
                    timeout_seconds=self.config.timeout_seconds,
                )
            except TransportError:
                if is_last_attempt or not can_retry:
                    raise
                self._sleep(self._compute_retry_delay(attempt))
                continue

            if response.status_code < 400:
                return response

            payload = self._decode_json_safe(response)
            api_error = build_api_error(
                response.status_code,
                response.headers,
                payload,
                raw_text=response.text() if payload is None else "",
            )

            if (
                not is_last_attempt
                and can_retry
                and response.status_code in _RETRYABLE_STATUS_CODES
                and isinstance(api_error, (RateLimitError, ServerError))
            ):
                self._sleep(self._compute_retry_delay(attempt, api_error))
                continue

            raise api_error

        raise AssertionError("Unreachable retry loop state")

    @staticmethod
    def _decode_json_safe(response: HttpResponse) -> Any:
        if not response.body:
            return None
        try:
            return response.json_data()
        except (ValueError, UnicodeDecodeError):
            return None
