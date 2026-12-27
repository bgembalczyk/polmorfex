"""Column layout and split rules of one Stage 00b table."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry
from polmorfex.pipeline.kaikki_en_cleanup import (
    ETYMOLOGY_TEMPLATE_COLUMNS,
    HEAD_NAME_COLUMN,
    INFLECTION_TEMPLATE_COLUMN,
    KAIKKI_EN_SOURCE,
    PARADIGM_COLUMNS,
    PARADIGM_PART,
    RECORDS_PART,
)
from polmorfex.pipeline.related_cleanup import RELATED_SOURCE_COLUMNS
from polmorfex.pipeline.row_compaction import ROW_COMPACTIONS
from polmorfex.pipeline.singleton_lists import drop_columns

if TYPE_CHECKING:
    from polmorfex.pipeline.form_cleanup import (
        CompanionTableSpec,
        DictionaryColumnSpec,
        FormsSenseIndexRule,
        FormsSourceRule,
    )
    from polmorfex.pipeline.inflected_cleanup import DerivedHeadRule
    from polmorfex.pipeline.kaikki_deferral import KaikkiListed
    from polmorfex.pipeline.listed_deferral import RecordLists
    from polmorfex.pipeline.row_compaction import RowCompaction
    from polmorfex.pipeline.singleton_lists.table_split import TableSplit
    from polmorfex.pipeline.table_cleanup import TableCleaner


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
    source: str
    clean_etymology: bool
    clean_pl_etymology: bool
    clean_related: bool
    forms_source_rule: FormsSourceRule | None
    forms_sense_index_rule: FormsSenseIndexRule | None
    cleaner: TableCleaner | None = None
    # Set for the sources whose records leave on the user's lists.
    record_lists: RecordLists | None = None
    # Set for the Kaikki sources once their repeats are counted.
    listed: KaikkiListed | None = None

    def compaction(self) -> RowCompaction | None:
        """Return the compaction hook of this table's source."""
        return ROW_COMPACTIONS.get(self.source)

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

    def is_paradigm(self, part: str) -> bool:
        """Return whether ``part`` stores no regular paradigm."""
        return (
            self.source == KAIKKI_EN_SOURCE
            and part == PARADIGM_PART
            and set(PARADIGM_COLUMNS) <= set(self.active_columns)
        )

    def is_records(self, part: str, *columns: str) -> bool:
        """Return whether ``part`` is the records table with them."""
        return (
            self.source == KAIKKI_EN_SOURCE
            and part == RECORDS_PART
            and set(columns) <= set(self.active_columns)
        )

    def strips_head_tags(self, part: str) -> bool:
        """Return whether ``args.1`` tags are left out of ``part``."""
        return self.is_records(part, "senses.tags", "head_templates.args.1")

    def derives_inflection(self, part: str) -> bool:
        """Return whether the inflection template name is derived."""
        return self.is_records(
            part,
            INFLECTION_TEMPLATE_COLUMN,
            "forms.tags",
            "head_templates.args.1",
        )

    def derives_head_name(self, part: str) -> bool:
        """Return whether the head template name is derived."""
        return self.is_records(
            part, HEAD_NAME_COLUMN, "head_templates.args.1", "pos"
        )

    def moves_etymology(self, part: str) -> bool:
        """Return whether templates are stored in their own table."""
        return self.clean_etymology and self.is_records(
            part, *ETYMOLOGY_TEMPLATE_COLUMNS
        )

    def relocated(self, part: str) -> tuple[str, ...]:
        """Return columns still cleaned but not stored in ``part``."""
        columns: list[str] = []
        if self.derives_inflection(part):
            columns.append(INFLECTION_TEMPLATE_COLUMN)
        if self.derives_head_name(part):
            columns.append(HEAD_NAME_COLUMN)
        if self.moves_etymology(part):
            columns.extend(ETYMOLOGY_TEMPLATE_COLUMNS)
        return tuple(columns)

    def derived_elsewhere(self, part: str) -> list[str]:
        """Return columns which other tables or rules restore."""
        dropped = list(self.relocated(part))
        if part not in self.splits:
            dropped.extend(self.derived_head_cols_for(part))
        if self.is_paradigm(part):
            dropped.extend(PARADIGM_COLUMNS)
        return dropped

    def columns_for(self, part: str) -> list[str]:
        """Return active TSV columns for ``part``."""
        return self.cleaned_columns(part, self.kept_columns_for(part))

    def cleaned_columns(self, part: str, columns: list[str]) -> list[str]:
        """Return ``columns`` unchanged for sources without rules."""
        del part
        return columns

    def kept_columns_for(self, part: str) -> list[str]:
        """Return the columns of ``part`` before the table cleanup."""
        dropped = self.derived_elsewhere(part)
        if self.forms_source_rule and self.part_has_col(
            part, self.forms_source_rule.source_column
        ):
            dropped.append(self.forms_source_rule.source_column)
        if self.forms_sense_index_rule and self.part_has_col(
            part, self.forms_sense_index_rule.target_column
        ):
            dropped.append(self.forms_sense_index_rule.target_column)
        if self.clean_etymology and self.part_has_col(part, "etymology_links"):
            dropped.append("etymology_links")
        if self.clean_related:
            dropped.extend(
                col
                for col in RELATED_SOURCE_COLUMNS
                if self.part_has_col(part, col)
            )
        if self.clean_pl_etymology:
            dropped.extend(
                col
                for col in ("etymology_texts", "etymology_links")
                if self.part_has_col(part, col)
            )
        if split := self.splits.get(part):
            comp_cols = tuple(
                col for _, cols in self.companions_for(part) for col in cols
            )
            const_cols = tuple(col for col, _ in split.constant_columns)
            derived_cols = self.derived_head_cols_for(part)
            cols = drop_columns(
                self.active_columns,
                (
                    *split.empty_columns,
                    *split.defer_non_null_columns,
                    *comp_cols,
                    *const_cols,
                    *derived_cols,
                    *dropped,
                ),
            )
            if split.column_order:
                present = set(cols)
                ordered = [c for c in split.column_order if c in present]
                ordered_set = set(ordered)
                ordered.extend(c for c in cols if c not in ordered_set)
                return ordered
            return cols
        if dropped:
            return drop_columns(self.active_columns, tuple(dropped))
        return self.active_columns

    def dedup_available_cols(self, part: str, part_cols: set[str]) -> set[str]:
        """Return columns visible to dedup filtering for ``part``."""
        comp_cols = {
            col for _, cols in self.companions_for(part) for col in cols
        }
        available = part_cols | comp_cols
        if self.clean_etymology and self.part_has_col(part, "etymology_links"):
            available.add("etymology_links")
        if self.forms_sense_index_rule and self.part_has_col(
            part, self.forms_sense_index_rule.target_column
        ):
            available.add(self.forms_sense_index_rule.target_column)
        if self.clean_related:
            available.update(RELATED_SOURCE_COLUMNS)
        if self.clean_pl_etymology:
            available.add("etymology_links")
        return available


COLUMN_LAYOUTS: SourceRegistry[type[ColumnLayout]] = SourceRegistry(
    "COLUMN_LAYOUTS"
)
