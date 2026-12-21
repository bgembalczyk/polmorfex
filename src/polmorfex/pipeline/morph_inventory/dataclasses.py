"""Dataclasses of the ``morph_inventory`` stage."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import read_columns, read_tsv_header
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import (
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_MORPH_INVENTORY_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)
from polmorfex.pipeline.morph_inventory.constants import (
    DEFAULT_STEM_SAMPLE_MODULUS,
    DEFAULT_WORD_SAMPLE_MODULUS,
    EMPTY_ID,
    EXAMPLE_LIMIT,
)
from polmorfex.pipeline.morph_stats import MorphPiece, clip_spans

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.morph_stats import (
        DerivationalSplits,
        DerivPosIndex,
        TypedSpan,
    )
    from polmorfex.pipeline.types import IdentityMeta


@dataclass(frozen=True, slots=True)
class InflSegRow:
    """One row of an inflectional segmentation table."""

    word: str
    lemma: str
    prefix: str
    stem: str
    separator: str
    ending: str
    clitics_col: str

    @classmethod
    def from_table(cls, path: Path) -> Iterator[InflSegRow]:
        """Yield the rows of an inflectional segmentation table.

        Older tables may lack the ``clitics`` column; their rows
        get an empty clitics field.
        """
        has_clitics = "clitics" in read_tsv_header(path)
        base_cols = (
            "word",
            "base_lemma",
            "prefix",
            "stem",
            "separator",
            "ending",
        )
        columns: tuple[str, ...] = (
            (*base_cols, "clitics") if has_clitics else base_cols
        )
        for row in read_columns(path, columns):
            yield cls(
                word=row[0],
                lemma=row[1],
                prefix=row[2],
                stem=row[3],
                separator=row[4],
                ending=row[5],
                clitics_col=row[6] if has_clitics else "",
            )

    def assemble_pieces(
        self,
        ctx: UpstreamContext,
        *,
        proper: bool,
    ) -> tuple[tuple[MorphPiece, ...], str]:
        """Build this row's morph pieces and the analysis source.

        Uses the ``clip_spans`` helper and the context's
        ``classify_propagated`` method. Keeps proper-name pieces
        and the propagated, clipped ranges.
        """
        pieces: list[MorphPiece] = []
        if self.prefix:
            pieces.append(
                MorphPiece(
                    morph=self.prefix, role="prefix", origin="inflectional"
                )
            )
        if proper:
            pieces.append(MorphPiece(morph=self.stem, role="stem"))
            analysis_source = "03d_proper_inflection"
        else:
            spans = ctx.lemma_spans.get(self.lemma)
            if spans is not None:
                clipped = clip_spans(self.stem, spans, propagated=True)
                analysis_source = ctx.classify_propagated(clipped, self.lemma)
                pieces.extend(clipped)
            else:
                pieces.append(MorphPiece(morph=self.stem, role="stem"))
                analysis_source = "03d_inflection"
        if self.separator:
            pieces.append(MorphPiece(morph=self.separator, role="separator"))
        if self.ending:
            pieces.append(MorphPiece(morph=self.ending, role="ending"))
        if self.clitics_col:
            pieces.extend(
                MorphPiece(morph=clitic, role="clitic")
                for clitic in self.clitics_col.split(MORPH_SEPARATOR)
                if clitic
            )
        return tuple(pieces), analysis_source


@dataclass(frozen=True, slots=True)
class MorphInventoryOptions:
    """Paths and sampling parameters for the morph inventory."""

    base_lemmas_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: Path = DEFAULT_COMPOUNDS_DIR
    inflections_seg_dir: Path = DEFAULT_INFLECTIONAL_SEG_DIR
    output_dir: Path = DEFAULT_MORPH_INVENTORY_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    # Stage 00c, where the manual boundaries are; ``None`` skips them.
    parsed_sources_dir: Path | None = None
    word_sample_modulus: int = DEFAULT_WORD_SAMPLE_MODULUS
    stem_sample_modulus: int = DEFAULT_STEM_SAMPLE_MODULUS


@dataclass(frozen=True, slots=True)
class MorphInventoryResult:
    """Summary of a completed morph inventory build."""

    word_morphs_path: Path
    prefixes_path: Path
    suffixes_path: Path
    interfixes_path: Path
    separators_path: Path
    clitics_path: Path
    endings_path: Path
    stems_path: Path
    morph_roles_path: Path
    summary_path: Path
    word_rows: int
    unique_words: int
    dual_analysis_words: int
    prefixes: int
    suffixes: int
    interfixes: int
    separators: int
    clitics: int
    endings: int
    stems: int
    multi_role_morphs: int
    elapsed_seconds: float


@dataclass(slots=True)
class StreamAudit:
    """Count the inputs of Stage 04 that do not fit together."""

    counts: Counter[str] = field(default_factory=Counter)
    examples: dict[str, list[str]] = field(default_factory=dict)

    def note(self, kind: str, example: str) -> None:
        """Count a case of ``kind``; keep the first few examples."""
        self.counts[kind] += 1
        found = self.examples.setdefault(kind, [])
        if len(found) < EXAMPLE_LIMIT:
            found.append(example)

    def summary(self) -> dict[str, object]:
        """Describe what was counted, for the stage summary."""
        return {
            kind: {"count": count, "examples": self.examples[kind]}
            for kind, count in sorted(self.counts.items())
        }


@dataclass(slots=True)
class UpstreamContext:
    """Data from the earlier stages that the inventory looks up."""

    base_lemma_masks: dict[str, int]
    identity_meta: dict[str, IdentityMeta]
    deriv_sources: dict[str, int]
    deriv_pos: DerivPosIndex
    word_target_pos: dict[str, str]
    deriv_splits: DerivationalSplits
    no_cut_words: set[str]
    compounds: dict[str, tuple[str, str, str]]
    lemma_spans: dict[str, tuple[TypedSpan, ...]]
    # Sources of the cut (or the lack of one) of each segmented word.
    cut_masks: dict[str, int] = field(default_factory=dict)
    audit: StreamAudit = field(default_factory=StreamAudit)

    @classmethod
    def load(cls, opts: MorphInventoryOptions) -> UpstreamContext:
        """Load what the inventory needs from the earlier stages."""
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
        from polmorfex.pipeline.morph_inventory.functions import (  # noqa: PLC0415
            load_base_lemma_masks,
            load_deriv_meta,
            load_derivations_compounds_and_masks,
            load_identity_meta,
        )

        audit = StreamAudit()
        base_lemma_masks = load_base_lemma_masks(opts.base_lemmas_dir, audit)
        identity_meta = load_identity_meta(opts.word_relations_dir, audit)
        deriv_sources, deriv_pos, word_target_pos = load_deriv_meta(
            opts.word_relations_dir
        )
        (
            deriv_splits,
            no_cut_words,
            compounds,
            lemma_spans,
            cut_masks,
        ) = load_derivations_compounds_and_masks(
            opts.derivations_seg_dir, opts.compounds_dir, audit
        )
        return cls(
            base_lemma_masks=base_lemma_masks,
            identity_meta=identity_meta,
            deriv_sources=deriv_sources,
            deriv_pos=deriv_pos,
            word_target_pos=word_target_pos,
            deriv_splits=deriv_splits,
            no_cut_words=no_cut_words,
            compounds=compounds,
            lemma_spans=lemma_spans,
            cut_masks=cut_masks,
            audit=audit,
        )

    def lookup_pos(self, word: str, base_lemma: str) -> str:
        """Return the part of speech of ``base_lemma``."""
        target = word if word == base_lemma else base_lemma
        id_pos = self.identity_meta.get(target, EMPTY_ID)[1]
        return id_pos or self.word_target_pos.get(target, "")

    def classify_propagated(
        self, clipped: list[MorphPiece], lemma: str
    ) -> str:
        """Return the analysis source of a propagated inflection."""
        if len(clipped) <= 1:
            return "03d_inflection"
        if lemma in self.compounds and any(
            piece.role == "interfix" for piece in clipped
        ):
            return "03d_propagated_compound"
        has_prefix = any(piece.role == "prefix" for piece in clipped)
        has_suffix = any(piece.role == "suffix" for piece in clipped)
        if has_prefix and has_suffix:
            return "03d_propagated_prefix_suffix"
        if has_prefix:
            return "03d_propagated_prefix"
        return "03d_propagated_suffix"

    def check_lemma(self, row: InflSegRow, *, proper: bool) -> None:
        """Count the rows of lemmas that Stage 03a does not list."""
        if not proper and row.lemma not in self.base_lemma_masks:
            self.audit.note("lemma_not_in_base_lemmas", row.lemma)
        if row.word == row.lemma and row.word not in self.identity_meta:
            self.audit.note("missing_identity_form", row.word)
