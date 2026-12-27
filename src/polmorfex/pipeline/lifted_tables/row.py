"""The cells of one record of Stage 00b."""

import json
from itertools import groupby
from typing import TYPE_CHECKING, Any

from polmorfex.core.functions import split_tsv_line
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
from polmorfex.pipeline.lifted_tables.join import build
from polmorfex.pipeline.normalized_words.normalized import Normalized

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Iterable,
        Iterator,
        Mapping,
        Sequence,
    )
    from pathlib import Path

    from polmorfex.pipeline.normalized_words.types import RowAdapter
    from polmorfex.readers import Entry


class Row(dict[str, str]):
    """The cells of one record of Stage 00b, keyed by column name."""

    @classmethod
    def read(cls, path: Path) -> Iterator[Row]:
        """Yield the records of the Stage 00b TSV file at ``path``."""
        with path.open(encoding="utf-8") as handle:
            header = split_tsv_line(next(handle))
            yield from (
                cls(zip(header, split_tsv_line(line), strict=True))
                for line in handle
            )

    @staticmethod
    def records(rows: Iterable[Row]) -> Iterator[Row]:
        """Yield the first row of each source record."""
        for _, group in groupby(
            rows,
            key=lambda row: (
                row["source_file"],
                row["source_table"],
                row["source_row"],
            ),
        ):
            yield next(group)

    @classmethod
    def adapt(
        cls,
        rows: Iterable[Row],
        adapter: RowAdapter,
        *,
        once: bool = True,
        field: str | None = None,
    ) -> Iterator[Normalized]:
        """Apply ``adapter`` to ``rows``, keeping each source row."""
        for row in cls.records(rows) if once else rows:
            for entry in adapter(row):
                yield Normalized(
                    entry,
                    row
                    if field is None
                    else Row({**row, "source_field": field}),
                )

    def text(self, name: str) -> str:
        """Return the cell ``name``, undoing JSON escapes."""
        value = self.get(name, "")
        if "\\" in value:
            decoded: str = json.loads(f'"{value}"')
            return decoded
        return value

    def json_fields(self) -> dict[str, Any]:
        """Return the cells that hold JSON, decoded."""
        return {
            ("word" if key == "raw_word" else key): json.loads(value)
            for key, value in self.items()
            if key
            not in {
                "word",
                "source_file",
                "source_table",
                "source_row",
                "source_field",
                "dataset",
                "headword",
                "sense_position",
                "item",
            }
            and value
        }

    def tabular(
        self,
        columns: tuple[str, ...],
        parser: Callable[[Iterable[str]], Iterator[Entry]],
    ) -> Iterator[Entry]:
        """Parse the ``columns`` as one tab-separated line."""
        yield from parser(("\t".join(self.text(key) for key in columns),))

    def join_cells(
        self, names: Sequence[str], summary: Mapping[str, Any]
    ) -> Row:
        """Rebuild the lifted columns ``names`` from key columns."""
        return Row({name: self.join_column(name, summary) for name in names})

    def join_column(
        self,
        name: str,
        summary: Mapping[str, Any],
        *,
        nested: bool = False,
    ) -> str:
        """Rebuild the column ``name``, its lifted levels first.

        A ``nested`` object without any key is missing, so it is an
        empty cell (the object ``{}`` is not told apart from a missing
        one).
        """
        lists: Mapping[str, Sequence[str]] = summary.get(LISTS_KEY, {})
        objects: Mapping[str, Sequence[str]] = summary.get(OBJECTS_KEY, {})
        features: Mapping[str, Sequence[str]] = summary.get(FEATURES_KEY, {})
        labelled: Mapping[str, Sequence[str]] = summary.get(LABELLED_KEY, {})
        if name in labelled:
            return self.join_labelled(name, labelled[name])
        keys = lists.get(name) or objects.get(name) or features.get(name)
        if keys is None:
            return self[name]
        parts = Row(
            {
                column: self.join_column(column, summary, nested=True)
                for column in (part(name, key) for key in keys)
            }
        )
        if name in features:
            return parts.join_features(name, keys, nested=nested)
        if name in lists:
            return parts.join_list(
                name,
                keys,
                depth=summary.get(DEPTHS_KEY, {}).get(name, 1),
                nullable=name in summary.get(NULLABLE_KEY, ()),
            )
        text = parts.join_object(name, keys)
        if nested and text == "{}":
            return ""
        return escape(text) if name in summary.get(ESCAPED_KEY, ()) else text

    def join_labelled(self, name: str, labels: Sequence[str]) -> str:
        """Rebuild the labeled objects, in the order of the labels."""
        items = []
        for label in labels:
            item: dict[str, Any] = {"label": label}
            for value in LABEL_VALUES:
                # A column that is not kept is missing, as is its text.
                cell = self.get(part(part(name, label), value), "")
                if cell:
                    item[value] = json.loads(cell)
            if len(item) > 1:
                items.append(item)
        return json_text(items) if items else ""

    def join_features(
        self,
        name: str,
        keys: Sequence[str],
        *,
        nested: bool = False,
    ) -> str:
        """Rebuild a feature string from the lists of its features."""
        values: dict[str, Any] = {
            key: json.loads(self[part(name, key)] or "null") for key in keys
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

    def join_list(
        self,
        name: str,
        keys: Sequence[str],
        *,
        depth: int = 1,
        nullable: bool = False,
    ) -> str:
        """Rebuild a list of objects from the lists of its keys."""
        if not any(self[part(name, key)] for key in keys):
            return ""
        values: dict[str, Any] = {
            key: json.loads(self[part(name, key)] or "null") for key in keys
        }
        objects = build(values, depth, nullable=nullable)
        return "" if objects is None else json_text(objects)

    def join_object(self, name: str, keys: Sequence[str]) -> str:
        """Rebuild an object from the columns of its keys."""
        return json_text(
            {
                key: json.loads(self[part(name, key)])
                for key in keys
                if self[part(name, key)]
            }
        )

    @classmethod
    def join_unwrapped_objects(
        cls,
        cells: Mapping[str, str],
        objects: Mapping[str, Sequence[str]],
        list_columns: Mapping[str, Sequence[str]] | None = None,
    ) -> Row:
        """Rebuild unwrapped single-object columns from their keys.

        When all key columns are empty, an empty object ``"{}"`` is
        told apart from an absent parent list by checking sibling
        columns of the same lifted list in ``list_columns``.
        """
        if not objects:
            return cls(cells)
        updated = cls(cells)
        lists = list_columns or {}
        for name, keys in objects.items():
            text = updated.join_object(name, keys)
            if text == "{}":
                parent, sep, child = name.rpartition(SEPARATOR)
                siblings = lists.get(parent) if sep else None
                if siblings and not any(
                    updated.get(part(parent, key), "")
                    for key in siblings
                    if key != child
                ):
                    text = ""
            updated[name] = text
        return updated
