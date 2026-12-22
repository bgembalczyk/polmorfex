"""Dataclasses of the ``relation_tables`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL

if TYPE_CHECKING:
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_partition import PartitionedRelations
    from polmorfex.pipeline.types import WrittenTable
    from polmorfex.pipeline.word_relations import WordRelationsOptions


@dataclass(frozen=True, slots=True)
class WrittenRelationTables:
    """Table handles and their ``SUMMARY.yaml`` sections."""

    inflections: WrittenTable
    proper_name_inflections: WrittenTable
    identity_forms: WrittenTable
    derivations: WrittenTable
    ambiguous: WrittenTable
    linguistic_morphemes: WrittenTable
    linguistic_pos: WrittenTable
    linguistic_multi_lemma: WrittenTable
    deferred_proper_names: WrittenTable
    deferred_archaic: WrittenTable
    deferred_dialect: WrittenTable
    deferred_rare: WrittenTable
    deferred_polimorf_conflicts: WrittenTable

    @classmethod
    def write(
        cls,
        opts: WordRelationsOptions,
        part: PartitionedRelations,
        annotations: PairAnnotations,
        public_sources: int,
    ) -> WrittenRelationTables:
        """Write every table, deferred queue, and linguistic queue."""
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
        from polmorfex.pipeline.relation_tables.functions import (  # noqa: PLC0415
            write_active_tables,
            write_deferred_queues,
            write_linguistic_queues,
        )

        return cls(
            **write_linguistic_queues(opts, part, annotations, public_sources),
            **write_deferred_queues(opts, part, annotations, public_sources),
            **write_active_tables(opts, part, annotations, public_sources),
        )

    def active_tables_section(self) -> dict[str, object]:
        """Return the active tables section of ``SUMMARY.yaml``."""
        return {
            "inflections": self.inflections[1],
            "proper_name_inflections": self.proper_name_inflections[1],
            "identity_forms": self.identity_forms[1],
            "derivations": self.derivations[1],
            "ambiguous": self.ambiguous[1],
        }

    def deferred_queues_section(
        self, wfn_summary: dict[str, object]
    ) -> dict[str, object]:
        """Return the deferred section plus the extra WFN queue."""
        return {
            "rules": [
                self.deferred_proper_names[1],
                self.deferred_archaic[1],
                self.deferred_dialect[1],
                self.deferred_rare[1],
                self.deferred_polimorf_conflicts[1],
                wfn_summary,
            ],
        }

    def linguistic_queues_section(self) -> dict[str, object]:
        """Return the linguistic queues section of ``SUMMARY.yaml``."""
        return {
            "rules": [
                self.linguistic_morphemes[1],
                self.linguistic_pos[1],
                self.linguistic_multi_lemma[1],
            ],
        }


@dataclass(frozen=True, slots=True)
class PairAnnotations:
    """Per-pair NKJP1M token frequencies and grammatical tags."""

    nkjp_freq: dict[Pair, int]
    tags: dict[Pair, str]

    def cells_for(self, pair: Pair) -> tuple[str, str]:
        """Return the frequency and tag cells for ``pair``."""
        return (
            str(self.nkjp_freq.get(pair, 0)),
            self.tags.get(pair, EMPTY_CELL),
        )
