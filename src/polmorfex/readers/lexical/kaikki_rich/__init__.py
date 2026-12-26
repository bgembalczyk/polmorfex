"""What a Kaikki entry says besides its words: senses, templates."""

from polmorfex.readers.lexical.kaikki_rich.dataclasses import ParsedForms
from polmorfex.readers.lexical.kaikki_rich.functions import (
    classify_form_relation,
    extra_fields,
    kaikki_affix_info,
    kaikki_categories,
    kaikki_etymology,
    kaikki_form_analysis,
    kaikki_form_relation,
    kaikki_relations,
    kaikki_senses,
    kaikki_templates,
    parse_kaikki_forms,
    texts,
    words_of,
)
from polmorfex.readers.lexical.kaikki_rich.inflection_table_state import (
    InflectionTableState,
)

__all__ = [
    "InflectionTableState",
    "ParsedForms",
    "classify_form_relation",
    "extra_fields",
    "kaikki_affix_info",
    "kaikki_categories",
    "kaikki_etymology",
    "kaikki_form_analysis",
    "kaikki_form_relation",
    "kaikki_relations",
    "kaikki_senses",
    "kaikki_templates",
    "parse_kaikki_forms",
    "texts",
    "words_of",
]
