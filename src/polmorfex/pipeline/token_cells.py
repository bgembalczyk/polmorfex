"""Hooks over the JSON cells of one token row.

A source which stores its tokens here registers the cleaning, the
deferral reason, the summary metadata and the restoration of its
lemma cells; the readers use them to rebuild the written rows.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

RESTATED_LEMMAS_KEY = "restated_lemmas"
# The column of the deferred tokens with their number in the source.
TOKEN_ROW_COLUMN = "token_row"  # noqa: S105


class TokenCells(Protocol):
    """Clean, defer, describe and restore the cells of one token."""

    def clean(self, row: dict[str, str]) -> None:
        """Shorten the plain cells of one token."""

    def deferral(self, row: Mapping[str, str]) -> tuple[str, tuple[str, ...]]:
        """Return why the token of these JSON cells is deferred."""

    def metadata(self) -> dict[str, Any]:
        """Describe the stored lemmas for ``SUMMARY.yaml``."""

    def restore(self, cells: dict[str, str], meta: Mapping[str, str]) -> None:
        """Put the lemma back into the JSON cells of one token."""


TOKEN_CELLS: SourceRegistry[TokenCells] = SourceRegistry("TOKEN_CELLS")
