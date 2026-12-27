"""One extracted technical header item from ``forms.*``."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FormHeaderRow:
    """One extracted technical header item from ``forms.*``."""

    form_index: int
    form: object
    source: object
    tags: object
