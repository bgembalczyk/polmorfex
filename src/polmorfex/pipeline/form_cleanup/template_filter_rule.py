"""Rule filtering dictionary-template form items."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TemplateFilterRule:
    """Rule dropping auxiliary templates from synchronized columns."""

    group: str
    name_column: str
    columns: tuple[str, ...]
    excluded_names: frozenset[str]
