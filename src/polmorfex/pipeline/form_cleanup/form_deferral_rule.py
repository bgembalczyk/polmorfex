"""Rule deferring malformed form items to a separate table."""

from dataclasses import dataclass

from polmorfex.pipeline.form_cleanup.constants import (
    TABLE_HEADER_TAGS,
)


@dataclass(frozen=True, slots=True)
class FormDeferralRule:
    """Rule extracting malformed elements from lifted ``forms.*``."""

    table_name: str
    defer_tag: str
    columns: tuple[str, str, str] = (
        "forms.form",
        "forms.source",
        "forms.tags",
    )
    header_tags: frozenset[str] = TABLE_HEADER_TAGS
