"""Constants of the ``relation_tables`` stage."""

from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    flag_columns,
)

INFLECTION_FLAG_COLUMNS = flag_columns(INFLECTION_SOURCES)


INFLECTION_COLUMNS = ["word", "base_lemma", *INFLECTION_FLAG_COLUMNS]


ACTIVE_INFLECTION_COLUMNS = [*INFLECTION_COLUMNS, "nkjp1m_freq", "tags"]


DERIVATION_COLUMNS = [
    "word",
    "base_lemma",
    "morpheme",
    "affix_type",
    "source_pos",
    "target_pos",
]
