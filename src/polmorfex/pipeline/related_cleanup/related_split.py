"""Split class of the Kaikki PL related cleanup package."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.pl_cleanup import PlDeferred
    from polmorfex.pipeline.related_cleanup.related_notes import RelatedNotes
    from polmorfex.pipeline.related_cleanup.related_phrase import RelatedPhrase
    from polmorfex.pipeline.related_cleanup.related_row import RelatedRow


@dataclass(slots=True)
class RelatedSplit:
    """The parts into which the ``related.*`` cells of a row split."""

    related: list[RelatedRow]
    phrases: list[RelatedPhrase]
    poorer: int
    collocations: int
    deferred: list[PlDeferred]
    notes: RelatedNotes
    key: str = ""
