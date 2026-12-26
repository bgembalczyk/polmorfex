"""Named tuples of the ``plwn`` normalizer adapter."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.source_modules.plwordnet.types import SenseRelation


class Collected(NamedTuple):
    """What the entries of plWordNet say of senses and synsets."""

    sense_word: dict[str, str]
    sense_text: dict[str, str]
    sense_rels: list[SenseRelation]
    synset_words: dict[str, list[str]]
    synsets: dict[str, tuple[int, str, Row]]
    synset_origins: dict[str, Row]
