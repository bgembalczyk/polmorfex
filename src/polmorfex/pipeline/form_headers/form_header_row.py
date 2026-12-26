"""One extracted technical header item from ``forms.*``."""

from dataclasses import dataclass

from polmorfex.core.io import json_text
from polmorfex.pipeline.form_headers.constants import NO_HEADERS_SENTINEL


@dataclass(frozen=True, slots=True)
class FormHeaderRow:
    """One extracted technical header item from ``forms.*``."""

    form_index: int
    form: object
    source: object
    tags: object

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this header entry as a TSV row tuple."""
        if self.form_index == NO_HEADERS_SENTINEL:
            return (
                str(record_row),
                str(NO_HEADERS_SENTINEL),
                "",
                "",
                "",
            )
        tags_val: object = (
            self.tags[0]
            if isinstance(self.tags, list) and len(self.tags) == 1
            else self.tags
        )
        return (
            str(record_row),
            str(self.form_index),
            json_text(self.form),
            json_text(self.source),
            json_text(tags_val),
        )
