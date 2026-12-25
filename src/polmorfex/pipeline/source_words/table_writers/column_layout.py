"""Column layout and split rules of one Stage 00b table."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.form_cleanup import (
        CompanionTableSpec,
        DictionaryColumnSpec,
    )
    from polmorfex.pipeline.inflected_cleanup import DerivedHeadRule
    from polmorfex.pipeline.singleton_lists.table_split import TableSplit


@dataclass(slots=True)
class ColumnLayout:
    """Splits and the per-part column layout of one table."""

    active_columns: list[str]
    sparse: tuple[str, ...]
    constants: dict[str, str]
    derived_head_rules: dict[str, DerivedHeadRule]
    companions: tuple[tuple[CompanionTableSpec, tuple[str, ...]], ...]
    dictionary_specs: tuple[DictionaryColumnSpec, ...]
    splits: dict[str, TableSplit]

    def matching_split(self, row: dict[str, str]) -> TableSplit | None:
        """Return the first matching split rule for ``row``, if any."""
        for spec in self.splits.values():
            if spec.matches(row):
                return spec
        return None

    def sidecar_name(self, part: str, base_name: str) -> str:
        """Prefix sidecar filename for split sub-tables."""
        if part in self.splits:
            return f"{part}_{base_name}"
        return base_name

    def part_has_col(self, part: str, col: str) -> bool:
        """Return whether ``col`` belongs to ``part`` before drops."""
        if col not in self.active_columns:
            return False
        if split := self.splits.get(part):
            return (
                col not in split.empty_columns
                and col not in split.defer_non_null_columns
            )
        return True

    def companions_for(
        self, part: str
    ) -> tuple[tuple[CompanionTableSpec, tuple[str, ...]], ...]:
        """Return companion table specs applicable to ``part``."""
        if part in self.splits:
            return tuple(
                item for item in self.companions if item[0].table_part == part
            )
        return tuple(
            item for item in self.companions if not item[0].table_part
        )

    def constants_for(self, part: str) -> dict[str, str]:
        """Return constant columns applicable to ``part``."""
        merged = dict(self.constants)
        if split := self.splits.get(part):
            merged.update(split.constant_columns)
        return merged

    def dict_specs_for(self, part: str) -> tuple[DictionaryColumnSpec, ...]:
        """Return dictionary specs applicable to ``part``."""
        if part in self.splits:
            return tuple(
                s
                for s in self.dictionary_specs
                if s.table_part == part or s.share_with_splits
            )
        return tuple(s for s in self.dictionary_specs if not s.table_part)

    def derived_head_cols_for(self, part: str) -> tuple[str, ...]:
        """Return omitted derived head-template columns."""
        if rule := self.derived_head_rules.get(part):
            return rule.columns
        return ()

    def omitted_for(self, part: str) -> tuple[str, ...]:
        """Return all omitted columns for ``part``."""
        if split := self.splits.get(part):
            return (
                *self.sparse,
                *split.empty_columns,
                *split.defer_non_null_columns,
            )
        return self.sparse
