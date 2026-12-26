"""Writers and summary helpers of the ``source_words`` stage."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    json_text,
)
from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.form_cleanup import (
    ROW_KEY_COLUMNS,
    CompanionTableSpec,
)
from polmorfex.pipeline.kaikki_deferral import (
    CATEGORY_TABLE,
    INFLECTED_CATEGORY_TABLE,
    KAIKKI_PL_SOURCE,
    MULTIPLE_CATEGORIES_REASON,
    DeferredCells,
)
from polmorfex.pipeline.kaikki_en_cleanup import KAIKKI_EN_SOURCE
from polmorfex.pipeline.sense_id import (
    expand_column_names,
    expand_row_values,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.shared_cells import (
        SharedCells,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


# Category tables where a row with many categories moves aside: the
# source and table, then the deferred table and its row column.
_SINGLE_CATEGORY = {
    (KAIKKI_PL_SOURCE, CATEGORY_TABLE): (CATEGORY_TABLE, "record_row"),
    (KAIKKI_EN_SOURCE, "inflected_forms_categories"): (
        INFLECTED_CATEGORY_TABLE,
        "inflected_row",
    ),
}


@dataclass(slots=True)
class Companions:
    """Companion tables written next to the split main tables."""

    files: TableFiles
    layout: ColumnLayout
    shared: SharedCells
    companion_writers: dict[tuple[str, str], TableTsvWriter] = field(
        default_factory=dict
    )

    def companion_writer(
        self,
        stack: ExitStack,
        wkey: tuple[str, str],
        active_target: Path,
        spec: CompanionTableSpec,
        comp_cols: list[str],
    ) -> TableTsvWriter:
        """Return the companion writer, opening the table once."""
        if wkey not in self.companion_writers:
            target = active_target.with_name(f"{spec.table_name}{TSV_SUFFIX}")
            self.companion_writers[wkey] = TableTsvWriter.open(
                stack,
                target,
                expand_column_names(comp_cols, self.shared.split_ids),
            )
        return self.companion_writers[wkey]

    def companion_row_key(
        self,
        record_row: int,
        processed: dict[str, str],
        spec: CompanionTableSpec,
    ) -> str:
        """Return the companion key: row number or source cell."""
        return (
            str(record_row)
            if spec.key_column in ROW_KEY_COLUMNS
            else processed.get(spec.key_column, "")
        )

    def write_companions(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> list[DeferredCells]:
        """Write split companion columns linked by row or key.

        Return the listed categories, which the caller moves aside.
        """
        deferred: list[DeferredCells] = []
        part, active_target = location
        record_row, processed = record
        for spec, val_cols in self.layout.companions_for(part):
            empty_vals = {"", spec.default_value}
            if not any(
                processed.get(col, "") not in empty_vals for col in val_cols
            ):
                continue
            wkey = (part, spec.table_name)
            if spec.long_format_column:
                val_col = val_cols[0]
                raw_items = processed.get(val_col, "")
                items = json.loads(raw_items) if raw_items else []
                if not items:
                    continue
                single = _SINGLE_CATEGORY.get(
                    (self.files.source, spec.table_name)
                )
                if (
                    single
                    and len(items) > 1
                    and self.layout.listed is not None
                ):
                    table, column = single
                    deferred.extend(
                        DeferredCells(
                            table,
                            (json_text(item),),
                            MULTIPLE_CATEGORIES_REASON,
                            column,
                        )
                        for item in items
                    )
                    continue
                comp_cols = [spec.key_column, spec.long_format_column]
                writer = self.companion_writer(
                    stack, wkey, active_target, spec, comp_cols
                )
                row_key = self.companion_row_key(record_row, processed, spec)
                for item in items:
                    pair = (row_key, json_text(item))
                    self.files.write_row(writer, pair, sampling)
                continue
            comp_cols = [spec.key_column, *spec.context_columns, *val_cols]
            writer = self.companion_writer(
                stack, wkey, active_target, spec, comp_cols
            )
            row_key = self.companion_row_key(record_row, processed, spec)
            comp_row = {
                spec.key_column: row_key,
                **{c: processed.get(c, "") for c in spec.context_columns},
                **{c: processed.get(c, "") for c in val_cols},
            }
            values = expand_row_values(
                comp_cols, comp_row, self.shared.split_ids
            )
            self.files.write_row(writer, values, sampling)
        return deferred
