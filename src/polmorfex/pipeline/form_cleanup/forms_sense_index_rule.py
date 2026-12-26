"""Rule building the derived forms sense index."""

from dataclasses import dataclass

from polmorfex.pipeline.form_cleanup.constants import (
    FORMS_SENSE_INDEX_EXCEPTION_TABLE,
)


@dataclass(frozen=True, slots=True)
class FormsSenseIndexRule:
    """Derive ``forms.sense_index`` from ``senses.sense_index``."""

    exceptions_table: str = FORMS_SENSE_INDEX_EXCEPTION_TABLE
    target_column: str = "forms.sense_index"
    source_column: str = "senses.sense_index"
    forms_column: str = "forms.form"
