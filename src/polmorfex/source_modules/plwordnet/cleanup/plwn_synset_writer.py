"""Write normalized plWordNet synset companion tables."""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar

from polmorfex.core.io import escape
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    MALFORMED_DEFINITION_REASON,
    PLWN_ID_SUFFIXES,
    PLWN_SYNSET_COLUMNS,
    PLWN_SYNSET_EX_COLUMNS,
    PLWN_SYNSET_PREFIX,
    PLWN_SYNSETS_KEY,
    SYNONYM_DEFINITION_REASON,
)
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    _is_malformed_definition,
    clean_text,
    extract_plwn_synset,
    shorten_id,
)
from polmorfex.source_modules.plwordnet.cleanup.plwordnet_writer_base import (
    PlWordNetWriterBase,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from contextlib import ExitStack
    from typing import Any


@dataclass(slots=True)
class PlWordNetSynsetWriter(PlWordNetWriterBase):
    """Write normalized plWordNet synset companion tables."""

    ex_rows: int = 0
    position_offset: int | None = None
    _headwords: defaultdict[str, set[str]] = field(
        default_factory=lambda: defaultdict(set)
    )
    ex_table: ClassVar[str] = "synset_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_EX_COLUMNS
    columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_COLUMNS
    summary_key: ClassVar[str] = PLWN_SYNSETS_KEY

    def _is_headword(self, synset_id: str, definition: str) -> bool:
        """Return whether a definition only repeats a headword."""
        if not self._headwords:
            forms = self.state.entry_forms
            if not forms:
                msg = "plWordNet synsets come before the lexical entries"
                raise ValueError(msg)
            for entry_row, linked in self.state.links:
                self._headwords[linked].add(forms[entry_row - 1].casefold())
        found = definition.removesuffix(".").casefold()
        return found in self._headwords.get(synset_id, ())

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, str, str]:
        """Extract one synset row and stream relations/examples."""
        flat, relations, examples = extract_plwn_synset(row)
        position, short_id, ili, pos, raw_definition = flat
        definition = clean_text(raw_definition)
        reason = ""
        if _is_malformed_definition(definition):
            reason = MALFORMED_DEFINITION_REASON
        elif definition and self._is_headword(row["id"], definition):
            reason = SYNONYM_DEFINITION_REASON
        if reason:
            self._defer(
                stack,
                "synset_definitions",
                (row["id"], escape(raw_definition), reason),
                sampled=sampled,
                key=key,
            )
            definition = ""
        found_row = self._add_node(
            self.state.synsets,
            row["id"],
            relations,
            sampling=(sampled, key),
        )
        offset = int(position) - row_num
        if self.position_offset is None:
            self.position_offset = offset
        if found_row != row_num or offset != self.position_offset:
            msg = f"Gap in the synset numbers before {row['id']!r}"
            raise ValueError(msg)
        self.state.synset_pos.append(pos)
        if examples:
            self.ex_rows += 1
            self._stream_examples(
                stack,
                row_num,
                [clean_text(text) for text in examples],
                sampled=sampled,
                key=key,
            )
        return (escape(shorten_id(short_id)), escape(ili), escape(definition))

    def summary(self) -> dict[str, Any]:
        """Build ``plwordnet_synsets`` SUMMARY metadata."""
        return {
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            "id_suffixes": dict(PLWN_ID_SUFFIXES),
            "position_offset": self.position_offset,
            **self._examples_entry(self.ex_rows),
        }
