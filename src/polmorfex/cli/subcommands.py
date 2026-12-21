"""Definitions of the polmorfex subcommands."""

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.cli.types import AddParser

from polmorfex.cli.arguments import (
    data_dirs_parser,
    parallel_stage_parser,
    parsed_sources_argument,
    selection_parser,
    sources_dir_parser,
    words_dir_argument,
)
from polmorfex.cli.commands import (
    cmd_base_lemmas,
    cmd_detect_compounds,
    cmd_morph_inventory,
    cmd_parse_sources,
    cmd_raw_sources,
    cmd_run,
    cmd_segment_derivations,
    cmd_segment_inflections,
    cmd_source_words,
    cmd_sync,
    cmd_word_relations,
    cmd_words,
)
from polmorfex.cli.constants import DEFAULT_CONFIG, PATHS_NOTE
from polmorfex.cli.types import positive_int
from polmorfex.core.paths import (
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_MORPH_INVENTORY_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_STAGES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DEFAULT_WORDS_DIR,
)
from polmorfex.pipeline.runner import STAGES


def add_sync_commands(add_parser: AddParser) -> None:
    """Add the ``fetch`` and ``verify`` commands."""
    for command, help_text in (
        ("fetch", "Download external sources and verify checksums."),
        ("verify", "Verify checksums of declared source files."),
    ):
        sync = add_parser(
            command,
            help=help_text,
            parents=[data_dirs_parser(), selection_parser(None)],
            epilog=PATHS_NOTE,
        )
        sync.set_defaults(handler=cmd_sync)
        sync.add_argument(
            "--source",
            action="append",
            dest="sources",
            help="Limit operation to one or more source IDs.",
        )
        if command == "fetch":
            sync.add_argument(
                "--allow-shrink",
                action="store_true",
                help=(
                    "Accept a live web snapshot with fewer rows than "
                    "recorded in SOURCE.yaml."
                ),
            )


def add_raw_sources_command(add_parser: AddParser) -> None:
    """Add the ``raw-sources`` command."""
    raw_cmd = add_parser(
        "raw-sources",
        aliases=["stage00a"],
        help="Export source-native records with all available fields.",
        parents=[
            parallel_stage_parser(DEFAULT_RAW_SOURCES_DIR),
            selection_parser(DEFAULT_CONFIG),
        ],
        epilog=PATHS_NOTE,
    )
    raw_cmd.set_defaults(handler=cmd_raw_sources)


def add_source_words_command(add_parser: AddParser) -> None:
    """Add the ``source-words`` command."""
    source_words_cmd = add_parser(
        "source-words",
        aliases=["stage00b"],
        help="Copy the Stage 00a tables as tab-separated tables.",
        parents=[sources_dir_parser()],
        epilog=PATHS_NOTE,
    )
    source_words_cmd.set_defaults(handler=cmd_source_words)
    source_words_cmd.add_argument(
        "--raw-sources-dir",
        "--stage00a-dir",
        dest="raw_dir",
        type=Path,
        default=DEFAULT_RAW_SOURCES_DIR,
    )
    source_words_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_SOURCE_WORDS_DIR,
    )
    source_words_cmd.add_argument("--source", action="append", dest="sources")
    source_words_cmd.add_argument("--workers", type=positive_int)


def add_normalize_sources_command(add_parser: AddParser) -> None:
    """Add the ``normalize-sources`` command."""
    parsed_cmd = add_parser(
        "normalize-sources",
        aliases=["stage00c", "parse-sources", "stage00", "stage0"],
        help="Normalize the native Stage 00b word tables.",
        parents=[
            parallel_stage_parser(
                DEFAULT_PARSED_SOURCES_DIR, with_downloads=False
            ),
            selection_parser(DEFAULT_CONFIG),
        ],
        epilog=PATHS_NOTE,
    )
    parsed_cmd.set_defaults(handler=cmd_parse_sources)
    parsed_cmd.add_argument(
        "--source-words-dir",
        "--stage00b-dir",
        type=Path,
        default=DEFAULT_SOURCE_WORDS_DIR,
        help="Directory containing native Stage 00b word tables.",
    )


def add_words_command(add_parser: AddParser) -> None:
    """Add the ``words`` command."""
    words_cmd = add_parser(
        "words",
        aliases=["stage01"],
        help="Collect every word of every source with its metadata.",
        parents=[parallel_stage_parser(DEFAULT_WORDS_DIR)],
        epilog=PATHS_NOTE,
    )
    words_cmd.set_defaults(handler=cmd_words)
    parsed_sources_argument(words_cmd)


def add_word_relations_command(add_parser: AddParser) -> None:
    """Add the ``word-relations`` command."""
    rel_cmd = add_parser(
        "word-relations",
        aliases=["stage02"],
        help="Build inflection, derivation, and ambiguous tables.",
        parents=[parallel_stage_parser(DEFAULT_WORD_RELATIONS_DIR)],
        epilog=PATHS_NOTE,
    )
    rel_cmd.set_defaults(handler=cmd_word_relations)
    words_dir_argument(rel_cmd)
    parsed_sources_argument(rel_cmd)


def add_base_lemmas_command(add_parser: AddParser) -> None:
    """Add the ``base-lemmas`` command."""
    base_cmd = add_parser(
        "base-lemmas",
        aliases=["stage03a"],
        help="Collect the base lemmas from the word list.",
        parents=[sources_dir_parser()],
        epilog=PATHS_NOTE,
    )
    base_cmd.set_defaults(handler=cmd_base_lemmas)
    words_dir_argument(base_cmd)
    base_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_BASE_LEMMAS_DIR,
        help="Output directory for the lemma table.",
    )


def add_lexicon_commands(add_parser: AddParser) -> None:
    """Add the commands of the source and word stages."""
    add_raw_sources_command(add_parser)
    add_source_words_command(add_parser)
    add_normalize_sources_command(add_parser)
    add_words_command(add_parser)
    add_word_relations_command(add_parser)
    add_base_lemmas_command(add_parser)


def add_segment_derivations_command(add_parser: AddParser) -> None:
    """Add the ``segment-derivations`` command."""
    deriv_cmd = add_parser(
        "segment-derivations",
        aliases=["stage03b"],
        help="Split derivational word pairs into morphs.",
        parents=[sources_dir_parser()],
        epilog=PATHS_NOTE,
    )
    deriv_cmd.set_defaults(handler=cmd_segment_derivations)
    deriv_cmd.add_argument(
        "--word-relations-dir",
        "--stage02-dir",
        dest="word_relations_dir",
        type=Path,
        default=DEFAULT_WORD_RELATIONS_DIR,
        help="Directory containing word-relation TSV tables.",
    )
    deriv_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_DERIVATIONAL_SEG_DIR,
        help="Output directory for derivational segmentations.",
    )


def add_detect_compounds_command(add_parser: AddParser) -> None:
    """Add the ``detect-compounds`` command."""
    comp_cmd = add_parser(
        "detect-compounds",
        aliases=["stage03c"],
        help="List segmented words and detect interfix compounds.",
        parents=[sources_dir_parser()],
        epilog=PATHS_NOTE,
    )
    comp_cmd.set_defaults(handler=cmd_detect_compounds)
    comp_cmd.add_argument(
        "--min-stem-length",
        type=int,
        default=3,
        help="Shortest stem counted in a compound.",
    )
    comp_cmd.add_argument(
        "--zero-interfix",
        action="store_true",
        help="Also accept stems joined without an interfix.",
    )
    comp_cmd.add_argument(
        "--derivations-dir",
        "--stage03b-dir",
        dest="derivations_seg_dir",
        type=Path,
        default=DEFAULT_DERIVATIONAL_SEG_DIR,
        help="Directory containing derivational segmentation TSV tables.",
    )
    comp_cmd.add_argument(
        "--word-relations-dir",
        "--stage02-dir",
        dest="word_relations_dir",
        type=Path,
        default=DEFAULT_WORD_RELATIONS_DIR,
        help="Directory containing word-relation tables for ancestry checks.",
    )
    comp_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_COMPOUNDS_DIR,
        help="Output directory for compound tables.",
    )


def add_segment_inflections_command(add_parser: AddParser) -> None:
    """Add the ``segment-inflections`` command."""
    infl_cmd = add_parser(
        "segment-inflections",
        aliases=["stage03d"],
        help=(
            "Segment inflections without stem alternations and propagate "
            "derivational/compound cuts."
        ),
        parents=[sources_dir_parser()],
        epilog=PATHS_NOTE,
    )
    infl_cmd.set_defaults(handler=cmd_segment_inflections)
    infl_cmd.add_argument(
        "--word-relations-dir",
        "--stage02-dir",
        dest="word_relations_dir",
        type=Path,
        default=DEFAULT_WORD_RELATIONS_DIR,
        help="Directory containing inflection TSV tables.",
    )
    infl_cmd.add_argument(
        "--derivations-dir",
        "--stage03b-dir",
        dest="derivations_seg_dir",
        type=Path,
        default=DEFAULT_DERIVATIONAL_SEG_DIR,
        help="Directory containing derivational segmentation tables.",
    )
    infl_cmd.add_argument(
        "--compounds-dir",
        "--stage03c-dir",
        dest="compounds_dir",
        type=Path,
        default=DEFAULT_COMPOUNDS_DIR,
        help="Directory containing compounds_o.tsv.",
    )
    infl_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_INFLECTIONAL_SEG_DIR,
        help="Output directory for inflectional segmentations.",
    )


def add_segmentation_commands(add_parser: AddParser) -> None:
    """Add the segmentation and compound commands."""
    add_segment_derivations_command(add_parser)
    add_detect_compounds_command(add_parser)
    add_segment_inflections_command(add_parser)


def add_morph_inventory_command(add_parser: AddParser) -> None:
    """Add the ``morph-inventory`` command."""
    inv_cmd = add_parser(
        "morph-inventory",
        aliases=["stage04"],
        help=(
            "Build unified word-to-morph decompositions and rich "
            "per-morph-type inventory tables."
        ),
        parents=[sources_dir_parser()],
        epilog=PATHS_NOTE,
    )
    inv_cmd.set_defaults(handler=cmd_morph_inventory)
    inv_cmd.add_argument(
        "--base-lemmas-dir",
        "--stage03a-dir",
        dest="base_lemmas_dir",
        type=Path,
        default=DEFAULT_BASE_LEMMAS_DIR,
        help="Directory containing lemmas.tsv.",
    )
    inv_cmd.add_argument(
        "--word-relations-dir",
        "--stage02-dir",
        dest="word_relations_dir",
        type=Path,
        default=DEFAULT_WORD_RELATIONS_DIR,
        help="Directory containing word-relation TSV tables.",
    )
    inv_cmd.add_argument(
        "--derivations-dir",
        "--stage03b-dir",
        dest="derivations_seg_dir",
        type=Path,
        default=DEFAULT_DERIVATIONAL_SEG_DIR,
        help="Directory containing derivational segmentation tables.",
    )
    inv_cmd.add_argument(
        "--compounds-dir",
        "--stage03c-dir",
        dest="compounds_dir",
        type=Path,
        default=DEFAULT_COMPOUNDS_DIR,
        help="Directory containing compounds_o.tsv.",
    )
    inv_cmd.add_argument(
        "--inflections-dir",
        "--stage03d-dir",
        dest="inflections_seg_dir",
        type=Path,
        default=DEFAULT_INFLECTIONAL_SEG_DIR,
        help="Directory containing inflectional segmentation tables.",
    )
    inv_cmd.add_argument(
        "--parsed-sources-dir",
        "--stage00c-dir",
        type=Path,
        default=DEFAULT_PARSED_SOURCES_DIR,
        help="Directory with the Stage 00c tables of manual boundaries.",
    )
    inv_cmd.add_argument(
        "--without-manual-segmentations",
        action="store_true",
        help="Do not read the manual boundaries of Stage 00b.",
    )
    inv_cmd.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_MORPH_INVENTORY_DIR,
        help="Output directory for morph inventory artifacts.",
    )


def add_run_command(add_parser: AddParser) -> None:
    """Add the ``run`` command."""
    run_cmd = add_parser(
        "run",
        help="Run an inclusive range of pipeline stages.",
        parents=[data_dirs_parser(), selection_parser(DEFAULT_CONFIG)],
        epilog=PATHS_NOTE,
    )
    run_cmd.set_defaults(handler=cmd_run)
    run_cmd.add_argument(
        "--from-stage", choices=(*STAGES, "00", "03"), default="00"
    )
    run_cmd.add_argument(
        "--to-stage", choices=(*STAGES, "00", "03"), default="04"
    )
    run_cmd.add_argument(
        "--stages-dir",
        type=Path,
        default=DEFAULT_STAGES_DIR,
        help="Root output directory for stage artifacts.",
    )
    run_cmd.add_argument(
        "--workers",
        type=positive_int,
        default=None,
        help="Number of worker processes (defaults to all CPU cores).",
    )
