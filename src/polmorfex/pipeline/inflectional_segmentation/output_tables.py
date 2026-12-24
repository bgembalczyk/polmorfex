"""The ``OutputTables`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import SampledTsvWriter, sample_path_of
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    PROPAGATED_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    TYPED_SEGMENTS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
)
from polmorfex.pipeline.inflectional_segmentation.constants import (
    ADV_COLUMNS,
    ALT_COLUMNS,
    INFL_COLUMNS,
    NON_ALPHA_COLUMNS,
    PROP_COLUMNS,
    UNINFLECTED_COLUMNS,
)
from polmorfex.pipeline.typed_segments import TypedSegmentsWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path


@dataclass(slots=True)
class OutputTables:
    """The output tables the stage writes."""

    segmentations: SampledTsvWriter
    proper_segmentations: SampledTsvWriter
    propagated: SampledTsvWriter
    adverbs: SampledTsvWriter
    uninflected: SampledTsvWriter
    non_alpha: SampledTsvWriter
    alternations: SampledTsvWriter
    typed_segments: TypedSegmentsWriter | None = None

    @classmethod
    def open(
        cls,
        stack: ExitStack,
        out: Path,
        public_sources: int,
    ) -> OutputTables:
        """Open the output tables of the stage in ``stack``."""

        def table(
            name: str, columns: list[str], subdir: str = ""
        ) -> SampledTsvWriter:
            """Open a sampled TSV writer for one output table."""
            directory = out / subdir
            return SampledTsvWriter(
                stack,
                (directory / name, sample_path_of(directory / name)),
                columns,
                public_sources=public_sources,
            )

        typed_writer = TypedSegmentsWriter(out / TYPED_SEGMENTS_FILENAME)
        stack.callback(typed_writer.close)
        return cls(
            segmentations=table(
                INFLECTION_SEGMENTATIONS_FILENAME, INFL_COLUMNS
            ),
            proper_segmentations=table(
                PROPER_INFLECTION_SEGMENTATIONS_FILENAME, INFL_COLUMNS
            ),
            propagated=table(PROPAGATED_SEGMENTATIONS_FILENAME, PROP_COLUMNS),
            adverbs=table(ADVERB_SEGMENTATIONS_FILENAME, ADV_COLUMNS),
            uninflected=table(UNINFLECTED_WORDS_FILENAME, UNINFLECTED_COLUMNS),
            non_alpha=table(
                "non_alphabetic_endings.tsv", NON_ALPHA_COLUMNS, "deferred"
            ),
            alternations=table("alternations.tsv", ALT_COLUMNS, "linguistic"),
            typed_segments=typed_writer,
        )

    def summary_tables(self, out: Path) -> dict[str, dict[str, object]]:
        """Return the active table summaries in ``SUMMARY`` order."""
        return {
            "inflection_segmentations": self.segmentations.summary(out),
            "proper_inflection_segmentations": (
                self.proper_segmentations.summary(out)
            ),
            "propagated_segmentations": self.propagated.summary(out),
            "adverb_segmentations": self.adverbs.summary(out),
            "uninflected_words": self.uninflected.summary(out),
        }

    def summary_deferred(self, out: Path) -> dict[str, dict[str, object]]:
        """Return the deferred queue summary for ``SUMMARY.yaml``."""
        return {"non_alphabetic_endings": self.non_alpha.summary(out)}

    def summary_linguistic(self, out: Path) -> dict[str, dict[str, object]]:
        """Return the linguistic table summary for ``SUMMARY.yaml``."""
        return {"alternations": self.alternations.summary(out)}
