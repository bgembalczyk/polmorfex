"""The ``DeferredSummaries`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import TsvSampling, write_tsv_summary
from polmorfex.core.source_flags import SourceFlag, format_sources

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.derivational_segmentation.sorted_outputs import (
        SortedOutputs,
    )


@dataclass(frozen=True, slots=True)
class DeferredSummaries:
    """Summaries of the deferred and uncut output tables."""

    several: dict[str, object]
    ambiguous: dict[str, object]
    wfn_bases: dict[str, object]
    uncut: dict[str, object]

    @classmethod
    def write(
        cls,
        out: Path,
        sampling: TsvSampling,
        sorted_out: SortedOutputs,
        wfn_bases: list[str],
    ) -> DeferredSummaries:
        """Write deferred, uncut, and WFN tables; return summaries."""
        several = sorted_out.write_several(out, sampling)
        ambiguous = sorted_out.write_ambiguous(out, sampling)
        wfn_summary = write_tsv_summary(
            out,
            out / "deferred" / "wfn_only_bases.tsv",
            ["word", "sources"],
            (
                f"{word}\t{format_sources(SourceFlag.POLISH_WFN)}"
                for word in wfn_bases
            ),
            sampling,
        )
        uncut = sorted_out.write_uncut(out, sampling)
        return cls(
            several=several,
            ambiguous=ambiguous,
            wfn_bases=wfn_summary,
            uncut=uncut,
        )

    def summary_tables(self) -> dict[str, dict[str, object]]:
        """Return deferred table summaries in ``SUMMARY.yaml`` order."""
        return {
            "ambiguous_cuts": self.ambiguous,
            "several_cuts": self.several,
            "no_cut": self.uncut,
            "wfn_only_bases": self.wfn_bases,
        }
