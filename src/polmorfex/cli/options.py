"""Option groups of the command line interface.

Every group is a frozen dataclass that ``cyclopts`` flattens into
``--option`` flags, so a command takes a few option objects instead of
one parameter per flag.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from cyclopts import Group, Parameter, validators

from polmorfex.core.paths import (
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_MORPH_INVENTORY_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DEFAULT_WORDS_DIR,
)

type StageName = Literal[
    "00a",
    "00b",
    "00c",
    "01",
    "02",
    "03a",
    "03b",
    "03c",
    "03d",
    "04",
    "00",
    "03",
]
type OutputDir = Annotated[
    Path, Parameter(help="Output directory for stage artifacts.")
]
type Workers = Annotated[
    int | None,
    Parameter(
        validator=validators.Number(gte=1),
        help="Number of worker processes (defaults to all CPU cores).",
    ),
]
type WordsDir = Annotated[
    Path,
    Parameter(
        name=["--words-dir", "--stage01-dir"],
        help="Directory containing words.tsv.",
    ),
]
type ParsedSourcesDir = Annotated[
    Path,
    Parameter(
        name=[
            "--parsed-sources-dir",
            "--stage00c-dir",
            "--stage00-dir",
        ],
        help="Directory containing Stage 00c normalized exports.",
    ),
]
type WordRelationsDir = Annotated[
    Path,
    Parameter(
        name=["--word-relations-dir", "--stage02-dir"],
        help="Directory containing word-relation TSV tables.",
    ),
]
type DerivationsDir = Annotated[
    Path,
    Parameter(
        name=["--derivations-dir", "--stage03b-dir"],
        help="Directory containing derivational segmentation tables.",
    ),
]
type CompoundsDir = Annotated[
    Path,
    Parameter(
        name=["--compounds-dir", "--stage03c-dir"],
        help="Directory containing compounds_o.tsv.",
    ),
]

_SELECTION = Group("Source selection", validator=validators.mutually_exclusive)


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class SourcesDirArgs:
    """Location of the committed sources."""

    sources_dir: Annotated[
        Path,
        Parameter(
            help=(
                "Directory with committed sources and SOURCE.yaml manifests."
            )
        ),
    ] = DEFAULT_SOURCES_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class DataDirArgs(SourcesDirArgs):
    """Locations of the committed and the downloaded sources."""

    downloads_dir: Annotated[
        Path,
        Parameter(help="Directory for externally downloaded source files."),
    ] = DEFAULT_DOWNLOADS_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class ConfigSelection:
    """Choice of the sources by ``--config`` or ``--all-sources``."""

    config: Annotated[
        Path | None,
        Parameter(
            group=_SELECTION,
            help=(
                "YAML source allowlist overriding the default enabled sources."
            ),
        ),
    ] = None
    all_sources: Annotated[
        bool,
        Parameter(
            group=_SELECTION,
            help=(
                "Use every declared source except those disabled by "
                "default (default)."
            ),
        ),
    ] = False


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class SourceSelection(ConfigSelection):
    """``ConfigSelection`` that also accepts repeated ``--source``."""

    sources: Annotated[
        list[str] | None,
        Parameter(
            name="--source",
            help="Limit operation to one or more source IDs.",
        ),
    ] = None


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class RawSourcesArgs(DataDirArgs):
    """Options of Stage 00a."""

    output_dir: OutputDir = DEFAULT_RAW_SOURCES_DIR
    workers: Workers = None


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class SourceWordsArgs(SourcesDirArgs):
    """Options of Stage 00b."""

    raw_dir: Annotated[
        Path, Parameter(name=["--raw-sources-dir", "--stage00a-dir"])
    ] = DEFAULT_RAW_SOURCES_DIR
    output_dir: OutputDir = DEFAULT_SOURCE_WORDS_DIR
    sources: Annotated[list[str] | None, Parameter(name="--source")] = None
    workers: Workers = None


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class NormalizeSourcesArgs(SourcesDirArgs):
    """Options of Stage 00c."""

    source_words_dir: Annotated[
        Path,
        Parameter(
            name=["--source-words-dir", "--stage00b-dir"],
            help="Directory containing native Stage 00b word tables.",
        ),
    ] = DEFAULT_SOURCE_WORDS_DIR
    output_dir: OutputDir = DEFAULT_PARSED_SOURCES_DIR
    workers: Workers = None


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class WordsArgs(DataDirArgs):
    """Options of Stage 01."""

    parsed_sources_dir: ParsedSourcesDir = DEFAULT_PARSED_SOURCES_DIR
    output_dir: OutputDir = DEFAULT_WORDS_DIR
    workers: Workers = None


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class WordRelationsArgs(DataDirArgs):
    """Options of Stage 02."""

    words_dir: WordsDir = DEFAULT_WORDS_DIR
    parsed_sources_dir: ParsedSourcesDir = DEFAULT_PARSED_SOURCES_DIR
    output_dir: OutputDir = DEFAULT_WORD_RELATIONS_DIR
    workers: Workers = None


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class BaseLemmasArgs(SourcesDirArgs):
    """Options of Stage 03a."""

    words_dir: WordsDir = DEFAULT_WORDS_DIR
    output_dir: OutputDir = DEFAULT_BASE_LEMMAS_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class SegmentDerivationsArgs(SourcesDirArgs):
    """Options of Stage 03b."""

    word_relations_dir: WordRelationsDir = DEFAULT_WORD_RELATIONS_DIR
    output_dir: OutputDir = DEFAULT_DERIVATIONAL_SEG_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class DetectCompoundsArgs(SourcesDirArgs):
    """Options of Stage 03c."""

    min_stem_length: Annotated[
        int, Parameter(help="Shortest stem counted in a compound.")
    ] = 3
    zero_interfix: Annotated[
        bool, Parameter(help="Also accept stems joined without an interfix.")
    ] = False
    derivations_seg_dir: DerivationsDir = DEFAULT_DERIVATIONAL_SEG_DIR
    word_relations_dir: WordRelationsDir = DEFAULT_WORD_RELATIONS_DIR
    output_dir: OutputDir = DEFAULT_COMPOUNDS_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class SegmentInflectionsArgs(SourcesDirArgs):
    """Options of Stage 03d."""

    word_relations_dir: WordRelationsDir = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: DerivationsDir = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: CompoundsDir = DEFAULT_COMPOUNDS_DIR
    output_dir: OutputDir = DEFAULT_INFLECTIONAL_SEG_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class MorphInventoryArgs(SourcesDirArgs):
    """Options of Stage 04."""

    base_lemmas_dir: Annotated[
        Path,
        Parameter(
            name=["--base-lemmas-dir", "--stage03a-dir"],
            help="Directory containing lemmas.tsv.",
        ),
    ] = DEFAULT_BASE_LEMMAS_DIR
    word_relations_dir: WordRelationsDir = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: DerivationsDir = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: CompoundsDir = DEFAULT_COMPOUNDS_DIR
    inflections_seg_dir: Annotated[
        Path,
        Parameter(
            name=["--inflections-dir", "--stage03d-dir"],
            help="Directory containing inflectional segmentation tables.",
        ),
    ] = DEFAULT_INFLECTIONAL_SEG_DIR
    parsed_sources_dir: ParsedSourcesDir = DEFAULT_PARSED_SOURCES_DIR
    without_manual_segmentations: Annotated[
        bool,
        Parameter(help="Do not read the manual boundaries of Stage 00b."),
    ] = False
    output_dir: OutputDir = DEFAULT_MORPH_INVENTORY_DIR


@Parameter(name="*")
@dataclass(frozen=True, kw_only=True)
class RunArgs(DataDirArgs):
    """Options of the whole-pipeline ``run`` command."""

    from_stage: StageName = "00"
    to_stage: StageName = "04"
    stages_dir: Annotated[
        Path, Parameter(help="Root output directory for stage artifacts.")
    ] = DEFAULT_STAGES_DIR
    workers: Workers = None
