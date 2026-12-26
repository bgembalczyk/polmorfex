"""The state the plWordNet cleanup shares between its tables."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.source_modules.plwordnet.cleanup.constants import (
    ANTONYM_ACROSS_POS_REASON,
    ANTONYM_IN_SYNSET_REASON,
    DEFERRED_ENDPOINT_REASON,
    MASCULINE,
    RELATION_WITH_IDENTIFIER_REASON,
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
    # The entry row and the full synset identifier of each sense row.
    links: list[tuple[int, str]] = field(default_factory=list)
    # The headword, part of speech and synset of each sense, also of
    # the entries which left.
    all_senses: dict[str, tuple[str, str, str]] = field(default_factory=dict)
    entries_seen: int = 0
    # The part of speech of each synset, also of those which left.
    synset_pos: dict[str, str] = field(default_factory=dict)
    # Whether the listed conditions apply.
    listed: bool = False

    def _wrong_sense_relation(
        self, source_id: str, relation: str, target_id: str
    ) -> str:
        """Return why a relation of two senses cannot be true, or ""."""
        source, source_pos, source_synset = self.all_senses[source_id]
        target, target_pos, target_synset = self.all_senses[target_id]
        if (
            relation == MASCULINE
            and source.endswith("a")
            and not target.endswith("a")
        ):
            return REVERSED_RELATION_REASON
        if relation.startswith("anto_"):
            if source_synset == target_synset:
                return ANTONYM_IN_SYNSET_REASON
            if source_pos != target_pos:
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
            source_id = names[row - 1]
            # ``without_inverses`` refuses an unknown target.
            reason = (
                self._wrong_sense_relation(source_id, relation, target)
                if target in self.all_senses
                else ""
            )
            if not reason:
                kept.append((row, relation, target))
                continue
            cells = _deferred_cells(
                self.types[relation], source_id, target, reason
            )
            nodes.deferred.append((row, cells))
        nodes.relations = kept

    def defer_listed_relations(self) -> None:
        """Move aside the relations which the lists take or leave open.

        Relations of a listed type go, and those whose target left with
        its record. Both directions of a pair go at once, so the
        relations which stay keep their inverses.
        """
        for nodes in (self.senses, self.synsets):
            names = list(nodes.rows)
            kept: list[tuple[int, str, str]] = []
            for row, relation, target in nodes.relations:
                kind = self.types[relation]
                if self.listed and kind.dc_identifier:
                    reason = RELATION_WITH_IDENTIFIER_REASON
                elif target in nodes.aside:
                    reason = DEFERRED_ENDPOINT_REASON
                else:
                    kept.append((row, relation, target))
                    continue
                cells = _deferred_cells(kind, names[row - 1], target, reason)
                nodes.deferred.append((row, cells))
            nodes.relations = kept


def _deferred_cells(
    kind: RelationType, source_id: str, target_id: str, reason: str
) -> tuple[str, ...]:
    """Return the deferred cells of a relation without a note."""
    relation = PlwnRelation(
        target_id,
        kind.rel_type,
        "",
        kind.dc_description,
        kind.dc_identifier,
        "",
        kind.dc_type,
    )
    return (source_id, *relation, reason)
