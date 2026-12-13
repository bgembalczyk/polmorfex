"""Polmorfex package and CLI entrypoint."""

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources import SourceError, sync_sources
from polmorfex.stages.stage01_unique_words import (
    DEFAULT_OUTPUT_DIR,
    Stage01Paths,
    build_stage01,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

_DEFAULT_SOURCES_DIR = Path("data/sources")
_DEFAULT_DOWNLOADS_DIR = Path("data/downloads")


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
        help="Build Stage 01 dataset of all unique words across sources.",
    )
    stage01.add_argument(
        "--sources-dir",
        type=Path,
        default=_DEFAULT_SOURCES_DIR,
        help="Directory containing committed source files.",
    )
    stage01.add_argument(
        "--downloads-dir",
        type=Path,
        default=_DEFAULT_DOWNLOADS_DIR,
        help="Directory containing downloaded source files.",
    )
    stage01.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for words.tsv and SUMMARY.yaml.",
    )
    stage01.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Number of worker processes (defaults to all CPU cores).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """Run the polmorfex CLI."""
    args = _build_parser().parse_args(argv)
    if args.command == "stage01":
        result = build_stage01(
            Stage01Paths(
                sources_dir=args.sources_dir,
                downloads_dir=args.downloads_dir,
                output_dir=args.output_dir,
            ),
            workers=args.workers,
        )
        sys.stdout.write(
            f"Stage 01 complete in {result.elapsed_seconds:.2f}s "
            f"({result.workers} workers): "
            f"{result.total_unique_words} unique words "
            f"({result.total_unique_lower} lowercase) -> "
            f"{result.words_path}\n"
            f"Summary written to {result.summary_path}\n"
        )
        return

    source_ids = set(args.sources) if args.sources else None
    verify_only = args.command == "verify"
    try:
        report = sync_sources(
            args.sources_dir,
            args.downloads_dir,
            source_ids=source_ids,
            verify_only=verify_only,
        )
    except SourceError as exc:
        sys.stderr.write(f"error: {exc}\n")
        raise SystemExit(1) from exc

    for line in report:
        sys.stdout.write(f"{line}\n")
