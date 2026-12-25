"""Checks deciding which processed rows of one table must defer."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    json_text,
)
from polmorfex.pipeline.ccpl_cleanup import (
    CCPL_SOURCE,
    CcplTokenContext,
    ccpl_deferral_hit,
)
from polmorfex.pipeline.etymology_cleanup import (
    EtymologyNode,
    clean_etymology_row,
)
from polmorfex.pipeline.form_cleanup import (
    TemplateFilterRule,
    filter_template_group,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    KAIKKI_EN_SOURCE,
    kaikki_en_deferral_hit,
)
from polmorfex.pipeline.singleton_lists import (
    DEFERRED_SPLIT_COLUMN_REASON,
    DEFERRED_SPLIT_VALUE_REASON,
    MISSING_REQUIRED_REASON,
    NON_CONSTANT_REASON,
    SELF_FORM_OF_REASON,
    SPARSE_COLUMN_REASON,
    DerivedPrefixSpec,
    DerivedTemplateSpec,
    ShapeConstantSpec,
    TableSplit,
    cell_has_non_null,
    missing_required_hits,
    non_constant_hits,
    self_form_of_hits,
    shape_constant_hits,
    sparse_hits,
)
from polmorfex.pipeline.unisegments_cleanup import (
    unisegments_deferral_hit,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class RowChecks:
    """Checks deciding which processed rows of one table must defer."""

    files: TableFiles
    layout: ColumnLayout
    self_form_of: tuple[str, str] | None
    required: tuple[str, ...]
    shape_constants: dict[str, ShapeConstantSpec]
    template_filters: tuple[TemplateFilterRule, ...]
    derived_prefixes: dict[str, DerivedPrefixSpec]
    derived_templates: dict[str, DerivedTemplateSpec]
    mapped: dict[str, str]
    mapped_values: dict[tuple[str, str], dict[str, str]]

    def deferral_trigger(
        self,
        processed: dict[str, str],
        ccpl_context: CcplTokenContext | None = None,
    ) -> tuple[str, tuple[str, ...]]:
        """Return ``(reason, columns)`` if ``processed`` must defer."""
        checks = (
            (SPARSE_COLUMN_REASON, sparse_hits(processed, self.layout.sparse)),
            (
                MISSING_REQUIRED_REASON,
                missing_required_hits(processed, self.required),
            ),
            (
                NON_CONSTANT_REASON,
                non_constant_hits(processed, self.layout.constants),
            ),
            (
                NON_CONSTANT_REASON,
                shape_constant_hits(processed, self.shape_constants),
            ),
            (
                SELF_FORM_OF_REASON,
                self_form_of_hits(processed, self.self_form_of),
            ),
        )
        for reason, hits in checks:
            if hits:
                return reason, hits
        if self.files.source == CCPL_SOURCE:
            return ccpl_deferral_hit(processed, ccpl_context)
        return "", ()

    @staticmethod
    def split_deferral(
        processed: dict[str, str], split: TableSplit
    ) -> tuple[str, tuple[str, ...]]:
        """Check split-level constants, deferred values, and columns."""
        if bad_const := non_constant_hits(
            processed, dict(split.constant_columns)
        ):
            return NON_CONSTANT_REASON, bad_const
        if val_hits := tuple(
            col
            for col, val in split.defer_values
            if processed.get(col, "") == val
        ):
            return DEFERRED_SPLIT_VALUE_REASON, val_hits
        if col_hits := tuple(
            col
            for col in split.defer_non_null_columns
            if cell_has_non_null(processed.get(col, ""))
        ):
            return DEFERRED_SPLIT_COLUMN_REASON, col_hits
        return "", ()

    def source_deferral(
        self, processed: dict[str, str], nodes: tuple[EtymologyNode, ...]
    ) -> tuple[str, tuple[str, ...]]:
        """Run the checks which one source has of its own."""
        if self.files.source == KAIKKI_EN_SOURCE:
            return kaikki_en_deferral_hit(processed, nodes)
        if self.layout.compacts():
            return unisegments_deferral_hit(
                processed, self.layout.active_columns
            )
        return "", ()

    def validate_derived_prefixes(self, processed: dict[str, str]) -> None:
        """Raise if a derived-prefix column violates its rule."""
        for target_col, spec in self.derived_prefixes.items():
            src_val = processed.get(spec.source, "")
            tgt_val = processed.get(target_col, "")
            if not src_val:
                if tgt_val:
                    msg = f"Unexpected {target_col!r}={tgt_val!r}"
                    raise ValueError(msg)
                continue
            expected = json_text(
                str(json.loads(src_val)).split(spec.separator, 1)[0]
            )
            if tgt_val != expected:
                msg = (
                    f"Derived prefix invariant failed for {target_col!r}: "
                    f"got {tgt_val!r}, expected {expected!r}"
                )
                raise ValueError(msg)
        for target_col, tmpl in self.derived_templates.items():
            src_val = processed.get(tmpl.source, "")
            tgt_val = processed.get(target_col, "")
            expected = f"{tmpl.prefix}{src_val}" if src_val else ""
            if tgt_val != expected:
                msg = (
                    f"Derived template invariant failed for {target_col!r}: "
                    f"got {tgt_val!r}, expected {expected!r}"
                )
                raise ValueError(msg)

    def check_mapped_for_row(
        self, part: str, processed: dict[str, str]
    ) -> tuple[str, ...]:
        """Record mapped values for the row's target table part."""
        if not self.mapped:
            return ()
        matched_split = self.layout.matching_split(processed)
        hint = matched_split.table_name if matched_split else part
        return self.record_mapped(hint, processed)

    def record_mapped(self, part: str, row: dict[str, str]) -> tuple[str, ...]:
        """Record ``source -> target`` pairs or report conflicts."""
        conflicts: list[str] = []
        pending: list[tuple[tuple[str, str], str, str]] = []
        for target, src in self.mapped.items():
            src_val = row.get(src, "")
            tgt_val = row.get(target, "")
            if not src_val:
                if tgt_val:
                    conflicts.append(target)
                continue
            key = (part, target)
            mapping = self.mapped_values.get(key)
            if mapping is not None and src_val in mapping:
                if mapping[src_val] != tgt_val:
                    conflicts.append(target)
            else:
                pending.append((key, src_val, tgt_val))
        if conflicts:
            return tuple(conflicts)
        for key, src_val, tgt_val in pending:
            self.mapped_values.setdefault(key, {})[src_val] = tgt_val
        return ()

    def check_etymology(
        self, row: dict[str, str]
    ) -> tuple[tuple[EtymologyNode, ...], tuple[str, ...]]:
        """Parse etymology args and return extracted nodes or errors."""
        if not self.layout.clean_etymology:
            return (), ()
        temp_row = row
        for rule in self.template_filters:
            temp_row, _ = filter_template_group(temp_row, rule)
        _, nodes, bad = clean_etymology_row(temp_row)
        return nodes, bad
