"""Helper functions shared by the CLI modules."""

from polmorfex.cli.options import ConfigSelection, SourceSelection
from polmorfex.pipeline.runner import load_source_config


def chosen_sources(
    selection: ConfigSelection | None,
) -> frozenset[str] | None:
    """Return the source ids chosen by ``--config`` or ``--source``."""
    if selection is None:
        return None
    sources = (
        selection.sources if isinstance(selection, SourceSelection) else None
    )
    if selection.config is not None and sources:
        msg = "Use either --config or --source, not both"
        raise ValueError(msg)
    if selection.config is not None:
        return load_source_config(selection.config)
    return frozenset(sources) if sources else None
