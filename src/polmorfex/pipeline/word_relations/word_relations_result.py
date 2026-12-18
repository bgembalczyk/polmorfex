"""The ``WordRelationsResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.io import (
        TableInfo,
    )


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
