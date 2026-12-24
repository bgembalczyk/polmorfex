"""Dataclasses of the ``inflectional_segmentation`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)
from polmorfex.pipeline.inflectional_segmentation.constants import (
    DEFAULT_MIN_ADVERB_STEM_LENGTH,
    DEFAULT_MIN_PREFIX_LEMMAS,
    DEFAULT_MIN_STEM_LENGTH,
)
from polmorfex.pipeline.stage_options import StageOptions

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.types import VerbBuckets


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


@dataclass(frozen=True, slots=True)
class InflectionalSegmentationOptions(StageOptions):
    """Paths and thresholds for inflectional segmentation."""

    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: Path = DEFAULT_COMPOUNDS_DIR
    output_dir: Path = DEFAULT_INFLECTIONAL_SEG_DIR
    min_prefix_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_clitic_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_stem_length: int = DEFAULT_MIN_STEM_LENGTH
    min_adverb_stem_length: int = DEFAULT_MIN_ADVERB_STEM_LENGTH
    segmentation_sample_modulus: int = SAMPLE_MODULUS
    proper_sample_modulus: int = SAMPLE_MODULUS
    propagated_sample_modulus: int = SAMPLE_MODULUS
    adverb_sample_modulus: int = SAMPLE_MODULUS
    uninflected_sample_modulus: int = SAMPLE_MODULUS
    alternation_sample_modulus: int = SAMPLE_MODULUS
    non_alpha_sample_modulus: int = SAMPLE_MODULUS
