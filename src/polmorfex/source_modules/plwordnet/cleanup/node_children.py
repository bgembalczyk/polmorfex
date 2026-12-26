"""Relations and examples of the senses or synsets by row."""

from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    _iter_keyed_examples,
    _read_columns,
    load_relation_types,
    with_inverses,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

    from polmorfex.source_modules.plwordnet.cleanup.relation_type import (
        RelationType,
    )


class _NodeChildren:
    """The relations and examples of the senses or synsets by row.

    The relations of the table are in memory, because a relation also
    gives the inverse relation of its target. Examples are streamed.
    """

    def __init__(
        self,
        paths: Mapping[str, Path],
        meta: Mapping[str, Any],
        tables: tuple[str, tuple[str, ...], tuple[str, ...]],
        ids: list[str],
    ) -> None:
        """Load the relations of the nodes with full ``ids``."""
        self._tag, rel_columns, ex_columns = tables
        self._types: dict[str, RelationType] = {}
        self._relations: dict[int, list[tuple[str, str, str]]] = {}
        self._examples: Iterator[tuple[int, list[str]]] = iter(())
        if path := paths.get("relation_types_file"):
            self._types = load_relation_types(
                path,
                meta["relation_types_file"].get(DROPPED_COLUMNS_KEY, {}),
            )
        if path := paths.get("relations_file"):
            # ``relation_row`` is the row of the type of the relation.
            keys = list(self._types)
            self._relations = with_inverses(
                (
                    (int(row), keys[int(relation) - 1], int(target))
                    for row, relation, target in _read_columns(
                        path, rel_columns
                    )
                ),
                self._types,
                ids,
            )
        if path := paths.get("examples_file"):
            self._examples = _iter_keyed_examples(path, ex_columns)
        self._ex_head = next(self._examples, None)

    def take(self, row_num: int) -> list[dict[str, object]]:
        """Return the child nodes of ``row_num``; rows only grow."""
        children: list[dict[str, object]] = [
            {
                "tag": self._tag,
                "attributes": {
                    "target": target,
                    **self._types[relation].attributes(),
                },
            }
            for target, _, relation in self._relations.pop(row_num, ())
        ]
        if self._ex_head is not None and self._ex_head[0] == row_num:
            children.extend(
                {"tag": "Example", "text": text} for text in self._ex_head[1]
            )
            self._ex_head = next(self._examples, None)
        return children
