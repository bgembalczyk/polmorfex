"""Derived-ID part rule of the sense-ID package."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class DerivedIdPart:
    """Rule deriving a split ID part from another row column."""

    from_column: str
    replace: tuple[str, str] | None = None

    def compute(self, row: Mapping[str, str]) -> str:
        """Compute the expected decoded part string from ``row``."""
        raw = row.get(self.from_column, "")
        if not raw:
            return ""
        text = str(json.loads(raw))
        if self.replace is not None:
            old, new = self.replace
            text = text.replace(old, new)
        return text
