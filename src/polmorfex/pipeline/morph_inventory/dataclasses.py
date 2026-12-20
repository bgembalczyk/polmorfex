"""Dataclasses of the ``morph_inventory`` stage."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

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
    EXAMPLE_LIMIT,
)

if TYPE_CHECKING:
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
