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
    ETYMOLOGY_NODE_MODIFIER_REASON,
    UNPARSABLE_ETYMOLOGY_REASON,
    EtymologyNode,
    clean_etymology_row,
    deferred_etymology_modifier_columns,
)
from polmorfex.pipeline.form_cleanup import (
    FormDeferralRule,
    TemplateFilterRule,
    filter_template_group,
    split_deferred_forms,
)
from polmorfex.pipeline.form_headers import (
    FormHeaderRule,
    extract_form_headers,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    KAIKKI_EN_SOURCE,
    PARADIGM_MISMATCH_REASON,
    RECORDS_PART,
    kaikki_en_deferral_hit,
    paradigm_mismatch,
)
from polmorfex.pipeline.nkjp_cleanup import NKJP_SOURCE, token_deferral
from polmorfex.pipeline.obserwatorium_uw_cleanup import (
    UW_REDIRECTS_PART,
    uw_deferral,
    uw_record_row,
    uw_redirect_row,
)
from polmorfex.pipeline.singleton_lists import (
    AMBIGUOUS_MAPPED_REASON,
    DEFERRED_SPLIT_COLUMN_REASON,
    DEFERRED_SPLIT_VALUE_REASON,
    MISSING_REQUIRED_REASON,
    MULTI_ELEMENT_REASON,
    NON_CONSTANT_REASON,
    SELF_FORM_OF_REASON,
    SPARSE_COLUMN_REASON,
    DerivedPrefixSpec,
    DerivedTemplateSpec,
    ShapeConstantSpec,
    TableSplit,
    cell_has_non_null,
    filter_row_values,
    missing_required_hits,
    non_constant_hits,
    self_form_of_hits,
    shape_constant_hits,
    sparse_hits,
    spread_unwrapped_labelled,
    spread_unwrapped_objects,
    unwrap_row,
)
from polmorfex.pipeline.text_cleanup import (
    TextCleanupSpec,
    clean_text_row,
    clear_placeholders,
)
from polmorfex.pipeline.unisegments_cleanup import (
    unisegments_deferral_hit,
)

if TYPE_CHECKING:
    import re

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
    unwrapped: tuple[str, ...]
    unwrapped_depths: dict[str, int]
    unwrapped_objs: dict[str, tuple[str, ...]]
    unwrapped_labelled: dict[str, tuple[str, ...]]
    filtered_values: dict[str, frozenset[str]]
    filtered_patterns: dict[str, tuple[re.Pattern[str], ...]]
    form_deferral: FormDeferralRule | None
    form_header_rule: FormHeaderRule | None
    text_cleanup: TextCleanupSpec | None
    json_columns: frozenset[str]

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
        if self.layout.uw_index is not None:
            return self._uw_deferral(processed)
        if self.files.source == KAIKKI_EN_SOURCE:
            return kaikki_en_deferral_hit(processed, nodes)
        if self.files.source == NKJP_SOURCE and "lemmas" in processed:
            return token_deferral(processed)
        if self.layout.compacts():
            return unisegments_deferral_hit(
                processed, self.layout.active_columns
            )
        return "", ()

    def _is_redirect(self, processed: dict[str, str]) -> bool:
        """Tell whether a UW row is a redirect."""
        split = self.layout.matching_split(processed)
        return bool(split and split.table_name == UW_REDIRECTS_PART)

    def _uw_deferral(
        self, processed: dict[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Run the old UW checks, then the listed conditions."""
        if (index := self.layout.uw_index) is None:
            return "", ()
        redirect = self._is_redirect(processed)
        reason, hits = uw_deferral(processed, index, redirect=redirect)
        if hits or self.layout.uw_listed is None:
            return reason, hits
        _, cells, _ = self.uw_cleaned(processed)
        return self.layout.uw_listed.record_hit(cells, redirect=redirect)

    def uw_cleaned(
        self, processed: dict[str, str]
    ) -> tuple[bool, dict[str, str], dict[str, list[tuple[str, ...]]]]:
        """Return a UW row as it would be written, with long tables."""
        redirect = self._is_redirect(processed)
        row = self.cleaned(processed)
        index = self.layout.uw_index
        if index is None:
            return redirect, row, {}
        if redirect:
            return redirect, uw_redirect_row(row, index)[0], {}
        cells, tables, _ = uw_record_row(row, index)
        return redirect, cells, tables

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

    def prepare_row(
        self,
        row: dict[str, str],
        ccpl_context: CcplTokenContext | None = None,
    ) -> tuple[dict[str, str], str, tuple[str, ...]]:
        """Unwrap, spread objects, and check for deferral triggers."""
        processed, multi_cols = unwrap_row(
            row, self.unwrapped, self.unwrapped_depths
        )
        if multi_cols:
            return row, MULTI_ELEMENT_REASON, multi_cols
        if self.unwrapped_objs:
            processed = spread_unwrapped_objects(
                processed, self.unwrapped_objs
            )
        if self.unwrapped_labelled:
            processed = spread_unwrapped_labelled(
                processed, self.unwrapped_labelled
            )
        reason, defer_cols = self.deferral_trigger(processed, ccpl_context)
        if not defer_cols and self.text_cleanup is not None:
            processed, _ = clear_placeholders(processed, self.text_cleanup)
        matched_split = (
            None if defer_cols else self.layout.matching_split(processed)
        )
        if matched_split is not None:
            reason, defer_cols = self.split_deferral(processed, matched_split)
        if defer_cols:
            return row, reason, defer_cols
        if self.filtered_values or self.filtered_patterns:
            processed = filter_row_values(
                processed, self.filtered_values, self.filtered_patterns
            )
        return processed, "", ()

    def check_post_prepare_deferral(
        self, part: str, processed: dict[str, str]
    ) -> tuple[tuple[EtymologyNode, ...], str, tuple[str, ...]]:
        """Run etymology, derived-prefix, and mapped-column checks."""
        ety_nodes, bad_ety = self.check_etymology(processed)
        if bad_ety:
            return (), UNPARSABLE_ETYMOLOGY_REASON, bad_ety
        if mod_cols := deferred_etymology_modifier_columns(ety_nodes):
            return (), ETYMOLOGY_NODE_MODIFIER_REASON, mod_cols
        reason, hits = self.source_deferral(processed, ety_nodes)
        if hits:
            return (), reason, hits
        if bad_forms := self.paradigm_mismatch(processed):
            return (), PARADIGM_MISMATCH_REASON, bad_forms
        self.validate_derived_prefixes(processed)
        if bad_mapped := self.check_mapped_for_row(part, processed):
            return (), AMBIGUOUS_MAPPED_REASON, bad_mapped
        # Last, so that the counts of the other reasons do not change.
        reason, hits = self.listed_deferral(processed)
        return (() if hits else ety_nodes), reason, hits

    def cleaned(self, processed: dict[str, str]) -> dict[str, str]:
        """Return a row with the text cleanup, which is not counted."""
        row, _ = clean_text_row(
            processed,
            self.text_cleanup,
            set(processed),
            json_cols=set(self.json_columns),
        )
        return row

    def listed_deferral(
        self, processed: dict[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Apply the listed conditions of the source."""
        lists = self.layout.record_lists
        if lists is not None and not self.layout.matching_split(processed):
            return lists.hit(processed)
        if self.layout.listed is None:
            return "", ()
        split = self.layout.matching_split(processed)
        part = split.table_name if split else RECORDS_PART
        return self.layout.listed.record_hit(
            part, self.stored_forms(processed)
        )

    def stored_forms(self, processed: dict[str, str]) -> dict[str, str]:
        """Return the row with the forms which would be written."""
        row = processed
        if self.form_deferral and self.layout.part_has_col(
            RECORDS_PART, "forms.form"
        ):
            row, _ = split_deferred_forms(row, self.form_deferral)
        if self.form_header_rule:
            row, _, _ = extract_form_headers(row, self.form_header_rule)
        return row

    def paradigm_mismatch(self, processed: dict[str, str]) -> tuple[str, ...]:
        """Check a paradigm row as it looks after form cleanup."""
        split = self.layout.matching_split(processed)
        if split is None or not self.layout.is_paradigm(split.table_name):
            return ()
        return paradigm_mismatch(self.stored_forms(processed))
