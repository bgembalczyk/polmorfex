"""Command-line interface of polmorfex."""

import argparse
import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources import SourceError, sync_sources
from polmorfex.stages.common import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
)
from polmorfex.stages.graphs_server import (
    DEFAULT_SERVE_HOST,
    DEFAULT_SERVE_PORT,
    create_graphs_server,
)
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as STAGE01_OUTPUT_DIR,
)
from polmorfex.stages.stage01_base_lemmas import (
    Stage01Options,
    build_stage01,
)
from polmorfex.stages.stage02_graphs import (
    DEFAULT_EXPAND_MULTILEVEL,
    DEFAULT_GRAPHS_DIR,
    DEFAULT_TOP_PARADIGMS,
    GraphBuildOptions,
    build_stage02_graphs,
)
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as STAGE02_OUTPUT_DIR,
)
from polmorfex.stages.stage02_word_relations import (
    Stage02Options,
    build_stage02,
)
from polmorfex.stages.stage03a_segmentation import (
    DEFAULT_OUTPUT_DIR as STAGE03A_OUTPUT_DIR,
)
from polmorfex.stages.stage03a_segmentation import (
    Stage03aOptions,
    build_stage03a,
)
from polmorfex.stages.stage03b_words import (
    DEFAULT_OUTPUT_DIR as STAGE03B_OUTPUT_DIR,
)
from polmorfex.stages.stage03b_words import (
    Stage03bOptions,
    build_stage03b,
)
from polmorfex.stages.stage03c_inflections import (
    DEFAULT_OUTPUT_DIR as STAGE03C_OUTPUT_DIR,
)
from polmorfex.stages.stage03c_inflections import (
    Stage03cOptions,
    build_stage03c,
)
from polmorfex.stages.stage04_morphs import (
    DEFAULT_OUTPUT_DIR as STAGE04_OUTPUT_DIR,
)
from polmorfex.stages.stage04_morphs import (
    Stage04Options,
    build_stage04,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    # argparse exposes no public name for the subparsers action.
    type _Commands = argparse._SubParsersAction[  # noqa: SLF001
        argparse.ArgumentParser
    ]

_MAX_PORT = 65535
_PATHS_NOTE = "Default paths are relative to the current directory."


def _int_in_range(value: str, low: int, high: int | None = None) -> int:
    try:
        number = int(value)
    except ValueError:
        msg = f"invalid integer: {value!r}"
        raise argparse.ArgumentTypeError(msg) from None
    if number < low or (high is not None and number > high):
        msg = f"{number} is out of range"
        raise argparse.ArgumentTypeError(msg)
    return number


_positive_int = partial(_int_in_range, low=1)
_non_negative_int = partial(_int_in_range, low=0)
_port = partial(_int_in_range, low=0, high=_MAX_PORT)


def _cmd_sync(args: argparse.Namespace) -> None:
    results = sync_sources(
        args.sources_dir,
        args.downloads_dir,
        source_ids=set(args.sources) if args.sources else None,
        verify_only=args.command == "verify",
    )
    for result in results:
        sys.stdout.write(
            f"{result.status}: {result.source_id}/{result.path}\n"
        )
        sys.stdout.flush()


def _cmd_stage01(args: argparse.Namespace) -> None:
    result = build_stage01(
        Stage01Options(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
        )
    )
    sys.stdout.write(
        f"stage01 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): "
        f"{result.total_unique} unique items "
        f"(merged {result.case_variants_merged} case variants, "
        f"removed {result.total_removed}) -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def _cmd_stage02(args: argparse.Namespace) -> None:
    result = build_stage02(
        Stage02Options(
            stage01_dir=args.stage01_dir,
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
        )
    )
    sys.stdout.write(
        f"stage02 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers):\n"
        f"  inflections:        {result.inflections.rows} -> "
        f"{result.inflections.path}\n"
        f"  identity_forms:     {result.identity_forms.rows} -> "
        f"{result.identity_forms.path}\n"
        f"  derivations:        {result.derivations.rows} -> "
        f"{result.derivations.path}\n"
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


def _cmd_stage03a(args: argparse.Namespace) -> None:
    result = build_stage03a(
        Stage03aOptions(
            stage02_dir=args.stage02_dir, output_dir=args.output_dir
        )
    )
    sys.stdout.write(
        f"stage03a complete in {result.elapsed_seconds:.2f}s:\n"
        f"  words:      {result.prefix_words} prefix, "
        f"{result.suffix_words} suffix, "
        f"{result.words_with_no_cut} uncut (deferred with several cuts: "
        f"{result.words_with_several_cuts})\n"
        f"  morphs:     {result.morphs}\n"
        f"  pairs used: {result.segmented}\n"
        f"  linguistic: {result.linguistic}\n"
        f"  -> {result.prefixes_path}\n"
        f"  -> {result.suffixes_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def _cmd_stage03b(args: argparse.Namespace) -> None:
    result = build_stage03b(
        Stage03bOptions(
            stage03a_dir=args.stage03a_dir,
            stage02_dir=args.stage02_dir,
            output_dir=args.output_dir,
            min_stem_length=args.min_stem_length,
            zero_interfix=args.zero_interfix,
        )
    )
    sys.stdout.write(
        f"stage03b complete in {result.elapsed_seconds:.2f}s:\n"
        f"  words: {result.words}\n"
        f"  compounds: {result.compounds}\n"
        f"  -> {result.words_path}\n"
        f"  -> {result.compounds_o_path}\n"
        f"  -> {result.compounds_other_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def _cmd_stage03c(args: argparse.Namespace) -> None:
    result = build_stage03c(
        Stage03cOptions(
            stage02_dir=args.stage02_dir,
            stage03a_dir=args.stage03a_dir,
            stage03b_dir=args.stage03b_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"stage03c complete in {result.elapsed_seconds:.2f}s:\n"
        f"  clean rows:   {result.clean_rows} "
        f"(citation: {result.citation_rows}, "
        f"prefixed: {result.prefixed_rows}, "
        f"zero-ending: {result.zero_ending_rows})\n"
        f"  propagated:   {result.propagated_rows} -> "
        f"{result.propagated_path}\n"
        f"  adverbs:      {result.adverb_rows} -> {result.adverbs_path}\n"
        f"  uninflected:  {result.uninflected_rows} -> "
        f"{result.uninflected_path}\n"
        f"  morphs:       prefixes={result.prefixes}, "
        f"stems={result.unique_stems}, endings={result.unique_endings}\n"
        f"  deferred:     non_alphabetic={result.non_alpha_rows} -> "
        f"{result.non_alpha_path}\n"
        f"  linguistic:   {result.linguistic} -> {result.alternations_path}\n"
        f"  -> {result.segmentations_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def _cmd_stage04(args: argparse.Namespace) -> None:
    result = build_stage04(
        Stage04Options(
            stage01_dir=args.stage01_dir,
            stage02_dir=args.stage02_dir,
            stage03a_dir=args.stage03a_dir,
            stage03b_dir=args.stage03b_dir,
            stage03c_dir=args.stage03c_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"stage04 complete in {result.elapsed_seconds:.2f}s:\n"
        f"  word_morphs: {result.word_rows} rows "
        f"({result.unique_words} unique words, "
        f"{result.dual_analysis_words} dual-analysis) -> "
        f"{result.word_morphs_path}\n"
        f"  morphs:      prefixes={result.prefixes}, "
        f"suffixes={result.suffixes}, interfixes={result.interfixes}, "
        f"endings={result.endings}, stems={result.stems}, "
        f"multi_role={result.multi_role_morphs}\n"
        f"Summary -> {result.summary_path}\n"
    )


def _serve_graphs(directory: Path, port: int) -> None:
    with create_graphs_server(directory, port=port) as server:
        url = f"http://{DEFAULT_SERVE_HOST}:{int(server.server_address[1])}"
        sys.stdout.write(
            f"Serving graphs from {directory.resolve()} at {url}/\n"
            f"  derivations: {url}/derivations_graph.html\n"
            f"  inflections: {url}/inflections_graph.html\n"
            "Press Ctrl+C to stop.\n"
        )
        sys.stdout.flush()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            sys.stdout.write("\nStopped graph server.\n")


def _cmd_graphs(args: argparse.Namespace) -> None:
    if not args.serve_only:
        result = build_stage02_graphs(
            GraphBuildOptions(
                stage02_dir=args.stage02_dir,
                output_dir=args.output_dir,
                expand_multilevel=args.expand_multilevel,
                top_paradigms=args.top_paradigms,
                focus_words=tuple(args.words),
            )
        )
        sys.stdout.write(
            f"graphs complete in {result.elapsed_seconds:.2f}s:\n"
            f"  derivations ({result.derivations_nodes} nodes / "
            f"{result.derivations_edges} edges / "
            f"{result.derivations_families} families) -> "
            f"{result.derivations_html}\n"
            f"  inflections ({result.inflections_nodes} nodes / "
            f"{result.inflections_edges} edges, "
            f"{result.inflections_multilevel_total} multi-level total) -> "
            f"{result.inflections_html}\n"
        )
    if args.serve or args.serve_only:
        if not args.output_dir.is_dir():
            msg = f"graphs directory not found: {args.output_dir}"
            raise FileNotFoundError(msg)
        _serve_graphs(args.output_dir, args.port)


def _data_dirs_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--sources-dir",
        type=Path,
        default=DEFAULT_SOURCES_DIR,
        help="Directory with committed sources and SOURCE.yaml manifests.",
    )
    parser.add_argument(
        "--downloads-dir",
        type=Path,
        default=DEFAULT_DOWNLOADS_DIR,
        help="Directory for externally downloaded source files.",
    )
    return parser


def _stage_parser(default_output: Path) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        add_help=False, parents=[_data_dirs_parser()]
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output,
        help="Output directory for stage artifacts.",
    )
    parser.add_argument(
        "--workers",
        type=_positive_int,
        default=None,
        help="Number of worker processes (defaults to all CPU cores).",
    )
    return parser


def _add_graphs_command(subparsers: _Commands) -> None:
    graphs = subparsers.add_parser(
        "graphs",
        help=(
            "Export GPU-rendered WebGL directed graphs (rustworkx + "
            "ipysigma / Sigma.js) for Stage 02 derivations and inflections. "
            "Ambiguous and deferred pairs are not drawn."
        ),
        epilog=_PATHS_NOTE,
    )
    graphs.set_defaults(handler=_cmd_graphs)
    graphs.add_argument(
        "--stage02-dir",
        type=Path,
        default=STAGE02_OUTPUT_DIR,
        help="Directory containing Stage 02 TSV tables.",
    )
    graphs.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_GRAPHS_DIR,
        help="Output directory for exported WebGL HTML graphs.",
    )
    graphs.add_argument(
        "--expand-multilevel",
        type=_non_negative_int,
        default=DEFAULT_EXPAND_MULTILEVEL,
        help="Number of top multi-level inflection components to expand.",
    )
    graphs.add_argument(
        "--top-paradigms",
        type=_non_negative_int,
        default=DEFAULT_TOP_PARADIGMS,
        help="Number of largest standalone paradigms to include.",
    )
    graphs.add_argument(
        "--word",
        action="append",
        dest="words",
        default=[],
        help="Ensure this word is expanded and highlighted on open.",
    )
    serve = graphs.add_mutually_exclusive_group()
    serve.add_argument(
        "--serve",
        action="store_true",
        help="Start a local HTTP server after generating HTML graphs.",
    )
    serve.add_argument(
        "--serve-only",
        action="store_true",
        help="Serve existing HTML graphs from --output-dir without rebuild.",
    )
    graphs.add_argument(
        "--port",
        type=_port,
        default=DEFAULT_SERVE_PORT,
        help="Localhost HTTP port used with --serve or --serve-only.",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polmorfex",
        description="Manage sources and build Polish morphological datasets.",
        epilog=_PATHS_NOTE,
        suggest_on_error=True,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command, help_text in (
        ("fetch", "Download external sources and verify all SHA-256 hashes."),
        ("verify", "Verify SHA-256 hashes of declared source files."),
    ):
        sync = subparsers.add_parser(
            command,
            help=help_text,
            parents=[_data_dirs_parser()],
            epilog=_PATHS_NOTE,
        )
        sync.set_defaults(handler=_cmd_sync)
        sync.add_argument(
            "--source",
            action="append",
            dest="sources",
            help="Limit operation to one or more source IDs.",
        )

    stage01 = subparsers.add_parser(
        "stage01",
        help="Build Stage 01 dataset of all unique base lemmas.",
        parents=[_stage_parser(STAGE01_OUTPUT_DIR)],
        epilog=_PATHS_NOTE,
    )
    stage01.set_defaults(handler=_cmd_stage01)

    stage02 = subparsers.add_parser(
        "stage02",
        help=(
            "Build Stage 02 inflection, derivation, and ambiguous tables "
            "from Stage 01 base lemmas."
        ),
        parents=[_stage_parser(STAGE02_OUTPUT_DIR)],
        epilog=_PATHS_NOTE,
    )
    stage02.set_defaults(handler=_cmd_stage02)
    stage02.add_argument(
        "--stage01-dir",
        type=Path,
        default=STAGE01_OUTPUT_DIR,
        help="Directory containing Stage 01 lemmas.tsv.",
    )

    stage03a = subparsers.add_parser(
        "stage03a",
        help="Split Stage 02 word pairs into morphs.",
        epilog=_PATHS_NOTE,
    )
    stage03a.set_defaults(handler=_cmd_stage03a)
    stage03a.add_argument(
        "--stage02-dir",
        type=Path,
        default=STAGE02_OUTPUT_DIR,
        help="Directory containing Stage 02 TSV tables.",
    )
    stage03a.add_argument(
        "--output-dir",
        type=Path,
        default=STAGE03A_OUTPUT_DIR,
        help="Output directory for stage artifacts.",
    )

    stage03b = subparsers.add_parser(
        "stage03b",
        help="List the words split in Stage 03a.",
        epilog=_PATHS_NOTE,
    )
    stage03b.set_defaults(handler=_cmd_stage03b)
    stage03b.add_argument(
        "--min-stem-length",
        type=int,
        default=3,
        help="Shortest stem counted in a compound.",
    )
    stage03b.add_argument(
        "--zero-interfix",
        action="store_true",
        help="Also accept stems joined without an interfix.",
    )
    stage03b.add_argument(
        "--stage03a-dir",
        type=Path,
        default=STAGE03A_OUTPUT_DIR,
        help="Directory containing Stage 03a TSV tables.",
    )
    stage03b.add_argument(
        "--stage02-dir",
        type=Path,
        default=STAGE02_OUTPUT_DIR,
        help="Directory containing Stage 02 TSV tables for ancestry checks.",
    )
    stage03b.add_argument(
        "--output-dir",
        type=Path,
        default=STAGE03B_OUTPUT_DIR,
        help="Output directory for stage artifacts.",
    )

    stage03c = subparsers.add_parser(
        "stage03c",
        help=(
            "Segment Stage 02 inflections without stem alternations and "
            "propagate Stage 03a/03b cuts."
        ),
        epilog=_PATHS_NOTE,
    )
    stage03c.set_defaults(handler=_cmd_stage03c)
    stage03c.add_argument(
        "--stage02-dir",
        type=Path,
        default=STAGE02_OUTPUT_DIR,
        help="Directory containing Stage 02 inflections.tsv.",
    )
    stage03c.add_argument(
        "--stage03a-dir",
        type=Path,
        default=STAGE03A_OUTPUT_DIR,
        help="Directory containing Stage 03a segmentation tables.",
    )
    stage03c.add_argument(
        "--stage03b-dir",
        type=Path,
        default=STAGE03B_OUTPUT_DIR,
        help="Directory containing Stage 03b compounds_o.tsv.",
    )
    stage03c.add_argument(
        "--output-dir",
        type=Path,
        default=STAGE03C_OUTPUT_DIR,
        help="Output directory for stage artifacts.",
    )

    stage04 = subparsers.add_parser(
        "stage04",
        help=(
            "Build unified word-to-morph decompositions and rich "
            "per-morph-type tables from Stages 01-03c."
        ),
        epilog=_PATHS_NOTE,
    )
    stage04.set_defaults(handler=_cmd_stage04)
    stage04.add_argument(
        "--stage01-dir",
        type=Path,
        default=STAGE01_OUTPUT_DIR,
        help="Directory containing Stage 01 lemmas.tsv.",
    )
    stage04.add_argument(
        "--stage02-dir",
        type=Path,
        default=STAGE02_OUTPUT_DIR,
        help="Directory containing Stage 02 TSV tables.",
    )
    stage04.add_argument(
        "--stage03a-dir",
        type=Path,
        default=STAGE03A_OUTPUT_DIR,
        help="Directory containing Stage 03a segmentation tables.",
    )
    stage04.add_argument(
        "--stage03b-dir",
        type=Path,
        default=STAGE03B_OUTPUT_DIR,
        help="Directory containing Stage 03b compounds_o.tsv.",
    )
    stage04.add_argument(
        "--stage03c-dir",
        type=Path,
        default=STAGE03C_OUTPUT_DIR,
        help="Directory containing Stage 03c segmentation tables.",
    )
    stage04.add_argument(
        "--output-dir",
        type=Path,
        default=STAGE04_OUTPUT_DIR,
        help="Output directory for stage artifacts.",
    )

    _add_graphs_command(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Run the polmorfex CLI."""
    args = _build_parser().parse_args(argv)
    try:
        args.handler(args)
    except (SourceError, OSError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        raise SystemExit(1) from exc
