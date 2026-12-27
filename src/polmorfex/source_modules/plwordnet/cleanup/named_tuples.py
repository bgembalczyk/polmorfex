"""Named result types shared across the plWordNet cleanup modules."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.source_modules.plwordnet.cleanup.plwn_relation import (
        PlwnRelation,
    )


class PlwnSense(NamedTuple):
    """One sense of a learned plWordNet lexical entry."""

    sense_id: str
    synset_id: str
    relations: list[PlwnRelation]
    examples: list[str]


class PlwnEntryHead(NamedTuple):
    """Identity columns of one plWordNet lexical entry row."""

    position: str
    written_form: str
    part_of_speech: str


class ExtractedEntry(NamedTuple):
    """One flattened plWordNet lexical entry row."""

    head: PlwnEntryHead
    senses: list[PlwnSense]


class SynsetRow(NamedTuple):
    """Identity columns of one plWordNet synset row."""

    position: str
    synset_id: str
    ili: str
    pos: str
    definition: str


class ExtractedSynset(NamedTuple):
    """One flattened plWordNet synset row."""

    flat: SynsetRow
    relations: list[PlwnRelation]
    examples: list[str]
