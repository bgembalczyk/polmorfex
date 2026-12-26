"""The state the plWordNet cleanup shares between its tables."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.source_modules.plwordnet.cleanup.constants import (
    ANTONYM_ACROSS_POS_REASON,
    ANTONYM_IN_SYNSET_REASON,
    MASCULINE,
    REVERSED_RELATION_REASON,
)
from polmorfex.source_modules.plwordnet.cleanup.plwn_nodes import PlwnNodes
from polmorfex.source_modules.plwordnet.cleanup.plwn_relation import (
    PlwnRelation,
)

if TYPE_CHECKING:
    from polmorfex.source_modules.plwordnet.cleanup.relation_type import (
        RelationType,
    )


@dataclass(slots=True)
class PlwnState:
    """What the tables of plWordNet share until all rows are known."""

    types: dict[str, RelationType] = field(default_factory=dict)
    senses: PlwnNodes = field(default_factory=PlwnNodes)
    synsets: PlwnNodes = field(default_factory=PlwnNodes)
    # The entry row and the full synset identifier of each sense.
    links: list[tuple[int, str]] = field(default_factory=list)
    # The headword of each entry.
    entry_forms: list[str] = field(default_factory=list)
    # The part of speech of each entry and of each synset.
    entry_pos: list[str] = field(default_factory=list)
    synset_pos: list[str] = field(default_factory=list)

    def _wrong_sense_relation(
        self, row: int, relation: str, target_row: int
    ) -> str:
        """Return why a relation of two senses cannot be true, or ""."""
        entry_row, synset_id = self.links[row - 1]
        target_entry, target_synset = self.links[target_row - 1]
        if relation == MASCULINE:
            source = self.entry_forms[entry_row - 1]
            target = self.entry_forms[target_entry - 1]
            if source.endswith("a") and not target.endswith("a"):
                return REVERSED_RELATION_REASON
        if relation.startswith("anto_"):
            if synset_id == target_synset:
                return ANTONYM_IN_SYNSET_REASON
            if (
                self.entry_pos[entry_row - 1]
                != self.entry_pos[target_entry - 1]
            ):
                return ANTONYM_ACROSS_POS_REASON
        return ""

    def defer_wrong_sense_relations(self) -> None:
        """Move sense relations which cannot be true to ``deferred``.

        It needs the synsets and parts of speech of all senses.
        """
        nodes = self.senses
        names = list(nodes.rows)
        kept: list[tuple[int, str, str]] = []
        for row, relation, target in nodes.relations:
            # ``without_inverses`` refuses an unknown target.
            target_row = nodes.rows.get(target)
            reason = target_row and self._wrong_sense_relation(
                row, relation, target_row
            )
            if not reason:
                kept.append((row, relation, target))
                continue
            kind = self.types[relation]
            cells = PlwnRelation(
                target,
                kind.rel_type,
                "",
                kind.dc_description,
                kind.dc_identifier,
                "",
                kind.dc_type,
            )
            nodes.deferred.append((row, (names[row - 1], *cells, reason)))
        nodes.relations = kept
