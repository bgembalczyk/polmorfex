"""Row of deferred (malformed) inflection forms."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import json_text

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class DeferredFormRow:
    """One malformed or orphaned form item moved to deferred forms."""

    form_index: int
    form: object
    source: object
    tags: object
    table_tags: str | None
    inflection_template: str | None
    table_class: str | None
    reason: str

    def to_cells(
        self, record_row: int, row: Mapping[str, str]
    ) -> tuple[str, ...]:
        """Format this deferred item as a TSV row tuple."""
        return (
            str(record_row),
            row.get("word", ""),
            row.get("pos", ""),
            row.get("senses.id", ""),
            str(self.form_index),
            json_text(self.form),
            json_text(self.source),
            json_text(self.tags),
            json_text(self.table_tags) if self.table_tags is not None else "",
            (
                json_text(self.inflection_template)
                if self.inflection_template is not None
                else ""
            ),
            (
                json_text(self.table_class)
                if self.table_class is not None
                else ""
            ),
            self.reason,
        )
