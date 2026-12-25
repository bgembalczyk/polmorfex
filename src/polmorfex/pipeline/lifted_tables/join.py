"""Join functions of the ``lifted_tables`` stage."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import escape, json_text
from polmorfex.pipeline.lifted_tables.constants import (
    DEPTHS_KEY,
    ESCAPED_KEY,
    FEATURE_SEPARATOR,
    FEATURES_KEY,
    GROUP_SEPARATOR,
    LABEL_VALUES,
    LABELLED_KEY,
    LISTS_KEY,
    NULLABLE_KEY,
    OBJECTS_KEY,
    SEPARATOR,
)
from polmorfex.pipeline.lifted_tables.functions import part

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from polmorfex.pipeline.lifted_tables.row import Row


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


def join_cells(
    cells: Mapping[str, str],
    names: Sequence[str],
    summary: Mapping[str, Any],
) -> Row:
    """Rebuild the lifted columns ``names`` from their key columns."""
    return {name: join_column(cells, name, summary) for name in names}


def join_column(
    cells: Mapping[str, str],
    name: str,
    summary: Mapping[str, Any],
    *,
    nested: bool = False,
) -> str:
    """Rebuild the column ``name``, its lifted levels first.

    A ``nested`` object without any key is missing, so it is an empty
    cell (the object ``{}`` is not told apart from a missing one).
    """
    lists: Mapping[str, Sequence[str]] = summary.get(LISTS_KEY, {})
    objects: Mapping[str, Sequence[str]] = summary.get(OBJECTS_KEY, {})
    features: Mapping[str, Sequence[str]] = summary.get(FEATURES_KEY, {})
    labelled: Mapping[str, Sequence[str]] = summary.get(LABELLED_KEY, {})
    if name in labelled:
        return join_labelled(cells, name, labelled[name])
    keys = lists.get(name) or objects.get(name) or features.get(name)
    if keys is None:
        return cells[name]
    parts = {
        column: join_column(cells, column, summary, nested=True)
        for column in (part(name, key) for key in keys)
    }
    if name in features:
        return join_features(parts, name, keys, nested=nested)
    if name in lists:
        return join_list(
            parts,
            name,
            keys,
            depth=summary.get(DEPTHS_KEY, {}).get(name, 1),
            nullable=name in summary.get(NULLABLE_KEY, ()),
        )
    text = join_object(parts, name, keys)
    if nested and text == "{}":
        return ""
    return escape(text) if name in summary.get(ESCAPED_KEY, ()) else text


def join_labelled(
    cells: Mapping[str, str], name: str, labels: Sequence[str]
) -> str:
    """Rebuild the labeled objects, in the order of the labels."""
    items = []
    for label in labels:
        item: dict[str, Any] = {"label": label}
        for value in LABEL_VALUES:
            # A column that is not kept is missing, as is its text.
            cell = cells.get(part(part(name, label), value), "")
            if cell:
                item[value] = json.loads(cell)
        if len(item) > 1:
            items.append(item)
    return json_text(items) if items else ""


def join_features(
    cells: Mapping[str, str],
    name: str,
    keys: Sequence[str],
    *,
    nested: bool = False,
) -> str:
    """Rebuild a feature string from the lists of its features."""
    values: dict[str, Any] = {
        key: json.loads(cells[part(name, key)] or "null") for key in keys
    }
    if all(items is None for items in values.values()):
        return "" if nested else json_text("")
    count = len(next(v for v in values.values() if v is not None))
    return json_text(
        GROUP_SEPARATOR.join(
            FEATURE_SEPARATOR.join(
                f"{key}={items[index]}"
                for key, items in values.items()
                if items[index] is not None
            )
            for index in range(count)
        )
    )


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


def join_list(
    cells: Mapping[str, str],
    name: str,
    keys: Sequence[str],
    *,
    depth: int = 1,
    nullable: bool = False,
) -> str:
    """Rebuild a list of objects from the lists of its keys."""
    if not any(cells[part(name, key)] for key in keys):
        return ""
    values: dict[str, Any] = {
        key: json.loads(cells[part(name, key)] or "null") for key in keys
    }
    objects = build(values, depth, nullable=nullable)
    return "" if objects is None else json_text(objects)


def join_object(
    cells: Mapping[str, str], name: str, keys: Sequence[str]
) -> str:
    """Rebuild an object from the columns of its keys."""
    return json_text(
        {
            key: json.loads(cells[part(name, key)])
            for key in keys
            if cells[part(name, key)]
        }
    )
