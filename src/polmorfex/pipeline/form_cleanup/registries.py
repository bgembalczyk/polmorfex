"""Source registries of the ``form_cleanup`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.form_cleanup.companion_table_spec import (
        CompanionTableSpec,
    )
    from polmorfex.pipeline.form_cleanup.dictionary_column_spec import (
        DictionaryColumnSpec,
    )
    from polmorfex.pipeline.form_cleanup.form_deferral_rule import (
        FormDeferralRule,
    )
    from polmorfex.pipeline.form_cleanup.forms_sense_index_rule import (
        FormsSenseIndexRule,
    )
    from polmorfex.pipeline.form_cleanup.forms_source_rule import (
        FormsSourceRule,
    )
    from polmorfex.pipeline.form_cleanup.template_filter_rule import (
        TemplateFilterRule,
    )

FORM_DEFERRAL_RULES: SourceRegistry[FormDeferralRule] = SourceRegistry(
    "FORM_DEFERRAL_RULES",
    {},
)


DICTIONARY_COLUMNS: SourceRegistry[tuple[DictionaryColumnSpec, ...]] = (
    SourceRegistry(
        "DICTIONARY_COLUMNS",
        {},
    )
)


# Lifted list groups whose exact duplicate items (across all active
# columns in the group) are deduplicated, keeping first occurrences.
DEDUPLICATED_LISTS: SourceRegistry[dict[str, tuple[str, ...]]] = (
    SourceRegistry(
        "DEDUPLICATED_LISTS",
        {},
    )
)


TEMPLATE_FILTERS: SourceRegistry[tuple[TemplateFilterRule, ...]] = (
    SourceRegistry(
        "TEMPLATE_FILTERS",
        {},
    )
)


COMPANION_TABLES: SourceRegistry[tuple[CompanionTableSpec, ...]] = (
    SourceRegistry(
        "COMPANION_TABLES",
        {},
    )
)


DERIVED_FORMS_SOURCE_RULES: SourceRegistry[FormsSourceRule] = SourceRegistry(
    "DERIVED_FORMS_SOURCE_RULES",
    {},
)


DERIVED_FORMS_SENSE_INDEX_RULES: SourceRegistry[FormsSenseIndexRule] = (
    SourceRegistry(
        "DERIVED_FORMS_SENSE_INDEX_RULES",
        {},
    )
)


__all__ = [
    "COMPANION_TABLES",
    "DEDUPLICATED_LISTS",
    "DERIVED_FORMS_SENSE_INDEX_RULES",
    "DERIVED_FORMS_SOURCE_RULES",
    "DICTIONARY_COLUMNS",
    "FORM_DEFERRAL_RULES",
    "TEMPLATE_FILTERS",
]
