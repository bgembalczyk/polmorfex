"""Leave out the usual value of a column where another column allows it.

For the rows of some classes (the leading part of ``from_column``) an
empty cell means the default value, and a marker means that the source
has no value. In the other rows an empty cell is just an empty cell.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

CONDITIONAL_DEFAULTS_KEY = "conditional_defaults"


@dataclass(frozen=True, slots=True)
class ConditionalDefault:
    """Default of ``column`` in rows of the given ``classes``."""

    column: str
    from_column: str
    classes: tuple[str, ...]
    default: str
    missing: str = "-"
    separator: str = ":"

    def _applies(self, row: Mapping[str, str]) -> bool:
        """Tell whether ``row`` belongs to one of the classes."""
        head = row[self.from_column].partition(self.separator)[0]
        return head in self.classes

    def encode_into(self, row: dict[str, str]) -> None:
        """Replace the source value of ``row`` with the stored one."""
        value = row[self.column]
        if value == self.missing:
            msg = (
                f"Source value {value!r} of {self.column!r} is reserved"
                f" for a missing value: {row}"
            )
            raise ValueError(msg)
        if self._applies(row):
            if value == self.default:
                row[self.column] = ""
            elif not value:
                row[self.column] = self.missing
        elif value:
            msg = (
                f"Unexpected {self.column!r} for {self.from_column!r}"
                f" outside {', '.join(self.classes)}: {row}"
            )
            raise ValueError(msg)

    def restore_into(self, row: dict[str, str]) -> None:
        """Replace the stored value of ``row`` with the source one."""
        value = row[self.column]
        if value == self.missing:
            row[self.column] = ""
        elif not value and self._applies(row):
            row[self.column] = self.default

    def metadata(self) -> dict[str, Any]:
        """Describe the rule for ``SUMMARY.yaml``."""
        return {
            "from_column": self.from_column,
            "separator": self.separator,
            "classes": list(self.classes),
            "default": self.default,
            "missing": self.missing,
        }


CONDITIONAL_DEFAULTS: SourceRegistry[tuple[ConditionalDefault, ...]] = (
    SourceRegistry("CONDITIONAL_DEFAULTS")
)


def conditional_defaults_for(
    source: str, columns: Sequence[str]
) -> tuple[ConditionalDefault, ...]:
    """Return the rules of ``source`` whose columns are present."""
    return tuple(
        rule
        for rule in CONDITIONAL_DEFAULTS.get(source, ())
        if {rule.column, rule.from_column} <= set(columns)
    )


def encode_defaults(
    rules: Sequence[ConditionalDefault], row: dict[str, str]
) -> None:
    """Leave out the default values of ``row``."""
    for rule in rules:
        rule.encode_into(row)


def load_conditional_defaults(
    summary: Mapping[str, Any],
) -> tuple[ConditionalDefault, ...]:
    """Return the rules written in a table ``summary``."""
    return tuple(
        ConditionalDefault(
            column=column,
            from_column=meta["from_column"],
            classes=tuple(meta["classes"]),
            default=meta["default"],
            missing=meta["missing"],
            separator=meta["separator"],
        )
        for column, meta in summary.get(CONDITIONAL_DEFAULTS_KEY, {}).items()
    )
