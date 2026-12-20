"""Helper functions shared by the CLI modules."""

import argparse
from functools import partial
from typing import TYPE_CHECKING

from polmorfex.pipeline.runner import load_source_config

if TYPE_CHECKING:
    from pathlib import Path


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
