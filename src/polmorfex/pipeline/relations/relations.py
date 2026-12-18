"""The ``Relations`` class."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.relations.types import Outside


class Relations(NamedTuple):
    """What was written, described for the stage summary."""

    table: dict[str, object]
    stats: dict[str, object]
    # Rows to log once the stage has cleared its ``removed`` folder.
    outside: Outside
