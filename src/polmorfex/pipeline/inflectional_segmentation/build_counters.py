"""The ``BuildCounters`` class."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import TsvSampling, write_count_table
from polmorfex.core.paths import PREFIXES_FILENAME, STEMS_FILENAME

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.inflectional_segmentation.dataclasses import (
        InflectionalSegmentationOptions,
    )
    from polmorfex.pipeline.inflectional_segmentation.output_tables import (
        OutputTables,
    )


@dataclass(slots=True)
class BuildCounters:
    """Counters of the inflectional segmentation build."""

    citation: int = 0
    prefixed: int = 0
    separated: int = 0
    clitic_rows: int = 0
    zero_ending: int = 0
    linguistic: Counter[str] = field(default_factory=Counter)
    prefixes: Counter[str] = field(default_factory=Counter)
    separators: Counter[str] = field(default_factory=Counter)
    clitics: Counter[str] = field(default_factory=Counter)
    stems: Counter[str] = field(default_factory=Counter)
    endings: Counter[str] = field(default_factory=Counter)
    removed_urls: list[str] = field(default_factory=list)
    morph_sources: defaultdict[str, dict[str, int]] = field(
        default_factory=lambda: defaultdict(dict)
    )

    def record_morph(self, name: str, morph: str, sources: int) -> None:
        """Count ``morph`` under ``name`` and merge its ``sources``."""
        counts: Counter[str] = getattr(self, name)
        counts[morph] += 1
        masks = self.morph_sources[name]
        masks[morph] = masks.get(morph, 0) | sources

    def record_clean_counters(
        self,
        pair: Pair,
        parts: tuple[str, str, str, str, tuple[str, ...]],
        sources: int,
    ) -> None:
        """Count the parts of a cleanly segmented pair."""
        word, lemma = pair
        prefix, stem, separator, ending, clitics = parts
        if word == lemma:
            self.citation += 1
        if prefix:
            self.prefixed += 1
            self.record_morph("prefixes", prefix, sources)
        if separator:
            self.separated += 1
            self.separators[separator] += 1
        if clitics:
            self.clitic_rows += 1
            for clitic in clitics:
                self.record_morph("clitics", clitic, sources)
        if not ending:
            self.zero_ending += 1
        self.record_morph("stems", stem, sources)
        self.record_morph("endings", ending, sources)

    def write_count_tables(
        self,
        out: Path,
        public_sources: int,
        opts: InflectionalSegmentationOptions,
    ) -> dict[str, dict[str, object]]:
        """Write the prefix, clitic, ending, and stem count tables."""
        sampling = TsvSampling(public_sources, opts.uninflected_sample_modulus)
        tables = (
            (
                PREFIXES_FILENAME,
                "prefixes",
                self.prefixes,
                self.morph_sources["prefixes"],
            ),
            (
                "clitics.tsv",
                "clitics",
                self.clitics,
                self.morph_sources["clitics"],
            ),
            (
                "endings.tsv",
                "endings",
                self.endings,
                self.morph_sources["endings"],
            ),
            (
                STEMS_FILENAME,
                "stems",
                self.stems,
                self.morph_sources["stems"],
            ),
        )
        summaries: dict[str, dict[str, object]] = {}
        for filename, key, counts, sources in tables:
            summaries[key] = write_count_table(
                out, out / filename, counts, sources, sampling
            )
        return summaries

    def stats_summary(self, tables: OutputTables) -> dict[str, object]:
        """Return the 14-entry ``stats`` section of the summary."""
        return {
            "clean_rows": tables.segmentations.rows,
            "proper_clean_rows": tables.proper_segmentations.rows,
            "citation_rows": self.citation,
            "prefixed_rows": self.prefixed,
            "separated_rows": self.separated,
            "separators": dict(sorted(self.separators.items())),
            "clitic_rows": self.clitic_rows,
            "clitics": dict(sorted(self.clitics.items())),
            "zero_ending_rows": self.zero_ending,
            "propagated_rows": tables.propagated.rows,
            "adverb_rows": tables.adverbs.rows,
            "uninflected_rows": tables.uninflected.rows,
            "unique_stems": len(self.stems),
            "unique_endings": len(self.endings),
        }

    def linguistic_reasons(self) -> dict[str, int]:
        """Return the sorted linguistic reason counts."""
        return dict(sorted(self.linguistic.items()))
