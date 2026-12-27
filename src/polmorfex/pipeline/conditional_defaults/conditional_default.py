"""Conditional-default rule of a source-table column."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping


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

    def metadata(self) -> dict[str, Any]:
        """Describe the rule for ``SUMMARY.yaml``."""
        return {
            "from_column": self.from_column,
            "separator": self.separator,
            "classes": list(self.classes),
            "default": self.default,
            "missing": self.missing,
        }


__all__ = ["ConditionalDefault"]
