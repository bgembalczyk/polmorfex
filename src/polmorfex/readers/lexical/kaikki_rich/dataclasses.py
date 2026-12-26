"""Data classes of the ``kaikki_rich`` package."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from polmorfex.readers.base.entry import Analysis, Relation, Template


@dataclass(frozen=True, slots=True)
class ParsedForms:
    """Forms of one Kaikki entry: words, phrases and table headers."""

    word_forms: list[tuple[str, dict[str, Any], bool, Analysis, Relation]]
    phrase_analyses: list[Analysis]
    phrase_relations: list[Relation]
    table_templates: tuple[Template, ...]
