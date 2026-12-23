"""Registries of the ``source_words`` stage."""

from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline import lifted_tables
from polmorfex.pipeline.constants import PARTITIONS
from polmorfex.pipeline.source_words.reshape import Reshape

if TYPE_CHECKING:
    from polmorfex.pipeline.token_rows import TokenRows

TOKEN_ROWS: SourceRegistry[TokenRows] = SourceRegistry("TOKEN_ROWS", {})
RESHAPED: SourceRegistry[Reshape] = SourceRegistry(
    "RESHAPED",
    {},
)


@cache
def reshape_of(source: str) -> Reshape | None:
    """Return how the tables of ``source`` are reshaped, if they are."""
    if (explicit := RESHAPED.get(source)) is not None:
        return explicit
    if source not in lifted_tables.LIFTS:
        return None
    return Reshape.lifted(
        source, TOKEN_ROWS.get(source), PARTITIONS.get(source)
    )
