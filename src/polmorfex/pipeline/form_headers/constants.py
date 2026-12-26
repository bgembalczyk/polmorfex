"""Constants of the form-headers extraction package."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.form_headers.form_header_rule import (
        FormHeaderRule,
    )

FORM_HEADERS_KEY = "form_table_headers"
FORM_HEADER_COLUMNS: tuple[str, ...] = (
    "record_row",
    "form_index",
    "form",
    "source",
    "tags",
)
FORM_HEADER_JSON_COLUMNS: tuple[str, ...] = (
    "form",
    "source",
    "tags",
)
NO_HEADERS_SENTINEL = -1
DEFAULT_TABLE_TAG = "no-table-tags"
DEFAULT_HEADER_SOURCE = "declension"
DEFAULT_CONJUGATION_SOURCE = "conjugation"
DEFAULT_CONJUGATION_TEMPLATE = "l"
VERB_ASPECT_TABLE_TAGS: dict[str, str] = {
    "impf": "imperfective",
    "pf": "perfective",
}

FORM_HEADER_RULES: SourceRegistry[FormHeaderRule] = SourceRegistry(
    "FORM_HEADER_RULES",
    {},
)

__all__ = [
    "DEFAULT_CONJUGATION_SOURCE",
    "DEFAULT_CONJUGATION_TEMPLATE",
    "DEFAULT_HEADER_SOURCE",
    "DEFAULT_TABLE_TAG",
    "FORM_HEADERS_KEY",
    "FORM_HEADER_COLUMNS",
    "FORM_HEADER_JSON_COLUMNS",
    "FORM_HEADER_RULES",
    "NO_HEADERS_SENTINEL",
    "VERB_ASPECT_TABLE_TAGS",
]
