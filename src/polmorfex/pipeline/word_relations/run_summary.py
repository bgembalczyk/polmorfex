"""The run summary of the ``word_relations`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.relations import Relations


@dataclass(frozen=True, slots=True)
class RunSummary:
    """What a run of the stage reports apart from its tables."""

    summary_path: Path
    removed_by_rule: dict[str, int]
    relations: dict[str, object]
    elapsed_seconds: float
    workers: int

    @classmethod
    def from_run(
        cls,
        summary_path: Path,
        removed_by_rule: dict[str, int],
        relations: Relations,
        elapsed_seconds: float,
        workers: int,
    ) -> RunSummary:
        """Assemble the summary from the results of a stage run."""
        return cls(
            summary_path=summary_path,
            removed_by_rule=removed_by_rule,
            relations=relations.stats,
            elapsed_seconds=elapsed_seconds,
            workers=workers,
        )
