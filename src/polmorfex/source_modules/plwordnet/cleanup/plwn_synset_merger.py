"""Merge normalized plWordNet synset companions into ``record``."""

from typing import TYPE_CHECKING

from polmorfex.core.io import json_text, unescape
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS_KEY
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_POS_COLUMNS,
    PLWN_SYNSET_EX_COLUMNS,
    PLWN_SYNSET_REL_COLUMNS,
    PLWN_SYNSETS_KEY,
)
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    _companion_paths,
    _read_columns,
    _read_ids,
    synset_parts_of_speech,
)
from polmorfex.source_modules.plwordnet.cleanup.node_children import (
    _NodeChildren,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path
    from typing import Any


class PlWordNetSynsetMerger:
    """Merge normalized plWordNet synset companions into ``record``."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load what other tables say of synsets; open the examples."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_SYNSETS_KEY)
        self._active = meta is not None
        if meta is None:
            return
        self._ids = _read_ids(table_path, "id", meta, "synset")
        paths = _companion_paths(table_path, summary, meta)
        exceptions = paths.get("pos_exceptions_file")
        self._pos = synset_parts_of_speech(
            (
                (int(entry_row), int(synset_row))
                for entry_row, synset_row in _read_columns(
                    paths["senses_file"], ("entry_row", "synset_row")
                )
                if synset_row
            ),
            [
                pos
                for (pos,) in _read_columns(
                    paths["lexical_entries_file"], ("part_of_speech",)
                )
            ],
            self._ids,
            {
                int(row): pos
                for row, pos in (
                    _read_columns(exceptions, PLWN_POS_COLUMNS)
                    if exceptions
                    else ()
                )
            },
        )
        self._children = _NodeChildren(
            paths,
            meta,
            (
                "SynsetRelation",
                PLWN_SYNSET_REL_COLUMNS,
                PLWN_SYNSET_EX_COLUMNS,
            ),
            self._ids,
        )

    @property
    def active(self) -> bool:
        """Return whether synset reconstruction is active."""
        return self._active

    @classmethod
    def native_columns(cls, summary: Mapping[str, Any]) -> list[str] | None:
        """Return the columns of a synset table, else ``None``."""
        if PLWN_SYNSETS_KEY not in summary:
            return None
        return [
            "id",
            "record",
            *summary.get(CONSTANT_COLUMNS_KEY, ()),
        ]

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild the cells of the synset in 1-based ``row_num``."""
        if not self._active:
            return
        ili = unescape(cells.pop("ili", ""))
        definition = unescape(cells.pop("definition", ""))
        cells["id"] = self._ids[row_num - 1]

        children = self._children.take(row_num)
        if definition:
            children.insert(0, {"tag": "Definition", "text": definition})
        node: dict[str, object] = {
            "attributes": {"ili": ili, "partOfSpeech": self._pos[row_num - 1]}
        }
        if children:
            node["children"] = children
        cells["record"] = json_text(node)
