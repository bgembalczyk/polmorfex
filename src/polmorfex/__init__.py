"""Polmorfex package and CLI entrypoint."""

import argparse
import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources import SourceError, sync_sources
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as STAGE01_OUTPUT_DIR,
)
from polmorfex.stages.stage01_base_lemmas import (
    build_stage01,
)
from polmorfex.stages.stage02_graphs import (
    DEFAULT_EXPAND_MULTILEVEL,
    DEFAULT_GRAPHS_DIR,
    DEFAULT_SERVE_PORT,
    DEFAULT_TOP_PARADIGMS,
    GraphBuildOptions,
    build_stage02_graphs,
    serve_graphs_directory,
)
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as STAGE02_OUTPUT_DIR,
)
from polmorfex.stages.stage02_word_relations import (
    Stage02Options,
    build_stage02,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

_DEFAULT_SOURCES_DIR = Path("data/sources")
_DEFAULT_DOWNLOADS_DIR = Path("data/downloads")
_MAX_PORT = 65535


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


def _add_stage_args(
    parser: argparse.ArgumentParser,
    default_output: Path,
) -> None:
    parser.add_argument(
        "--sources-dir",
        type=Path,
        default=_DEFAULT_SOURCES_DIR,
        help="Directory containing committed source files.",
    )
    parser.add_argument(
        "--downloads-dir",
        type=Path,
        default=_DEFAULT_DOWNLOADS_DIR,
        help="Directory containing downloaded source files.",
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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polmorfex",
        description="Manage sources and build Polish morphological datasets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for cmd, help_text in (
        ("fetch", "Download external sources and verify all SHA-256 hashes."),
        ("verify", "Verify SHA-256 hashes of declared source files."),
    ):
        sub = subparsers.add_parser(cmd, help=help_text)
        sub.add_argument(
            "--source",
            action="append",
            dest="sources",
            help="Limit operation to one or more source IDs.",
        )
        sub.add_argument(
            "--sources-dir",
            type=Path,
            default=_DEFAULT_SOURCES_DIR,
            help="Directory containing <id>/SOURCE.yaml manifests.",
        )
        sub.add_argument(
            "--downloads-dir",
            type=Path,
            default=_DEFAULT_DOWNLOADS_DIR,
            help="Directory for externally downloaded source files.",
        )

    stage01 = subparsers.add_parser(
        "stage01",
        help="Build Stage 01 dataset of all unique base lemmas.",
    )
    _add_stage_args(stage01, STAGE01_OUTPUT_DIR)

    stage02 = subparsers.add_parser(
        "stage02",
        help=(
            "Build Stage 02 inflection, derivation, and ambiguous tables "
            "from Stage 01 base lemmas."
        ),
    )
    _add_stage_args(stage02, STAGE02_OUTPUT_DIR)
    stage02.add_argument(
        "--stage01-dir",
        type=Path,
        default=STAGE01_OUTPUT_DIR,
        help="Directory containing Stage 01 lemmas.tsv.",
    )

    graphs = subparsers.add_parser(
        "graphs",
        help=(
            "Export GPU-rendered WebGL directed graphs (rustworkx + "
            "ipysigma / Sigma.js) for Stage 02 derivations and inflections."
        ),
    )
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
    graphs.add_argument(
        "--serve",
        action="store_true",
        help="Start a local HTTP server after generating HTML graphs.",
    )
    graphs.add_argument(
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
    return parser


def _run_graphs(args: argparse.Namespace) -> None:
    if not args.serve_only:
        graph_res = build_stage02_graphs(
            GraphBuildOptions(
                stage02_dir=args.stage02_dir,
                output_dir=args.output_dir,
                expand_multilevel=args.expand_multilevel,
                top_paradigms=args.top_paradigms,
                focus_words=tuple(args.words),
            )
        )
        sys.stdout.write(
            f"graphs complete in {graph_res.elapsed_seconds:.2f}s:\n"
            f"  derivations ({graph_res.derivations_nodes} nodes / "
            f"{graph_res.derivations_edges} edges / "
            f"{graph_res.derivations_families} families) -> "
            f"{graph_res.derivations_html}\n"
            f"  inflections ({graph_res.inflections_nodes} nodes / "
            f"{graph_res.inflections_edges} edges, "
            f"{graph_res.inflections_multilevel_total} multi-level total) -> "
            f"{graph_res.inflections_html}\n"
        )
    if args.serve or args.serve_only:
        if not args.output_dir.is_dir():
            sys.stderr.write(
                f"error: graphs directory not found: {args.output_dir}\n"
            )
            raise SystemExit(1)
        serve_graphs_directory(args.output_dir, port=args.port)


def _run(args: argparse.Namespace) -> None:
    if args.command == "stage01":
        result = build_stage01(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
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
        return

    if args.command == "stage02":
        res02 = build_stage02(
            Stage02Options(
                stage01_dir=args.stage01_dir,
                sources_dir=args.sources_dir,
                downloads_dir=args.downloads_dir,
                output_dir=args.output_dir,
            ),
            workers=args.workers,
        )
        sys.stdout.write(
            f"stage02 complete in {res02.elapsed_seconds:.2f}s "
            f"({res02.workers} workers):\n"
            f"  inflections:        {res02.inflection_pairs} -> "
            f"{res02.inflections_path}\n"
            f"  identity_forms:     {res02.identity_forms} -> "
            f"{res02.identity_forms_path}\n"
            f"  derivations:        {res02.derivation_pairs} -> "
            f"{res02.derivations_path}\n"
            f"  ambiguous:          {res02.ambiguous_pairs} -> "
            f"{res02.ambiguous_path}\n"
            f"  deferred morphemes:   {res02.deferred_conflicting_morphemes} "
            f"-> {res02.deferred_morphemes_path}\n"
            f"  deferred pos:         {res02.deferred_conflicting_pos} -> "
            f"{res02.deferred_pos_path}\n"
            f"  deferred multi-lemma: "
            f"{res02.deferred_multi_lemma_inflections} -> "
            f"{res02.deferred_multi_lemma_path}\n"
            f"  summary:              {res02.summary_path}\n"
        )
        return

    if args.command == "graphs":
        _run_graphs(args)
        return

    source_ids = set(args.sources) if args.sources else None
    verify_only = args.command == "verify"
    report = sync_sources(
        args.sources_dir,
        args.downloads_dir,
        source_ids=source_ids,
        verify_only=verify_only,
    )

    for result in report:
        sys.stdout.write(
            f"{result.status}: {result.source_id}/{result.path}\n"
        )
        sys.stdout.flush()


def main(argv: Sequence[str] | None = None) -> None:
    """Run the polmorfex CLI."""
    args = _build_parser().parse_args(argv)
    try:
        _run(args)
    except (SourceError, OSError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        raise SystemExit(1) from exc
