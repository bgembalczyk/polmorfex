"""NamedTuple with the unwrapped result of a singleton-list row."""

from typing import TYPE_CHECKING, NamedTuple

from polmorfex.pipeline.singleton_lists.functions import unwrap_cell

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class UnwrappedRow(NamedTuple):
    """Unwrapped cells of a row and columns that forced deferral."""

    cells: dict[str, str]
    multi_columns: tuple[str, ...]

    @classmethod
    def unwrap_row(
        cls,
        row: Mapping[str, str],
        columns: Sequence[str],
        depths: Mapping[str, int] | None = None,
    ) -> UnwrappedRow:
        """Unwrap singleton-list ``columns`` of ``row`` or defer it.

        When at least one qualifying column holds a multi-element
        list, the original row is returned untouched together with all
        triggering column names.
        """
        if not columns:
            return cls(dict(row), ())
        depth_map = depths or {}
        unwrapped: dict[str, str] = {}
        multi: list[str] = []
        for column in columns:
            new_cell, is_multi = unwrap_cell(
                row[column], depth_map.get(column, 1)
            )
            if is_multi:
                multi.append(column)
            else:
                unwrapped[column] = new_cell
        if multi:
            return cls(dict(row), tuple(multi))
        return cls({**row, **unwrapped}, ())
