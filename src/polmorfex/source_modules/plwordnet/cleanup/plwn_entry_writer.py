"""Write normalized plWordNet lexical entry companion tables."""

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, NamedTuple

from polmorfex.core.io import escape, unescape
from polmorfex.pipeline.constants import NO_HIT
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLACEHOLDER_EXAMPLE_REASON,
    PLWN_ENTRIES_KEY,
    PLWN_ENTRY_COLUMNS,
    PLWN_ID_SUFFIXES,
    PLWN_SENSE_EX_COLUMNS,
    PLWN_SYNSET_PREFIX,
    PLWN_UNIT_PREFIX,
    REPEATED_EXAMPLE_REASON,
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
    from collections.abc import Iterable, Mapping
    from contextlib import ExitStack
    from typing import Any

    from polmorfex.pipeline.types import Hit
    from polmorfex.source_modules.plwordnet.cleanup.plwn_relation import (
        PlwnRelation,
    )


class PlwnSense(NamedTuple):
    """One sense of a learned plWordNet lexical entry."""

    sense_id: str
    synset_id: str
    relations: list[PlwnRelation]
    examples: list[str]


class PlwnEntry(NamedTuple):
    """A learned plWordNet lexical entry with its senses."""

    headword: str
    pos: str
    senses: list[PlwnSense]


@dataclass(slots=True)
class PlWordNetEntryWriter(PlWordNetWriterBase):
    """Write normalized plWordNet lexical entry companion tables."""

    ex_affected: int = 0
    duplicate_examples: int = 0
    repeated_examples: frozenset[str] = frozenset()
    ex_table: ClassVar[str] = "sense_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SENSE_EX_COLUMNS
    columns: ClassVar[tuple[str, ...]] = PLWN_ENTRY_COLUMNS
    summary_key: ClassVar[str] = PLWN_ENTRIES_KEY

    def written(self, row: Mapping[str, str]) -> tuple[dict[str, str], Hit]:
        """Return the listed cells of an entry."""
        (_, written_form, _), _ = extract_plwn_entry(row)
        return {"written_form": clean_text(unescape(written_form))}, NO_HIT

    def prepare_listed(
        self, rows: Iterable[Mapping[str, str]], /, *, listed: bool
    ) -> None:
        """Count the examples of ``rows`` and keep ``listed``."""
        self.state.listed = listed
        self._count_examples(rows)

    def _count_examples(self, rows: Iterable[Mapping[str, str]]) -> None:
        """Find the examples which more than one sense would have."""
        found: Counter[str] = Counter()
        for row in rows:
            for _, _, _, examples in extract_plwn_entry(row)[1]:
                found.update(
                    {
                        text
                        for text in map(clean_text, examples)
                        if not _is_placeholder_example(text)
                    }
                )
        self.repeated_examples = frozenset(
            text for text, number in found.items() if number > 1
        )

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
        seen: set[str] = set()
        kept: list[str] = []
        for text in texts:
            cleaned = clean_text(text)
            reason = ""
            if _is_placeholder_example(cleaned):
                reason = PLACEHOLDER_EXAMPLE_REASON
            elif cleaned in seen:
                self.duplicate_examples += 1
                continue
            else:
                seen.add(cleaned)
                if cleaned in self.repeated_examples:
                    reason = REPEATED_EXAMPLE_REASON
            if reason:
                self._defer(
                    stack,
                    "sense_examples",
                    (sense_id, escape(text), reason),
                    sampled=sampled,
                    key=key,
                )
            else:
                kept.append(cleaned)
        return kept

    def _learn(self, row: Mapping[str, str]) -> PlwnEntry:
        """Check the numbering and keep what the other tables need."""
        (position, written_form, pos), found = extract_plwn_entry(row)
        headword = clean_text(unescape(written_form))
        self.state.entries_seen += 1
        if int(position) != self.state.entries_seen:
            msg = f"Entry {position} is not in row {self.state.entries_seen}"
            raise ValueError(msg)
        senses = [PlwnSense(*item) for item in found]
        for sense in senses:
            self.state.all_senses[f"{PLWN_UNIT_PREFIX}{sense.sense_id}"] = (
                headword,
                unescape(pos),
                f"{PLWN_SYNSET_PREFIX}{sense.synset_id}",
            )
        return PlwnEntry(headword, pos, senses)

    def set_aside(self, row: Mapping[str, str]) -> None:
        """Take note of an entry which leaves the table."""
        for sense in self._learn(row).senses:
            self.state.senses.add_aside(f"{PLWN_UNIT_PREFIX}{sense.sense_id}")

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
        entry = self._learn(row)
        for sense in entry.senses:
            unit_id = f"{PLWN_UNIT_PREFIX}{sense.sense_id}"
            sense_row = self._add_node(
                self.state.senses,
                unit_id,
                sense.relations,
                sampling=(sampled, key),
            )
            self.state.links.append(
                (row_num, f"{PLWN_SYNSET_PREFIX}{sense.synset_id}")
            )
            if usable := self._usable_examples(
                stack, unit_id, sense.examples, sampled=sampled, key=key
            ):
                self.ex_affected += 1
                self._stream_examples(
                    stack, sense_row, usable, sampled=sampled, key=key
                )
        return escape(entry.headword), entry.pos

    def summary(self) -> dict[str, Any]:
        """Build ``plwordnet_entries`` SUMMARY metadata."""
        return {
            "unit_id_prefix": PLWN_UNIT_PREFIX,
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            "id_suffixes": dict(PLWN_ID_SUFFIXES),
            "removed_duplicate_examples": self.duplicate_examples,
            **self._examples_entry(self.ex_affected),
        }
