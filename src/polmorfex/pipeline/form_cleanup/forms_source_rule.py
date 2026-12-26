"""Rule building the derived forms source table."""

from dataclasses import dataclass

from polmorfex.pipeline.form_cleanup.constants import (
    FORMS_SOURCE_EXCEPTION_TABLE,
    FORMS_SOURCE_NULL_TAGS,
)


@dataclass(frozen=True, slots=True)
class FormsSourceRule:
    """Rule deriving ``forms.source`` from tags, template and pos."""

    exceptions_table: str = FORMS_SOURCE_EXCEPTION_TABLE
    source_column: str = "forms.source"
    tags_column: str = "forms.tags"
    template_column: str = "inflection_templates.name"
    pos_column: str = "pos"
    null_if_contains: str = "alternative"
    null_if_subset: frozenset[str] = FORMS_SOURCE_NULL_TAGS
    declension_value: str = "declension"
    conjugation_value: str = "conjugation"
