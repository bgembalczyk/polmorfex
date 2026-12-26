"""Rule extracting technical table headers from ``forms.*``."""

from dataclasses import dataclass

from polmorfex.pipeline.form_cleanup import TABLE_HEADER_TAGS
from polmorfex.pipeline.form_headers.constants import (
    DEFAULT_HEADER_SOURCE,
    DEFAULT_TABLE_TAG,
)


@dataclass(frozen=True, slots=True)
class FormHeaderRule:
    """Rule extracting technical table headers from ``forms.*``."""

    table_name: str = "form_table_headers"
    template_column: str = "inflection_templates.name"
    columns: tuple[str, str, str] = (
        "forms.form",
        "forms.source",
        "forms.tags",
    )
    header_tags: frozenset[str] = TABLE_HEADER_TAGS
    default_table_tag: str = DEFAULT_TABLE_TAG
    default_source: str = DEFAULT_HEADER_SOURCE
