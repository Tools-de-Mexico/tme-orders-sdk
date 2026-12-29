from __future__ import annotations

from tme_orders_sdk.client import TmeClient
from tme_orders_sdk.config import ClientConfig, SDK_VERSION
from tme_orders_sdk.exceptions import (
    ApiError,
    AuthenticationError,
    ConflictError,
    DomainRuleError,
    NetworkError,
    NotFoundError,
    PermissionError,
    RateLimitError,
    ServerError,
    TimeoutError,
    TmeSdkError,
    TransportError,
    ValidationError,
)
from tme_orders_sdk.models import (
    ApiMeta,
    ApiResponse,
    AuthTokenPayload,
    CreateApiKeyResult,
    HotSyncRow,
    MediaUploadResult,
    PaginationMeta,
)
from tme_orders_sdk.pagination import Page, paginate
from tme_orders_sdk.transport import HttpResponse, MultipartFile, Transport, UrllibTransport

__version__ = SDK_VERSION

__all__ = [
    "ApiError",
    "ApiMeta",
    "ApiResponse",
    "AuthTokenPayload",
    "AuthenticationError",
    "ClientConfig",
    "ConflictError",
    "CreateApiKeyResult",
    "DomainRuleError",
    "HotSyncRow",
    "HttpResponse",
    "MediaUploadResult",
    "MultipartFile",
    "NetworkError",
    "NotFoundError",
    "Page",
    "PaginationMeta",
    "PermissionError",
    "RateLimitError",
    "SDK_VERSION",
    "ServerError",
    "TimeoutError",
    "TmeClient",
    "TmeSdkError",
    "Transport",
    "TransportError",
    "UrllibTransport",
    "ValidationError",
    "__version__",
    "paginate",
]
