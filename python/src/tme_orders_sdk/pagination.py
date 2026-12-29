from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Generic, Iterator, TypeVar

from tme_orders_sdk.models import ApiMeta, PaginationMeta

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    """A single paginated page of API records.

    Attributes:
        items: List of records returned in this page.
        pagination: Pagination counts and page boundaries.
        meta: Envelope metadata including ``request_id`` and ``timestamp``.
    """

    items: list[T]
    pagination: PaginationMeta
    meta: ApiMeta

    @property
    def has_next_page(self) -> bool:
        """Return ``True`` when more pages follow ``current_page``."""
        return self.pagination.current_page < self.pagination.last_page

    def __iter__(self) -> Iterator[T]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


def paginate(
    fetch_page: Callable[[int], Page[T]],
    *,
    start_page: int = 1,
) -> Iterator[T]:
    """Lazily yield items across all pages starting at ``start_page``.

    Args:
        fetch_page: Callable accepting a 1-based page number and returning a :class:`Page`.
        start_page: First page index to request (must be >= 1).

    Yields:
        Individual records in server-returned order across pages.
    """
    if start_page < 1:
        raise ValueError("start_page must be >= 1.")

    current_page = start_page
    while True:
        page = fetch_page(current_page)
        for item in page.items:
            yield item

        if not page.has_next_page or not page.items:
            break

        current_page = page.pagination.current_page + 1
