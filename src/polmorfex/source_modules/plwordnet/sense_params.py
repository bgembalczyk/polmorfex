"""The ``SenseParams`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.source_modules.plwordnet.types import SenseRelation


@dataclass(frozen=True, slots=True)
class SenseParams:
    """Every input of one ``collect_senses`` call."""

    elem: Element
    word: str
    written: str
    origin: Row
    sense_word: dict[str, str]
    sense_text: dict[str, str]
    sense_rels: list[SenseRelation]
    synset_words: dict[str, list[str]]
    synset_origins: dict[str, Row]
