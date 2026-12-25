"""NamedTuple with the unwrapped result of a singleton-list row."""

from typing import NamedTuple


class UnwrappedRow(NamedTuple):
    """Unwrapped cells of a row and columns that forced deferral."""

    cells: dict[str, str]
    multi_columns: tuple[str, ...]
