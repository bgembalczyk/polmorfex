"""Tracks inflection-table header context in stage 00b cleanup."""

from dataclasses import dataclass, field


@dataclass(slots=True)
class SectionState:
    """Header context for one inflection table within ``forms.*``."""

    table_tags: str | None = None
    inflection_template: str | None = None
    table_class: str | None = None
    header_indices: list[int] = field(default_factory=list)
    kept_forms: int = 0
    deferred_forms: int = 0
