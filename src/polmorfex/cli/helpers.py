"""Helper functions shared by the CLI modules."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.runner import load_source_config

if TYPE_CHECKING:
    import argparse
    from pathlib import Path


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
