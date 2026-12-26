"""Stałe kluczy, kolumn i tablic pakietu ``form_cleanup``."""

DEFERRED_FORMS_KEY = "deferred_forms_file"


DICTIONARY_COLUMNS_KEY = "dictionary_columns"


DEDUPLICATED_LISTS_KEY = "deduplicated_lists"


FILTERED_TEMPLATES_KEY = "filtered_templates"


COMPANION_TABLES_KEY = "companion_tables"


DERIVED_FORMS_SOURCE_KEY = "derived_forms_source"


FORMS_SOURCE_EXCEPTION_TABLE = "forms_source_exceptions"


FORMS_SOURCE_EXCEPTION_COLUMNS: tuple[str, str] = (
    "record_row",
    "forms.source",
)


DERIVED_FORMS_SENSE_INDEX_KEY = "derived_forms_sense_index"


FORMS_SENSE_INDEX_EXCEPTION_TABLE = "forms_sense_index_exceptions"


FORMS_SENSE_INDEX_EXCEPTION_COLUMNS: tuple[str, str] = (
    "record_row",
    "forms.sense_index",
)


FORMS_SOURCE_NULL_TAGS = frozenset({"comparative", "superlative", "dialectal"})


ROW_KEY_COLUMNS = frozenset({"record_row", "inflected_row"})


ERROR_FORM_REASON = "error_unrecognized_form"


ORPHANED_HEADER_REASON = "orphaned_table_header"


TABLE_HEADER_TAGS = frozenset({"table-tags", "inflection-template", "class"})


DEFERRED_FORM_COLUMNS: tuple[str, ...] = (
    "record_row",
    "word",
    "pos",
    "senses.id",
    "form_index",
    "form",
    "source",
    "tags",
    "table_tags",
    "inflection_template",
    "table_class",
    "defer_reason",
)


DEFERRED_FORM_JSON_COLUMNS: tuple[str, ...] = (
    "word",
    "pos",
    "senses.id",
    "form",
    "source",
    "tags",
    "table_tags",
    "inflection_template",
    "table_class",
)


HELPER_ETYMOLOGY_TEMPLATES = frozenset(
    {
        "etydate",
        "glossary",
        "lg",
        "lit",
        "m-g",
        "mdash",
        "nonlemma",
        "ref",
        "yesno",
    }
)


__all__ = [
    "COMPANION_TABLES_KEY",
    "DEDUPLICATED_LISTS_KEY",
    "DEFERRED_FORMS_KEY",
    "DEFERRED_FORM_COLUMNS",
    "DEFERRED_FORM_JSON_COLUMNS",
    "DERIVED_FORMS_SENSE_INDEX_KEY",
    "DERIVED_FORMS_SOURCE_KEY",
    "DICTIONARY_COLUMNS_KEY",
    "ERROR_FORM_REASON",
    "FILTERED_TEMPLATES_KEY",
    "FORMS_SENSE_INDEX_EXCEPTION_COLUMNS",
    "FORMS_SENSE_INDEX_EXCEPTION_TABLE",
    "FORMS_SOURCE_EXCEPTION_COLUMNS",
    "FORMS_SOURCE_EXCEPTION_TABLE",
    "FORMS_SOURCE_NULL_TAGS",
    "HELPER_ETYMOLOGY_TEMPLATES",
    "ORPHANED_HEADER_REASON",
    "ROW_KEY_COLUMNS",
    "TABLE_HEADER_TAGS",
]
