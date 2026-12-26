"""Record of the ``word_extraction`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.pipeline.conditional_defaults import (
    CONDITIONAL_DEFAULTS_KEY,
    load_conditional_defaults,
)
from polmorfex.pipeline.constants import TOKEN_RECORD_COLUMN
from polmorfex.pipeline.derived_rows import (
    DERIVED_ROWS_KEY,
    DerivedRowRestorer,
)
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_LINKS_KEY,
    EtymologyLinkMerger,
    EtymologyNodeMerger,
)
from polmorfex.pipeline.form_cleanup import (
    CompanionMerger,
    FormsSenseIndexRestorer,
    FormsSourceRestorer,
    load_column_dictionaries,
)
from polmorfex.pipeline.form_headers import FormHeaderMerger
from polmorfex.pipeline.inflected_cleanup import HeadTemplateRestorer
from polmorfex.pipeline.kaikki_en_cleanup import KaikkiEnFormRestorer
from polmorfex.pipeline.lifted_tables import lifted_columns
from polmorfex.pipeline.obserwatorium_uw_cleanup import UwMerger
from polmorfex.pipeline.pl_cleanup import PlEtymologyMerger
from polmorfex.pipeline.related_cleanup import RelatedMerger
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    compile_split_id_restorer,
)
from polmorfex.pipeline.shared_cells import SharedCellsReader
from polmorfex.pipeline.singleton_lists import MAPPED_COLUMNS_KEY
from polmorfex.pipeline.token_rows import SentenceNumbers, TokenRows
from polmorfex.pipeline.word_extraction.hooks import ROW_RESTORES, RowMerger
from polmorfex.pipeline.word_extraction.raw_records import (
    merge_side_tables,
    native_columns,
    needs_restore_cells,
    parse_jsonl_rows,
    restore_cells,
    restore_ids,
    stored_cells,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.lifted_tables.row import Row


def number_companions(
    position: int,
    cells: Row,
    mergers: Sequence[RowMerger],
) -> None:
    """Call ``number_into`` of every registered row merger."""
    for merger in mergers:
        merger.number_into(position, cells)


def merge_companions(
    position: int,
    cells: Row,
    mergers: Sequence[RowMerger],
) -> None:
    """Call ``merge_into`` of every registered row merger."""
    for merger in mergers:
        merger.merge_into(position, cells)


@dataclass(frozen=True, slots=True)
class Record:
    """One row of a raw source table."""

    file: str
    table: str
    number: int
    cells: Row

    def values_for(self, columns: Sequence[str]) -> tuple[str, ...]:
        """Return the cells of this record for ``columns``."""
        return tuple(self.cells.get(name, "") for name in columns)

    @classmethod
    def read(
        cls,
        path: Path,
        file: str,
        table: str,
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Read the rows of a Stage 00a or 00b table as records."""
        if path.suffix == ".jsonl":
            yield from cls.read_jsonl(path, file, table, summary)
            return
        records = cls.read_tsv(path, file, table, summary)
        if CONDITIONAL_DEFAULTS_KEY in summary:
            records = cls._restore_defaults(records, summary)
        if DERIVED_ROWS_KEY in summary:
            records = cls._restore_derived_rows(records, path, summary)
        yield from records

    @classmethod
    def read_jsonl(
        cls,
        path: Path,
        file: str,
        table: str,
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Read Stage 00a JSONL rows as ``Record``s."""
        with path.open(encoding="utf-8") as handle:
            rows = parse_jsonl_rows(handle, file, summary)
            for number, cells in enumerate(rows, start=1):
                yield Record(file, table, number, cells)

    @classmethod
    def read_tsv(
        cls,
        path: Path,
        file: str,
        table: str,
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Read Stage 00b TSV rows via PyArrow streaming CSV."""
        shared = SharedCellsReader(path, summary)
        header = shared.header
        split_ids = cast(
            "dict[str, Any]", summary.get(SPLIT_ID_COLUMNS_KEY, {})
        )
        id_restorer = (
            compile_split_id_restorer(split_ids) if split_ids else None
        )
        has_lifted = bool(lifted_columns(summary))
        names = native_columns(summary)
        dictionaries = load_column_dictionaries(path, summary)
        companions = CompanionMerger(path, summary)
        uw = UwMerger(path, summary)
        forms_source = FormsSourceRestorer(path, summary)
        forms_sense_index = FormsSenseIndexRestorer(path, summary)
        form_headers = FormHeaderMerger(path, summary)
        etymology_nodes = EtymologyNodeMerger(path, summary)
        etymology_links = EtymologyLinkMerger(path, summary)
        pl_etymology = PlEtymologyMerger(path, summary)
        mergers = [
            cls(path, summary)
            for classes in ROW_RESTORES.values()
            for cls in classes
        ]
        related = RelatedMerger(path, summary)
        head_restorer = HeadTemplateRestorer(path, summary)
        kaikki_forms = KaikkiEnFormRestorer(
            path, summary, dictionaries, etymology_nodes
        )
        restoring = (
            needs_restore_cells(summary, dictionaries, head_restorer)
            or kaikki_forms.decodes
        )
        need_join = has_lifted and (
            restoring
            or bool(summary.get(MAPPED_COLUMNS_KEY))
            or companions.active
            or forms_source.active
            or forms_sense_index.active
            or form_headers.active
            or etymology_nodes.active
            or etymology_links.active
            or pl_etymology.active
            or related.active
            or uw.active
            or kaikki_forms.active
            or bool(split_ids)
            or names != header
        )
        rows = TokenRows.from_summary(summary)
        numbered = rows is not None and rows.numbered
        sentences = SentenceNumbers() if rows and rows.starts else None
        for position, values in enumerate(shared.rows(), start=1):
            raw_cells = stored_cells(header, values, summary, dictionaries)
            if sentences:
                sentences.restore_into(raw_cells)
            restore_ids(raw_cells, position, kaikki_forms, id_restorer)
            merge_side_tables(position, raw_cells, companions, uw)
            number_companions(position, raw_cells, mergers)
            pl_etymology.merge_texts_into(position, raw_cells)
            cells = (
                restore_cells(
                    raw_cells,
                    summary,
                    dictionaries,
                    (kaikki_forms, head_restorer),
                    row_num=position,
                )
                if restoring
                else raw_cells
            )
            if forms_source.active:
                forms_source.restore_into(position, cells)
            forms_sense_index.restore_into(position, cells)
            if form_headers.active:
                form_headers.merge_into(position, cells)
            if etymology_nodes.active:
                etymology_nodes.merge_into(position, cells)
            if etymology_links.active or ETYMOLOGY_LINKS_KEY in summary:
                etymology_links.merge_into(position, cells)
            pl_etymology.merge_links_into(position, cells)
            merge_companions(position, cells, mergers)
            related.merge_into(position, cells)
            out_cells = (
                cells
                if any(m.active for m in mergers) or not need_join
                else cells.join_cells(names, summary)
            )
            yield Record(
                file,
                table,
                int(cells[TOKEN_RECORD_COLUMN]) if numbered else position,
                out_cells,
            )

    @classmethod
    def _restore_defaults(
        cls,
        records: Iterator[Record],
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Put the left out default values back into the records."""
        rules = load_conditional_defaults(summary)
        for record in records:
            for rule in rules:
                rule.restore_into(record.cells)
            yield record

    @classmethod
    def _restore_derived_rows(
        cls,
        records: Iterator[Record],
        path: Path,
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Add the left out derived rows after their base records.

        A derived record has the number of its base row, which is
        the row of the table it comes from.
        """
        restorer = DerivedRowRestorer(path, summary)
        for record in records:
            yield record
            for cells in restorer.rows_of(record.number, record.cells):
                yield Record(record.file, record.table, record.number, cells)
