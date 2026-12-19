"""Command-line interface of polmorfex."""

import argparse
import gc
import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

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
from polmorfex.core.source_flags import select_sources
from polmorfex.pipeline import (
    BaseLemmasOptions,
    CompoundDetectionOptions,
    DerivationalSegmentationOptions,
    InflectionalSegmentationOptions,
    MorphInventoryOptions,
    ParsedSourcesOptions,
    PipelineOptions,
    RawSourcesOptions,
    WordRelationsOptions,
    WordsOptions,
    build_morph_inventory,
    build_word_relations,
    collect_base_lemmas,
    collect_words,
    detect_compounds,
    export_raw_sources,
    parse_sources,
    run_pipeline,
    segment_derivations,
    segment_inflections,
)
from polmorfex.pipeline.runner import STAGES, load_source_config
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.sources import SourceError, sync_sources

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

type AddParser = Callable[..., argparse.ArgumentParser]
PATHS_NOTE = "Default paths are relative to the current directory."
DEFAULT_CONFIG = Path("pipeline.yaml")


def int_in_range(value: str, low: int, high: int | None = None) -> int:
    """Parse ``value`` as an integer within ``low`` and ``high``."""
    try:
        number = int(value)
    except ValueError:
        msg = f"invalid integer: {value!r}"
        raise argparse.ArgumentTypeError(msg) from None
    if number < low or (high is not None and number > high):
        msg = f"{number} is out of range"
        raise argparse.ArgumentTypeError(msg)
    return number


positive_int = partial(int_in_range, low=1)


def chosen_sources(args: argparse.Namespace) -> frozenset[str] | None:
    """Return the source ids chosen by ``--config`` or ``--source``."""
    config: Path | None = getattr(args, "config", None)
    sources: list[str] | None = getattr(args, "sources", None)
    if config is not None and sources:
        msg = "Use either --config or --source, not both"
        raise ValueError(msg)
    if config is not None:
        return load_source_config(config)
    return frozenset(sources) if sources else None


def cmd_sync(args: argparse.Namespace) -> None:
    """Fetch or verify the declared source files."""
    source_ids = chosen_sources(args)
    select_sources(args.sources_dir, source_ids)
    results = sync_sources(
        args.sources_dir,
        args.downloads_dir,
        source_ids=None if source_ids is None else set(source_ids),
        verify_only=args.command == "verify",
    )
    for result in results:
        sys.stdout.write(
            f"{result.status}: {result.source_id}/{result.path}\n"
        )
        sys.stdout.flush()


def cmd_parse_sources(args: argparse.Namespace) -> None:
    """Run Stage 00c: normalize the source words."""
    result = parse_sources(
        ParsedSourcesOptions(
            sources_dir=args.sources_dir,
            source_words_dir=args.source_words_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            source_ids=chosen_sources(args),
        )
    )
    sys.stdout.write(
        f"normalize-sources complete in {result.elapsed_seconds:.2f}s: "
        f"{result.records} records from {result.sources} sources\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_raw_sources(args: argparse.Namespace) -> None:
    """Run Stage 00a: export the raw source records."""
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            source_ids=chosen_sources(args),
        )
    )
    sys.stdout.write(
        f"raw-sources complete in {result.elapsed_seconds:.2f}s: "
        f"{result.records} records from {result.sources} sources\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_source_words(args: argparse.Namespace) -> None:
    """Run Stage 00b: export the native source words."""
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=args.raw_dir,
            sources_dir=args.sources_dir,
            output_dir=args.output_dir,
            sources=tuple(args.sources or ()),
            workers=args.workers,
        )
    )
    sys.stdout.write(
        f"source-words complete in {result.elapsed_seconds:.2f}s: "
        f"{result.records} records from {result.sources} sources\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_words(args: argparse.Namespace) -> None:
    """Run Stage 01: collect the word list."""
    result = collect_words(
        WordsOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            parsed_sources_dir=args.parsed_sources_dir,
            aggregation_engine=args.aggregation_engine,
        )
    )
    sys.stdout.write(
        f"words complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): {result.total_words} unique words "
        f"(removed {result.total_removed}) -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_base_lemmas(args: argparse.Namespace) -> None:
    """Run the base-lemma collection stage."""
    result = collect_base_lemmas(
        BaseLemmasOptions(
            words_dir=args.words_dir,
            sources_dir=args.sources_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"base-lemmas complete in {result.elapsed_seconds:.2f}s: "
        f"{result.total_unique} lemmas -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_word_relations(args: argparse.Namespace) -> None:
    """Run Stage 02: build the word relations."""
    result = build_word_relations(
        WordRelationsOptions(
            words_dir=args.words_dir,
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            parsed_sources_dir=args.parsed_sources_dir,
        )
    )
    sys.stdout.write(
        f"word-relations complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers):\n"
        f"  inflections:        {result.inflections.rows} -> "
        f"{result.inflections.path}\n"
        f"  proper inflections: {result.proper_name_inflections.rows} -> "
        f"{result.proper_name_inflections.path}\n"
        f"  identity_forms:     {result.identity_forms.rows} -> "
        f"{result.identity_forms.path}\n"
        f"  derivations:        {result.derivations.rows} -> "
        f"{result.derivations.path}\n"
        f"  relations:          {result.relations}\n"
        f"  ambiguous:          {result.ambiguous.rows} -> "
        f"{result.ambiguous.path}\n"
        f"  deferred proper names:  {result.deferred_proper_names.rows} -> "
        f"{result.deferred_proper_names.path}\n"
        f"  deferred archaic:       {result.deferred_archaic.rows} -> "
        f"{result.deferred_archaic.path}\n"
        f"  deferred dialect:       {result.deferred_dialect.rows} -> "
        f"{result.deferred_dialect.path}\n"
        f"  deferred rare:          {result.deferred_rare.rows} -> "
        f"{result.deferred_rare.path}\n"
        f"  deferred polimorf:      "
        f"{result.deferred_polimorf_conflicts.rows} -> "
        f"{result.deferred_polimorf_conflicts.path}\n"
        f"  linguistic morphemes:   {result.linguistic_morphemes.rows} -> "
        f"{result.linguistic_morphemes.path}\n"
        f"  linguistic pos:         {result.linguistic_pos.rows} -> "
        f"{result.linguistic_pos.path}\n"
        f"  linguistic multi-lemma: {result.linguistic_multi_lemma.rows} -> "
        f"{result.linguistic_multi_lemma.path}\n"
        f"  summary:              {result.summary_path}\n"
    )


def cmd_segment_derivations(args: argparse.Namespace) -> None:
    """Run the derivational segmentation stage."""
    result = segment_derivations(
        DerivationalSegmentationOptions(
            sources_dir=args.sources_dir,
            word_relations_dir=args.word_relations_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"segment-derivations complete in {result.elapsed_seconds:.2f}s:\n"
        f"  words:      {result.prefix_words} prefix, "
        f"{result.suffix_words} suffix, "
        f"{result.prefix_suffix_words} prefix+suffix, "
        f"{result.words_with_no_cut} uncut (deferred several cuts: "
        f"{result.words_with_several_cuts}, linguistic ambiguous cuts: "
        f"{result.ambiguous_cuts})\n"
        f"  morphs:     {result.morphs}\n"
        f"  pairs used: {result.segmented}\n"
        f"  linguistic: {result.linguistic}\n"
        f"  -> {result.prefixes_path}\n"
        f"  -> {result.suffixes_path}\n"
        f"  -> {result.prefix_suffix_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_detect_compounds(args: argparse.Namespace) -> None:
    """Run the compound detection stage."""
    result = detect_compounds(
        CompoundDetectionOptions(
            sources_dir=args.sources_dir,
            derivations_seg_dir=args.derivations_seg_dir,
            word_relations_dir=args.word_relations_dir,
            output_dir=args.output_dir,
            min_stem_length=args.min_stem_length,
            zero_interfix=args.zero_interfix,
        )
    )
    sys.stdout.write(
        f"detect-compounds complete in {result.elapsed_seconds:.2f}s:\n"
        f"  words: {result.words}\n"
        f"  compounds: {result.compounds}\n"
        f"  -> {result.words_path}\n"
        f"  -> {result.compounds_o_path}\n"
        f"  -> {result.compounds_other_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_segment_inflections(args: argparse.Namespace) -> None:
    """Run the inflectional segmentation stage."""
    result = segment_inflections(
        InflectionalSegmentationOptions(
            sources_dir=args.sources_dir,
            word_relations_dir=args.word_relations_dir,
            derivations_seg_dir=args.derivations_seg_dir,
            compounds_dir=args.compounds_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"segment-inflections complete in {result.elapsed_seconds:.2f}s:\n"
        f"  clean rows:   {result.clean_rows} "
        f"(proper: {result.proper_clean_rows}, "
        f"citation: {result.citation_rows}, "
        f"prefixed: {result.prefixed_rows}, "
        f"separated: {result.separated_rows}, "
        f"clitic: {result.clitic_rows}, "
        f"zero-ending: {result.zero_ending_rows})\n"
        f"  propagated:   {result.propagated_rows} -> "
        f"{result.propagated_path}\n"
        f"  adverbs:      {result.adverb_rows} -> {result.adverbs_path}\n"
        f"  uninflected:  {result.uninflected_rows} -> "
        f"{result.uninflected_path}\n"
        f"  morphs:       prefixes={result.prefixes}, "
        f"clitics={result.clitics}, "
        f"separators={result.separators}, "
        f"stems={result.unique_stems}, endings={result.unique_endings}\n"
        f"  deferred:     non_alphabetic={result.non_alpha_rows} -> "
        f"{result.non_alpha_path}\n"
        f"  removed:      urls={result.removed_url_rows} -> "
        f"{result.removed_urls_path}\n"
        f"  linguistic:   {result.linguistic} -> {result.alternations_path}\n"
        f"  -> {result.segmentations_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_morph_inventory(args: argparse.Namespace) -> None:
    """Run Stage 04: build the morph inventory."""
    result = build_morph_inventory(
        MorphInventoryOptions(
            sources_dir=args.sources_dir,
            base_lemmas_dir=args.base_lemmas_dir,
            word_relations_dir=args.word_relations_dir,
            derivations_seg_dir=args.derivations_seg_dir,
            compounds_dir=args.compounds_dir,
            inflections_seg_dir=args.inflections_seg_dir,
            source_words_dir=None
            if args.without_manual_segmentations
            else args.source_words_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"morph-inventory complete in {result.elapsed_seconds:.2f}s:\n"
        f"  word_morphs: {result.word_rows} rows "
        f"({result.unique_words} unique words, "
        f"{result.dual_analysis_words} dual-analysis) -> "
        f"{result.word_morphs_path}\n"
        f"  morphs:      prefixes={result.prefixes}, "
        f"suffixes={result.suffixes}, interfixes={result.interfixes}, "
        f"separators={result.separators}, clitics={result.clitics}, "
        f"endings={result.endings}, stems={result.stems}, "
        f"multi_role={result.multi_role_morphs}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_run(args: argparse.Namespace) -> None:
    """Run the whole pipeline, or a range of its stages."""
    result = run_pipeline(
        PipelineOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            stages_dir=args.stages_dir,
            workers=args.workers,
            from_stage=args.from_stage,
            to_stage=args.to_stage,
            source_ids=chosen_sources(args),
        )
    )
    for stage, stage_result in result.stages.items():
        sys.stdout.write(
            f"Stage {stage}: {stage_result.elapsed_seconds:.2f}s -> "
            f"{stage_result.summary_path}\n"
        )
    sys.stdout.write(f"Pipeline complete in {result.elapsed_seconds:.2f}s\n")


def sources_dir_parser() -> argparse.ArgumentParser:
    """Return a parent parser with the ``--sources-dir`` option."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--sources-dir",
        type=Path,
        default=DEFAULT_SOURCES_DIR,
        help="Directory with committed sources and SOURCE.yaml manifests.",
    )
    return parser


def data_dirs_parser() -> argparse.ArgumentParser:
    """Return a parent parser with the sources and downloads options."""
    parser = argparse.ArgumentParser(
        add_help=False, parents=[sources_dir_parser()]
    )
    parser.add_argument(
        "--downloads-dir",
        type=Path,
        default=DEFAULT_DOWNLOADS_DIR,
        help="Directory for externally downloaded source files.",
    )
    return parser


def selection_parser(default_config: Path | None) -> argparse.ArgumentParser:
    """Return a parent parser that chooses the sources to use."""
    parser = argparse.ArgumentParser(add_help=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--config",
        type=Path,
        default=default_config,
        help=(
            "YAML source allowlist"
            + (
                f" (default: {default_config})."
                if default_config is not None
                else "."
            )
        ),
    )
    group.add_argument(
        "--all-sources",
        dest="config",
        action="store_const",
        const=None,
        help=("Use every declared source except those disabled by default."),
    )
    return parser


def parallel_stage_parser(
    default_output: Path, *, with_downloads: bool = True
) -> argparse.ArgumentParser:
    """Return a parent parser of a stage with ``default_output``."""
    parent = data_dirs_parser() if with_downloads else sources_dir_parser()
    parser = argparse.ArgumentParser(add_help=False, parents=[parent])
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output,
        help="Output directory for stage artifacts.",
    )
    parser.add_argument(
        "--workers",
        type=positive_int,
        default=None,
        help="Number of worker processes (defaults to all CPU cores).",
    )
    return parser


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


def words_dir_argument(parser: argparse.ArgumentParser) -> None:
    """Add the ``--words-dir`` option to ``parser``."""
    parser.add_argument(
        "--words-dir",
        "--stage01-dir",
        dest="words_dir",
        type=Path,
        default=DEFAULT_WORDS_DIR,
        help="Directory containing words.tsv.",
    )


def parsed_sources_argument(parser: argparse.ArgumentParser) -> None:
    """Add the ``--parsed-sources-dir`` option to ``parser``."""
    parser.add_argument(
        "--parsed-sources-dir",
        "--stage00c-dir",
        "--stage00-dir",
        dest="parsed_sources_dir",
        type=Path,
        default=DEFAULT_PARSED_SOURCES_DIR,
        help="Directory containing Stage 00c normalized exports.",
    )


def add_lexicon_commands(add_parser: AddParser) -> None:
    """Add the commands of the source and word stages."""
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
    source_words_cmd = add_parser(
        "source-words",
        aliases=["stage00b"],
        help="Export source-native word-level tables from Stage 00a.",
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
    words_cmd = add_parser(
        "words",
        aliases=["stage01"],
        help="Collect every word of every source with its metadata.",
        parents=[parallel_stage_parser(DEFAULT_WORDS_DIR)],
        epilog=PATHS_NOTE,
    )
    words_cmd.set_defaults(handler=cmd_words)
    parsed_sources_argument(words_cmd)
    words_cmd.add_argument(
        "--aggregation-engine", choices=("python", "duckdb"), default="python"
    )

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


def add_segmentation_commands(add_parser: AddParser) -> None:
    """Add the segmentation and compound commands."""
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


def add_inventory_and_run_commands(add_parser: AddParser) -> None:
    """Add the ``morph-inventory`` and ``run`` commands."""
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
        "--source-words-dir",
        "--stage00b-dir",
        type=Path,
        default=DEFAULT_SOURCE_WORDS_DIR,
        help="Directory with the Stage 00b tables of manual boundaries.",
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


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser of ``polmorfex``."""
    parser = argparse.ArgumentParser(
        prog="polmorfex",
        description="Manage sources and build Polish morphological datasets.",
        epilog=PATHS_NOTE,
        suggest_on_error=True,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_sync_commands(subparsers.add_parser)
    add_lexicon_commands(subparsers.add_parser)
    add_segmentation_commands(subparsers.add_parser)
    add_inventory_and_run_commands(subparsers.add_parser)
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Run the polmorfex CLI."""
    args = build_parser().parse_args(argv)
    # Stages hold millions of acyclic containers; the cycle collector
    # only rescans them.
    gc.disable()
    try:
        args.handler(args)
    except (SourceError, OSError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        raise SystemExit(1) from exc
