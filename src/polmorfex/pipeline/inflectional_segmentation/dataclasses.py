"""Dataclasses of the ``inflectional_segmentation`` stage."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    manifest_sha256,
    sample_path_of,
    write_count_table,
)
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONS_FILENAME,
    PREFIXES_FILENAME,
    PROPAGATED_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    STEMS_FILENAME,
    TYPED_SEGMENTS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
)
from polmorfex.pipeline.inflectional_segmentation.constants import (
    ADV_COLUMNS,
    ALT_COLUMNS,
    DEFAULT_ADVERB_MODULUS,
    DEFAULT_ALTERNATION_MODULUS,
    DEFAULT_MIN_ADVERB_STEM_LENGTH,
    DEFAULT_MIN_PREFIX_LEMMAS,
    DEFAULT_MIN_STEM_LENGTH,
    DEFAULT_NON_ALPHA_MODULUS,
    DEFAULT_PROPAGATED_MODULUS,
    DEFAULT_SEGMENTATION_MODULUS,
    DEFAULT_UNINFLECTED_MODULUS,
    INFL_COLUMNS,
    NON_ALPHA_COLUMNS,
    PROP_COLUMNS,
    UNINFLECTED_COLUMNS,
)
from polmorfex.pipeline.typed_segments import TypedSegmentsWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.morph_stats import TypedSpan
    from polmorfex.pipeline.types import VerbBuckets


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
        pair: tuple[str, str],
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


@dataclass(slots=True)
class InflectionInputs:
    """Inputs loaded from Stage 02 for the segmentation."""

    pairs: list[tuple[str, str, int]]
    tags_by_pair: dict[tuple[str, str], str]
    proper_pairs: list[tuple[str, str, int]]
    paradigms: dict[str, set[str]]
    proper_paradigms: dict[str, set[str]]
    active_words: set[str]
    identity_pos: dict[str, str]
    identity_sources: dict[tuple[str, ...], int]
    citation_pairs: list[tuple[str, str, int]]
    proper_citation_pairs: list[tuple[str, str, int]]
    pair_meta: dict[tuple[str, str], tuple[int, str]] = field(
        default_factory=dict
    )
    proper_pair_meta: dict[tuple[str, str], tuple[int, str]] = field(
        default_factory=dict
    )
    identity_rich: dict[str, tuple[int, str]] = field(default_factory=dict)

    @classmethod
    def load(
        cls,
        opts: InflectionalSegmentationOptions,
    ) -> InflectionInputs:
        """Load the Stage 02 inputs and build the citation pairs."""
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            group_paradigms,
            load_active_deriv_words,
            load_identity_forms,
            load_tagged_pairs_with_meta,
        )

        relations = opts.word_relations_dir
        pairs, tags_by_pair, pair_meta = load_tagged_pairs_with_meta(
            relations / INFLECTIONS_FILENAME
        )
        proper_pairs, _, proper_pair_meta = load_tagged_pairs_with_meta(
            relations / PROPER_NAME_INFLECTIONS_FILENAME,
            include_tags=False,
        )

        paradigms: defaultdict[str, set[str]] = defaultdict(set)
        active_words = load_active_deriv_words(relations)
        for word, lemma, _ in pairs:
            paradigms[lemma].add(word)
            active_words.add(word)
            active_words.add(lemma)
        proper_paradigms = group_paradigms(
            (w, lemma) for w, lemma, _ in proper_pairs
        )

        identity_pos, identity_sources, identity_rich = load_identity_forms(
            relations
        )
        citation_pairs = [
            (word, word, identity_sources.get((word,), 0))
            for word in sorted(identity_pos)
            if word in paradigms
        ]
        proper_citation_pairs = [
            (word, word, identity_sources.get((word,), 0))
            for word, pos in sorted(identity_pos.items())
            if pos == "proper"
            and word in proper_paradigms
            and word not in paradigms
        ]
        return cls(
            pairs=pairs,
            tags_by_pair=tags_by_pair,
            proper_pairs=proper_pairs,
            paradigms=paradigms,
            proper_paradigms=proper_paradigms,
            active_words=active_words,
            identity_pos=identity_pos,
            identity_sources=identity_sources,
            citation_pairs=citation_pairs,
            proper_citation_pairs=proper_citation_pairs,
            pair_meta=pair_meta,
            proper_pair_meta=proper_pair_meta,
            identity_rich=identity_rich,
        )

    def upstream_summary(self, infl_path: Path) -> dict[str, object]:
        """Return the ``upstream_stage`` section of the summary."""
        return {
            "stage": "02_word_relations",
            "file": str(infl_path),
            "inflection_rows": len(self.pairs),
            "proper_inflection_rows": len(self.proper_pairs),
            "citation_rows": len(self.citation_pairs),
            "proper_citation_rows": len(self.proper_citation_pairs),
            "sha256": manifest_sha256(infl_path),
        }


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


@dataclass(frozen=True, slots=True)
class InflectionRules:
    """Pure paradigm rules discovered for inflectional segmentation."""

    stems_by_lemma: dict[str, str]
    prefixes: tuple[str, ...] = ()
    cond_clitics: tuple[str, ...] = ()
    person_clitics: tuple[str, ...] = ()
    verb_buckets: VerbBuckets = field(default_factory=dict)
    base_cuts: dict[str, set[int]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PairClassification:
    """Pure classification result for one ``(word, lemma)`` pair."""

    kind: Literal[
        "segmented",
        "short_stem",
        "stem_alternation",
        "url",
        "non_alpha",
    ]
    prefix: str = ""
    stem: str = ""
    separator: str = ""
    ending: str = ""
    clitics: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class IdentityClassification:
    """Pure classification result for an uninflected identity form."""

    kind: Literal["adverb", "uninflected"]
    base_adj: str = ""
    prefix: str = ""
    stem: str = ""
    suffix: str = ""
    propagated: str = ""
    pos: str = ""


@dataclass(slots=True)
class ProcessingContext:
    """Lookup data and tables shared while processing pairs."""

    stems_by_lemma: dict[str, str]
    prefixes: tuple[str, ...]
    cond_clitics: tuple[str, ...]
    person_clitics: tuple[str, ...]
    verb_buckets: VerbBuckets
    base_cuts: dict[str, set[int]]
    tables: OutputTables
    counters: BuildCounters
    opts: InflectionalSegmentationOptions
    lemma_spans: dict[str, tuple[TypedSpan, ...]] = field(default_factory=dict)
    compounds: set[str] = field(default_factory=set)
    pair_meta: dict[tuple[str, str], tuple[int, str]] = field(
        default_factory=dict
    )
    identity_rich: dict[str, tuple[int, str]] = field(default_factory=dict)
    identity_pos: dict[str, str] = field(default_factory=dict)

    @classmethod
    def for_proper_names(
        cls,
        stems_by_lemma: dict[str, str],
        tables: OutputTables,
        counters: BuildCounters,
        opts: InflectionalSegmentationOptions,
    ) -> ProcessingContext:
        """Build a proper-name context without prefixes or clitics."""
        return cls(
            stems_by_lemma=stems_by_lemma,
            prefixes=(),
            cond_clitics=(),
            person_clitics=(),
            verb_buckets={},
            base_cuts={},
            tables=tables,
            counters=counters,
            opts=opts,
        )


@dataclass(frozen=True, slots=True)
class InflectionalSegmentationOptions:
    """Paths and thresholds for inflectional segmentation."""

    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: Path = DEFAULT_COMPOUNDS_DIR
    output_dir: Path = DEFAULT_INFLECTIONAL_SEG_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    min_prefix_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_clitic_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_stem_length: int = DEFAULT_MIN_STEM_LENGTH
    min_adverb_stem_length: int = DEFAULT_MIN_ADVERB_STEM_LENGTH
    segmentation_sample_modulus: int = DEFAULT_SEGMENTATION_MODULUS
    proper_sample_modulus: int = DEFAULT_SEGMENTATION_MODULUS
    propagated_sample_modulus: int = DEFAULT_PROPAGATED_MODULUS
    adverb_sample_modulus: int = DEFAULT_ADVERB_MODULUS
    uninflected_sample_modulus: int = DEFAULT_UNINFLECTED_MODULUS
    alternation_sample_modulus: int = DEFAULT_ALTERNATION_MODULUS
    non_alpha_sample_modulus: int = DEFAULT_NON_ALPHA_MODULUS


@dataclass(frozen=True, slots=True)
class InflectionalSegmentationResult:
    """Summary of a completed inflectional segmentation."""

    segmentations_path: Path
    proper_segmentations_path: Path
    propagated_path: Path
    adverbs_path: Path
    uninflected_path: Path
    alternations_path: Path
    non_alpha_path: Path
    removed_urls_path: Path
    summary_path: Path
    clean_rows: int
    proper_clean_rows: int
    citation_rows: int
    prefixed_rows: int
    separated_rows: int
    clitic_rows: int
    zero_ending_rows: int
    propagated_rows: int
    adverb_rows: int
    uninflected_rows: int
    non_alpha_rows: int
    removed_url_rows: int
    linguistic: dict[str, int]
    prefixes: dict[str, int]
    separators: dict[str, int]
    clitics: dict[str, int]
    unique_stems: int
    unique_endings: int
    elapsed_seconds: float
