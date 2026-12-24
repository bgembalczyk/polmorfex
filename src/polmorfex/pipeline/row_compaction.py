"""Rows of Stage 00b stored without what their tag already tells.

A source registers a ``RowCompaction``. The rules used are written to
the summary of the table, and ``read_compacted_records`` undoes them
from there, so reading does not depend on the name of the source.
"""

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any, Self

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

DEFAULT_VALUES_KEY = "default_values"


@dataclass(frozen=True, slots=True)
class DefaultValue:
    """The usual value of ``column``, stored as an empty cell.

    It is the default only for the tags whose first field is one of
    ``tag_classes``. There ``missing`` stands for a cell that is empty
    in the source. With other tags an empty cell is just empty.
    """

    column: str
    value: str
    tag_column: str
    tag_classes: tuple[str, ...]
    missing: str = "-"

    def applies_to(self, tag: str) -> bool:
        """Return whether rows with ``tag`` have the default."""
        return tag.partition(":")[0] in self.tag_classes

    def compact(self, value: str, tag: str) -> str:
        """Return the stored cell for ``value`` of the source."""
        if value == self.missing:
            msg = (
                f"Column {self.column!r} has a literal {value!r}, which"
                " is reserved for a missing value"
            )
            raise ValueError(msg)
        if self.applies_to(tag):
            return "" if value == self.value else value or self.missing
        if value:
            msg = f"Unexpected {self.column!r} {value!r} with tag {tag!r}"
            raise ValueError(msg)
        return ""

    def summary(self) -> dict[str, Any]:
        """Return the rule as metadata of the table."""
        entry = asdict(self)
        entry["tag_classes"] = list(self.tag_classes)
        return {entry.pop("column"): entry}

    @classmethod
    def from_summary(cls, summary: Mapping[str, Any]) -> Self:
        """Return the rule stored in the ``summary`` of a table."""
        ((column, entry),) = summary[DEFAULT_VALUES_KEY].items()
        fields = {**entry, "tag_classes": tuple(entry["tag_classes"])}
        return cls(column=column, **fields)


@dataclass(frozen=True, slots=True)
class RowCompaction:
    """The rules that shorten the rows of one source."""

    default: DefaultValue

    @property
    def columns(self) -> tuple[str, ...]:
        """Return the columns that the rules need."""
        return self.default.column, self.default.tag_column


ROW_COMPACTIONS: SourceRegistry[RowCompaction] = SourceRegistry(
    "ROW_COMPACTIONS"
)


class RowCompactor:
    """Shortens the rows of one table while it is written."""

    def __init__(self, rules: RowCompaction) -> None:
        """Start a table with ``rules``."""
        self.rules = rules

    @classmethod
    def of(cls, source: str, columns: Sequence[str]) -> Self | None:
        """Return the compactor of a table with ``columns``, if any."""
        rules = ROW_COMPACTIONS.get(source)
        if rules is None or not set(rules.columns) <= set(columns):
            return None
        return cls(rules)

    def compact(self, row: dict[str, str]) -> dict[str, str]:
        """Return the stored form of ``row``."""
        default = self.rules.default
        value = default.compact(row[default.column], row[default.tag_column])
        return {**row, default.column: value}

    def summary(self) -> dict[str, Any]:
        """Return the metadata from which the rows are restored."""
        return {DEFAULT_VALUES_KEY: self.rules.default.summary()}
