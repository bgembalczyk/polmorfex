"""Split-ID spec of the sense-ID package."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.sense_id.constants import (
    SENSE_ID_RE,
    SENSE_ID_SEPARATOR,
)

if TYPE_CHECKING:
    import re

    from polmorfex.pipeline.sense_id.derived_id_part import DerivedIdPart


@dataclass(frozen=True, slots=True)
class SplitIdSpec:
    """Physical storage and invariants for a hyphen-split column."""

    all_parts: tuple[str, ...]
    stored_parts: tuple[str, ...]
    constants: dict[str, str]
    derived: dict[str, DerivedIdPart]
    separator: str = SENSE_ID_SEPARATOR
    pattern: re.Pattern[str] = SENSE_ID_RE
    optional_parts: tuple[str, ...] = ()
    json_encoded: bool = True

    def metadata(self) -> dict[str, Any]:
        """Build ``split_id_columns`` SUMMARY metadata."""
        meta: dict[str, Any] = {
            "columns": list(self.stored_parts),
            "separator": self.separator,
        }
        if self.stored_parts != self.all_parts:
            meta["parts"] = list(self.all_parts)
        if self.constants:
            meta["constants"] = dict(self.constants)
        if self.derived:
            derived_meta: dict[str, Any] = {}
            for part_col, rule in self.derived.items():
                entry: dict[str, Any] = {"from_column": rule.from_column}
                if rule.replace is not None:
                    entry["replace"] = list(rule.replace)
                derived_meta[part_col] = entry
            meta["derived"] = derived_meta
        if self.optional_parts:
            meta["optional_parts"] = list(self.optional_parts)
        if not self.json_encoded:
            meta["json_encoded"] = False
        return meta
