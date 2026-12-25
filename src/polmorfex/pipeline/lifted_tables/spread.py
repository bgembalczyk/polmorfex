"""Spread functions of the ``lifted_tables`` stage."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.io import json_text
from polmorfex.pipeline.lifted_tables.constants import (
    FEATURE_SEPARATOR,
    GROUP_SEPARATOR,
    LABEL_VALUES,
    SEPARATOR,
)
from polmorfex.pipeline.lifted_tables.functions import (
    part,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.lifted_tables.row import Row


def check_objects(
    value: object,
    allowed: set[str],
    depth: int,
    *,
    nullable: bool,
) -> None:
    """Refuse the objects of a list that the columns would not keep.

    The items of a list that is ``depth`` levels deep are lists, or
    ``null`` where an element has no such list. The objects at the
    bottom may be ``null`` if the list is ``nullable``.
    """
    if depth == 0:
        if value is None and nullable:
            return
        if (
            not isinstance(value, dict)
            or not value.keys() <= allowed
            or None in value.values()
        ):
            msg = f"JSON value has content outside the columns: {value!r}"
            raise ValueError(msg)
        return
    if not isinstance(value, list):
        msg = f"JSON value has content outside the columns: {value!r}"
        raise ValueError(msg)  # noqa: TRY004
    for item in value:
        if item is not None or depth == 1:
            check_objects(item, allowed, depth - 1, nullable=nullable)


def pick(value: object, key: str, depth: int) -> object:
    """Return the values of ``key`` in the objects of ``value``."""
    if depth == 0:
        return value.get(key) if isinstance(value, dict) else None
    if not isinstance(value, list):
        return None
    return [pick(item, key, depth - 1) for item in value]


def check_labelled(
    item: object, labels: tuple[str, ...], seen: set[str]
) -> None:
    """Refuse a labeled object that the columns would not keep."""
    if (
        not isinstance(item, dict)
        or not isinstance(item.get("label"), str)
        or item["label"] not in labels
        or item["label"] in seen
        or not item.keys() <= {"label", *LABEL_VALUES}
        or not item.keys() & set(LABEL_VALUES)
        or None in item.values()
    ):
        msg = f"JSON value has content outside the columns: {item!r}"
        raise ValueError(msg)


def spread_labelled(
    name: str,
    cell: str,
    labels: tuple[str, ...],
    skipped: tuple[str, ...],
    row: Row,
) -> None:
    """Spread the labeled objects of a column over its columns.

    The ``label.value`` pairs in ``skipped`` are accepted, not kept.
    """
    for label in labels:
        for value in LABEL_VALUES:
            if f"{label}{SEPARATOR}{value}" not in skipped:
                row[part(part(name, label), value)] = ""
    if not cell:
        return
    try:
        items = json.loads(cell)
    except json.JSONDecodeError:
        msg = f"JSON value has content outside the columns: {cell!r}"
        raise ValueError(msg) from None
    if not isinstance(items, list) or not items:
        msg = f"JSON value has content outside the columns: {items!r}"
        raise ValueError(msg)
    seen: set[str] = set()
    for item in items:
        check_labelled(item, labels, seen)
        seen.add(item["label"])
        for value in LABEL_VALUES:
            column = part(part(name, item["label"]), value)
            if value in item and column in row:
                row[column] = json_text(item[value])


def spread_features(
    name: str, cell: str, keys: tuple[str, ...], row: Row
) -> None:
    """Spread a feature string over the columns of its features."""
    try:
        text = json.loads(cell)
    except json.JSONDecodeError:
        msg = f"JSON value has content outside the columns: {cell!r}"
        raise ValueError(msg) from None
    if not isinstance(text, str):
        msg = f"JSON value has content outside the columns: {text!r}"
        raise ValueError(msg)  # noqa: TRY004
    groups = []
    for group in text.split(GROUP_SEPARATOR):
        found: dict[str, str] = {}
        for item in group.split(FEATURE_SEPARATOR) if group else []:
            key, equals, value = item.partition("=")
            last = max(map(keys.index, found), default=-1)
            if (
                not equals
                or not value
                or key not in keys
                or key in found
                or keys.index(key) < last
            ):
                msg = f"JSON value has content outside the columns: {text!r}"
                raise ValueError(msg)
            found[key] = value
        groups.append(found)
    for key in keys:
        row[part(name, key)] = json_text([group.get(key) for group in groups])


def spread_object(
    name: str,
    cell: str,
    keys: tuple[str, ...],
    skipped: tuple[str, ...],
    row: Row,
) -> None:
    """Spread the keys of one object column over its key columns."""
    try:
        item = json.loads(cell)
    except json.JSONDecodeError:
        msg = f"JSON value has content outside the columns: {cell!r}"
        raise ValueError(msg) from None
    if (
        not isinstance(item, dict)
        or not item.keys() <= {*keys, *skipped}
        or None in item.values()
    ):
        msg = f"JSON value has content outside the columns: {item!r}"
        raise ValueError(msg)
    for key in keys:
        row[part(name, key)] = json_text(item[key]) if key in item else ""
