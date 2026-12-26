"""Writers and summary helpers of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.sample_words import (
    in_sample,
)
from polmorfex.pipeline.sense_id import (
    SplitIdSpec,
    expand_column_names,
    expand_row_values,
)
from polmorfex.pipeline.shared_cells import (
    SHARED_CELLS_KEY,
    fold_names,
)
from polmorfex.pipeline.shared_cells import SharedCells as SharedCellsSpec

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class SharedCells:
    """Split-cell storage shared between tables and its sidecar."""

    files: TableFiles
    split_ids: dict[str, SplitIdSpec]
    shared_cells: SharedCellsSpec | None
    shared_writers: dict[str, TableTsvWriter] = field(default_factory=dict)
    shared_ids: dict[tuple[str, ...], str] = field(default_factory=dict)

    def stored_names(self, columns: list[str]) -> list[str]:
        """Return the names of the written ``columns``."""
        names = expand_column_names(columns, self.split_ids)
        if self.shared_cells is None:
            return names
        return fold_names(names, self.shared_cells)

    def stored_values(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        columns: list[str],
        row: dict[str, str],
    ) -> tuple[str, ...]:
        """Return the written cells, storing the shared ones once."""
        values = expand_row_values(columns, row, self.split_ids)
        spec = self.shared_cells
        if spec is None:
            return values
        names = expand_column_names(columns, self.split_ids)
        cells = dict(zip(names, values, strict=True))
        shared = tuple(cells[name] for name in spec.columns)
        number = self.shared_ids.get(shared)
        if number is None:
            number = self.shared_ids[shared] = str(len(self.shared_ids) + 1)
            writer = self.files.sidecar_writer(
                stack,
                self.shared_writers,
                location,
                (spec.table_name, spec.columns),
            )
            if number != str(writer.rows + 1):
                msg = (
                    f"Row {writer.rows + 1} of {spec.table_name!r} would"
                    f" be read as {number!r}"
                )
                raise ValueError(msg)
            word = cells[spec.word_column]
            self.files.write_row(writer, shared, (in_sample([word]), word))
        cells[spec.key_column] = number
        return tuple(cells[name] for name in fold_names(names, spec))

    def apply_shared_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the table of the shared cells."""
        spec = self.shared_cells
        if spec is None or part not in self.shared_writers:
            return
        entry = self.shared_writers[part].summary(self.files.root)
        entry["columns"] = list(spec.columns)
        entry["json_columns"] = [
            name for name in spec.columns if name in summary["json_columns"]
        ]
        entry["key_column"] = spec.key_column
        entry["value_columns"] = list(spec.columns)
        summary[SHARED_CELLS_KEY] = entry
