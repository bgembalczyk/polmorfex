"""Dataclasses of the derived-rows package."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.derived_rows.named_tuples import BaseRule


@dataclass(frozen=True, slots=True)
class DerivedFamily:
    """Rules whose derived rows have the tags ``derived_pattern``."""

    name: str
    derived_pattern: str
    rules: tuple[BaseRule, ...]
    strict: bool = False


@dataclass(frozen=True, slots=True)
class DerivedRowsSpec:
    """The families of a source and the columns they work on.

    The rows of one value of ``key_column`` mostly stand together, and
    a derived row always has the same value as its base row.
    """

    form_column: str
    tag_column: str
    key_column: str
    families: tuple[DerivedFamily, ...]


@dataclass(slots=True)
class FamilyStats:
    """What became of the derived rows of one family."""

    left_out: int = 0
    exceptions: int = 0
    without_base: int = 0
