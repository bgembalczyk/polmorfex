"""The ``CompoundRows`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import TsvSampling, write_tsv_summary
from polmorfex.pipeline.constants import COMPOUND_COLUMNS

if TYPE_CHECKING:
    from polmorfex.pipeline.compound_detection.compound_paths import (
        CompoundPaths,
    )


@dataclass(frozen=True, slots=True)
class CompoundRows:
    """Compound rows found for the two interfix configurations."""

    compounds_o: list[str]
    compounds_other: list[str]

    def counts(self) -> dict[str, int]:
        """Count rows per group, keeping the table key order."""
        return {
            "o": len(self.compounds_o),
            "other": len(self.compounds_other),
        }

    def write_tables(
        self,
        paths: CompoundPaths,
        sampling: TsvSampling,
    ) -> dict[str, dict[str, object]]:
        """Write both compound tables; return their summaries."""
        columns = [*COMPOUND_COLUMNS, "sources"]
        return {
            "compounds_o": write_tsv_summary(
                paths.out,
                paths.compounds_o_path,
                columns,
                self.compounds_o,
                sampling,
            ),
            "compounds_other": write_tsv_summary(
                paths.out,
                paths.compounds_other_path,
                columns,
                self.compounds_other,
                sampling,
            ),
        }
