"""Spread functions of the ``lifted_tables`` stage."""

import json

from polmorfex.pipeline.lifted_tables.constants import (
    FEATURE_SEPARATOR,
    GROUP_SEPARATOR,
    LABEL_VALUES,
    SEPARATOR,
)
from polmorfex.pipeline.lifted_tables.functions import json_text, part, refuse


def spread_list(
    name: str,
    cell: str,
    keys: tuple[str, ...],
    skipped: tuple[str, ...],
    row: dict[str, str],
) -> None:
    """Spread the objects of one list column over its key columns."""
    if not cell:
        row.update({part(name, key): "" for key in keys})
        return
    objects = json.loads(cell)
    if not isinstance(objects, list):
        refuse(objects)
    for item in objects:
        if (
            not isinstance(item, dict)
            or not item.keys() <= {*keys, *skipped}
            or None in item.values()
        ):
            refuse(item)
    for key in keys:
        row[part(name, key)] = json_text([item.get(key) for item in objects])


def check_labelled(
    item: object, labels: tuple[str, ...], seen: set[str]
) -> None:
    """Refuse a labelled object that the columns would not keep."""
    if (
        not isinstance(item, dict)
        or not isinstance(item.get("label"), str)
        or item["label"] not in labels
        or item["label"] in seen
        or not item.keys() <= {"label", *LABEL_VALUES}
        or not item.keys() & set(LABEL_VALUES)
        or None in item.values()
    ):
        refuse(item)


def spread_labelled(
    name: str,
    cell: str,
    labels: tuple[str, ...],
    skipped: tuple[str, ...],
    row: dict[str, str],
) -> None:
    """Spread the labelled objects of a column over its columns.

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
        refuse(cell)
    if not isinstance(items, list) or not items:
        refuse(items)
    seen: set[str] = set()
    for item in items:
        check_labelled(item, labels, seen)
        seen.add(item["label"])
        for value in LABEL_VALUES:
            column = part(part(name, item["label"]), value)
            if value in item and column in row:
                row[column] = json_text(item[value])


def spread_features(
    name: str, cell: str, keys: tuple[str, ...], row: dict[str, str]
) -> None:
    """Spread a feature string over the columns of its features."""
    try:
        text = json.loads(cell)
    except json.JSONDecodeError:
        refuse(cell)
    if not isinstance(text, str):
        refuse(text)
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
                refuse(text)
            found[key] = value
        groups.append(found)
    for key in keys:
        row[part(name, key)] = json_text([group.get(key) for group in groups])


def spread_object(
    name: str,
    cell: str,
    keys: tuple[str, ...],
    skipped: tuple[str, ...],
    row: dict[str, str],
) -> None:
    """Spread the keys of one object column over its key columns."""
    try:
        item = json.loads(cell)
    except json.JSONDecodeError:
        refuse(cell)
    if (
        not isinstance(item, dict)
        or not item.keys() <= {*keys, *skipped}
        or None in item.values()
    ):
        refuse(item)
    for key in keys:
        row[part(name, key)] = json_text(item[key]) if key in item else ""
