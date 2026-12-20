"""Shared parsers and arguments of the command line."""

import argparse
from pathlib import Path

from polmorfex.cli.helpers import positive_int
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
)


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
