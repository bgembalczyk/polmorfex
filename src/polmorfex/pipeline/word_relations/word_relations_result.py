"""The result of a completed word-relations build."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.io import TableInfo
    from polmorfex.pipeline.relation_tables.written_relation_tables import (
        WrittenRelationTables,
    )
    from polmorfex.pipeline.word_relations.run_summary import RunSummary


@dataclass(frozen=True, slots=True)
class WordRelationsResult:
    """Summary of a completed word-relations build."""

    inflections: TableInfo
    proper_name_inflections: TableInfo
    identity_forms: TableInfo
    derivations: TableInfo
    ambiguous: TableInfo
    linguistic_morphemes: TableInfo
    linguistic_pos: TableInfo
    linguistic_multi_lemma: TableInfo
    deferred_proper_names: TableInfo
    deferred_archaic: TableInfo
    deferred_dialect: TableInfo
    deferred_rare: TableInfo
    deferred_polimorf_conflicts: TableInfo
    summary_path: Path
    removed_by_rule: dict[str, int]
    relations: dict[str, object]
    elapsed_seconds: float
    workers: int

    @classmethod
    def from_run(
        cls,
        written: WrittenRelationTables,
        run: RunSummary,
    ) -> WordRelationsResult:
        """Collect table handles and the run summary into a result."""
        return cls(
            inflections=written.inflections[0],
            proper_name_inflections=written.proper_name_inflections[0],
            identity_forms=written.identity_forms[0],
            derivations=written.derivations[0],
            ambiguous=written.ambiguous[0],
            linguistic_morphemes=written.linguistic_morphemes[0],
            linguistic_pos=written.linguistic_pos[0],
            linguistic_multi_lemma=written.linguistic_multi_lemma[0],
            deferred_proper_names=written.deferred_proper_names[0],
            deferred_archaic=written.deferred_archaic[0],
            deferred_dialect=written.deferred_dialect[0],
            deferred_rare=written.deferred_rare[0],
            deferred_polimorf_conflicts=written.deferred_polimorf_conflicts[0],
            summary_path=run.summary_path,
            removed_by_rule=run.removed_by_rule,
            relations=run.relations,
            elapsed_seconds=run.elapsed_seconds,
            workers=run.workers,
        )
