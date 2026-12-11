"""Shared pagination primitives for the ATLAS service layer.

The field names match the pagination contract in
:mod:`atlas.core.api.versioning` exactly::

    {"page": 1, "per_page": 20, "total": 100, "items": [...]}

The dataclass lives in its own module so that several services can return
pages without depending on one another. It is re-exported from
:mod:`atlas.core.services.content` and :mod:`atlas.core.services`, so the
public surface is unchanged for existing callers.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Page[T]:
    """A single page of results.

    Attributes:
        page: The 1-based page number that was returned.
        per_page: The requested number of records per page.
        total: The total number of records matching the query.
        items: The records on this page.
    """

    page: int
    per_page: int
    total: int
    items: list[T]


__all__ = ["Page"]
