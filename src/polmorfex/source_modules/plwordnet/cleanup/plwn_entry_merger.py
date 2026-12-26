"""Merge normalized plWordNet senses and children into entries."""

from collections import defaultdict
from typing import TYPE_CHECKING

from polmorfex.core.io import json_text
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS_KEY,
    DERIVED_TEMPLATE_COLUMNS_KEY,
)
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_ENTRIES_KEY,
    PLWN_SENSE_EX_COLUMNS,
    PLWN_SENSE_REL_COLUMNS,
)
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    _companion_paths,
    _read_columns,
    _read_ids,
)
from polmorfex.source_modules.plwordnet.cleanup.node_children import (
    _NodeChildren,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path
    from typing import Any


class PlWordNetEntryMerger:
    """Merge normalized plWordNet senses and children into entries."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load the senses and their relations; open the examples."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_ENTRIES_KEY)
        self._active = meta is not None
        # The sense row and the attributes of each sense of an entry.
        self._senses: defaultdict[int, list[tuple[int, dict[str, str]]]] = (
            defaultdict(list)
        )
        if meta is None:
            return
        paths = _companion_paths(table_path, summary, meta)
        ids: list[str] = []
        if path := paths.get("senses_file"):
            ids = _read_ids(path, "sense_id", meta, "unit")
            synsets = _read_ids(paths["synsets_file"], "id", meta, "synset")
            links = _read_columns(path, ("entry_row", "synset_row"))
            for row, (entry_row, synset_row) in enumerate(links, start=1):
                attributes = {
                    "id": ids[row - 1],
                    "synset": synsets[int(synset_row) - 1],
                }
                self._senses[int(entry_row)].append((row, attributes))
        self._children = _NodeChildren(
            paths,
            ("SenseRelation", PLWN_SENSE_REL_COLUMNS, PLWN_SENSE_EX_COLUMNS),
            ids,
        )

    @property
    def active(self) -> bool:
        """Return whether entry reconstruction is active."""
        return self._active

    @classmethod
    def native_columns(cls, summary: Mapping[str, Any]) -> list[str] | None:
        """Return the columns of an entry table, else ``None``."""
        if PLWN_ENTRIES_KEY not in summary:
            return None
        return [
            "position",
            "written_form",
            "part_of_speech",
            *summary.get(DERIVED_TEMPLATE_COLUMNS_KEY, ()),
            "record",
            *summary.get(CONSTANT_COLUMNS_KEY, ()),
        ]

    def number_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Set ``position``, from which the ``id`` of an entry comes."""
        if self._active:
            cells["position"] = str(row_num)

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild ``record`` JSON for 1-based entry ``row_num``."""
        if not self._active:
            return
        nodes: list[dict[str, object]] = [{"tag": "Lemma"}]
        for sense_row, attributes in self._senses.pop(row_num, ()):
            node: dict[str, object] = {
                "tag": "Sense",
                "attributes": attributes,
            }
            if children := self._children.take(sense_row):
                node["children"] = children
            nodes.append(node)
        cells["record"] = json_text({"children": nodes})
