"""Parser construction and entry point of the polmorfex CLI."""

import argparse
import gc
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

from polmorfex.cli.constants import PATHS_NOTE
from polmorfex.cli.subcommands import (
    add_lexicon_commands,
    add_morph_inventory_command,
    add_run_command,
    add_segmentation_commands,
    add_sync_commands,
)
from polmorfex.sources import SourceError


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
    add_morph_inventory_command(subparsers.add_parser)
    add_run_command(subparsers.add_parser)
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
