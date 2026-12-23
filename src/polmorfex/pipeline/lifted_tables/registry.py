"""The ``LIFTS`` registry of the ``lifted_tables`` stage."""

from pathlib import PurePath
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.lifted_tables.lift import Lift
    from polmorfex.pipeline.types import Splitter

LIFTS: SourceRegistry[Lift] = SourceRegistry(
    "LIFTS",
    {},
)


def lift_of(source: str, path: str = "") -> Lift:
    """Return the lift of the table at ``path`` of ``source``."""
    lift = LIFTS[source]
    return lift.tables.get(PurePath(path).stem, lift)


def splitter(source: str, path: str = "") -> Splitter:
    """Return the function that splits the rows of a table."""
    return lift_of(source, path).split_cells
