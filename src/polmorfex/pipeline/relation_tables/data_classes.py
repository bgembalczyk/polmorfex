"""Dataclasses of the ``relation_tables`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL

if TYPE_CHECKING:
    from polmorfex.core.io import TableInfo
    from polmorfex.core.morphology import Pair


@dataclass(frozen=True, slots=True)
class WrittenRelationTables:
    """Table handles and their ``SUMMARY.yaml`` sections."""

    inflections: tuple[TableInfo, dict[str, object]]
    proper_name_inflections: tuple[TableInfo, dict[str, object]]
    identity_forms: tuple[TableInfo, dict[str, object]]
    derivations: tuple[TableInfo, dict[str, object]]
    ambiguous: tuple[TableInfo, dict[str, object]]
    linguistic_morphemes: tuple[TableInfo, dict[str, object]]
    linguistic_pos: tuple[TableInfo, dict[str, object]]
    linguistic_multi_lemma: tuple[TableInfo, dict[str, object]]
    deferred_proper_names: tuple[TableInfo, dict[str, object]]
    deferred_archaic: tuple[TableInfo, dict[str, object]]
    deferred_dialect: tuple[TableInfo, dict[str, object]]
    deferred_rare: tuple[TableInfo, dict[str, object]]
    deferred_polimorf_conflicts: tuple[TableInfo, dict[str, object]]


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
