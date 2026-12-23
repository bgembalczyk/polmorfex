"""The ``SortedOutputs`` class."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import TsvSampling, write_tsv_summary
from polmorfex.core.paths import NO_CUT_FILENAME
from polmorfex.pipeline.derivational_segmentation.constants import (
    AMBIGUOUS_CUT_COLUMNS,
    COLUMNS,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(slots=True)
class SortedOutputs:
    """Rows collected while sorting words into the outputs."""

    several: list[str] = field(default_factory=list)
    uncut: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    ambiguous_reasons: Counter[str] = field(default_factory=Counter)

    def write_several(
        self, out: Path, sampling: TsvSampling
    ) -> dict[str, object]:
        """Write ``deferred/several_cuts.tsv``; return its summary."""
        return write_tsv_summary(
            out,
            out / "deferred" / "several_cuts.tsv",
            COLUMNS,
            self.several,
            sampling,
        )

    def write_ambiguous(
        self, out: Path, sampling: TsvSampling
    ) -> dict[str, object]:
        """Write ``linguistic/ambiguous_cuts.tsv`` and its summary."""
        return write_tsv_summary(
            out,
            out / "linguistic" / "ambiguous_cuts.tsv",
            AMBIGUOUS_CUT_COLUMNS,
            self.ambiguous,
            sampling,
        )

    def write_uncut(
        self, out: Path, sampling: TsvSampling
    ) -> dict[str, object]:
        """Write ``no_cut.tsv`` and return its summary."""
        return write_tsv_summary(
            out,
            out / NO_CUT_FILENAME,
            ["word", "sources"],
            self.uncut,
            sampling,
        )
