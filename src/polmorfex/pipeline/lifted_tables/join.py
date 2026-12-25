"""Join functions of the ``lifted_tables`` stage."""

from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.lifted_tables.constants import (
    FEATURES_KEY,
    LABELLED_KEY,
    LISTS_KEY,
    OBJECTS_KEY,
    SEPARATOR,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


def original_columns(
    columns: Sequence[str], lifted: Mapping[str, Sequence[str]]
) -> list[str]:
    """Return the columns that ``columns`` were made from."""
    return list(
        dict.fromkeys(
            prefix if prefix in lifted and key else name
            for name in columns
            for prefix, _, key in [name.partition(SEPARATOR)]
        )
    )


def lifted_columns(summary: Mapping[str, Any]) -> dict[str, Sequence[str]]:
    """Return the lifted columns named by the summary of a table."""
    return {
        **summary.get(LISTS_KEY, {}),
        **summary.get(OBJECTS_KEY, {}),
        **summary.get(FEATURES_KEY, {}),
        **summary.get(LABELLED_KEY, {}),
    }


def build(values: Mapping[str, Any], depth: int, *, nullable: bool) -> object:
    """Rebuild objects nested ``depth`` levels deep from their keys."""
    if depth == 0:
        item = {key: v for key, v in values.items() if v is not None}
        return item or None if nullable else item
    lists = [v for v in values.values() if v is not None]
    if not lists:
        return None
    return [
        build(
            {key: v[index] if v else None for key, v in values.items()},
            depth - 1,
            nullable=nullable,
        )
        for index in range(len(lists[0]))
    ]
