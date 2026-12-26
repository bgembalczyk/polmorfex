"""Types of the sample-words package."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

type RecordWords = Callable[[Mapping[str, Any]], list[str]]
