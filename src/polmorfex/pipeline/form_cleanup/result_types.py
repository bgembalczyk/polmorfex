"""Named result types of the form cleanup functions."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.form_cleanup.companion_table_spec import (
        CompanionTableSpec,
    )


class FilteredTemplateGroup(NamedTuple):
    """Row with excluded templates dropped and the removed count."""

    row: dict[str, str]
    removed: int


class CompanionTableMatch(NamedTuple):
    """Companion-table spec and the columns matched for one source."""

    spec: CompanionTableSpec
    columns: tuple[str, ...]


class DeduplicatedListGroup(NamedTuple):
    """Row with deduplicated synchronized lists and removed count."""

    row: dict[str, str]
    removed: int


class DeduplicatedRowLists(NamedTuple):
    """Updated row and removed counts by list group."""

    row: dict[str, str]
    removed_by_group: dict[str, int]
