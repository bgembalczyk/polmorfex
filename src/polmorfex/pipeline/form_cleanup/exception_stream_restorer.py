"""Shared exception-stream handling for stage 00c restorers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator


class ExceptionStreamRestorer:
    """Share the exception stream handling of Stage 00c restorers."""

    _active: bool
    _stream: Iterator[tuple[int, str]] | None
    _head: tuple[int, str] | None

    @property
    def active(self) -> bool:
        """Return whether the restoration applies."""
        return self._active

    def _take_exception(self, row_num: int) -> str | None:
        """Pop the exception cell recorded for 1-based ``row_num``."""
        if self._head is None or self._head[0] != row_num:
            return None
        _, exc_cell = self._head
        self._head = (
            next(self._stream, None) if self._stream is not None else None
        )
        return exc_cell
