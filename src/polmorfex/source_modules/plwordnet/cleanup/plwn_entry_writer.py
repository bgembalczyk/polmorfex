"""Write normalized plWordNet lexical entry companion tables."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from polmorfex.core.io import escape, unescape
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLACEHOLDER_EXAMPLE_REASON,
    PLWN_ENTRIES_KEY,
    PLWN_ENTRY_COLUMNS,
    PLWN_ID_SUFFIXES,
    PLWN_SENSE_EX_COLUMNS,
    PLWN_SYNSET_PREFIX,
    PLWN_UNIT_PREFIX,
)
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    _is_placeholder_example,
    clean_text,
    extract_plwn_entry,
)
from polmorfex.source_modules.plwordnet.cleanup.plwordnet_writer_base import (
    PlWordNetWriterBase,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from contextlib import ExitStack
    from typing import Any


@dataclass(slots=True)
class PlWordNetEntryWriter(PlWordNetWriterBase):
    """Write normalized plWordNet lexical entry companion tables."""

    ex_affected: int = 0
    duplicate_examples: int = 0
    ex_table: ClassVar[str] = "sense_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SENSE_EX_COLUMNS
    columns: ClassVar[tuple[str, ...]] = PLWN_ENTRY_COLUMNS
    summary_key: ClassVar[str] = PLWN_ENTRIES_KEY

    def _usable_examples(
        self,
        stack: ExitStack,
        sense_id: str,
        texts: list[str],
        *,
        sampled: bool,
        key: str,
    ) -> list[str]:
        """Return the clean examples of one sense, each one once."""
        kept: dict[str, None] = {}
        for text in texts:
            cleaned = clean_text(text)
            if _is_placeholder_example(cleaned):
                self._defer(
                    stack,
                    "sense_examples",
                    (sense_id, escape(text), PLACEHOLDER_EXAMPLE_REASON),
                    sampled=sampled,
                    key=key,
                )
            elif cleaned in kept:
                self.duplicate_examples += 1
            else:
                kept[cleaned] = None
        return list(kept)

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, str]:
        """Extract one entry and stream senses, relations, examples."""
        (position, written_form, pos), senses = extract_plwn_entry(row)
        headword = clean_text(unescape(written_form))
        self.state.entry_forms.append(headword)
        self.state.entry_pos.append(unescape(pos))
        if {int(position), len(self.state.entry_pos)} != {row_num}:
            msg = f"Entry {position} is not in row {len(self.state.entry_pos)}"
            raise ValueError(msg)
        for sense_id, synset_id, relations, examples in senses:
            unit_id = f"{PLWN_UNIT_PREFIX}{sense_id}"
            sense_row = self._add_node(
                self.state.senses,
                unit_id,
                relations,
                sampling=(sampled, key),
            )
            self.state.links.append(
                (row_num, f"{PLWN_SYNSET_PREFIX}{synset_id}")
            )
            if usable := self._usable_examples(
                stack, unit_id, examples, sampled=sampled, key=key
            ):
                self.ex_affected += 1
                self._stream_examples(
                    stack, sense_row, usable, sampled=sampled, key=key
                )
        return escape(headword), pos

    def summary(self) -> dict[str, Any]:
        """Build ``plwordnet_entries`` SUMMARY metadata."""
        return {
            "unit_id_prefix": PLWN_UNIT_PREFIX,
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            "id_suffixes": dict(PLWN_ID_SUFFIXES),
            "removed_duplicate_examples": self.duplicate_examples,
            **self._examples_entry(self.ex_affected),
        }
