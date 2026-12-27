"""The raw source of one source, as Stages 00b and 00c read it."""

import re
import shutil
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.conditional_defaults import conditional_defaults_for
from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.derived_rows import derived_rows_for
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_CLEANUP_SOURCES,
)
from polmorfex.pipeline.form_cleanup import (
    companion_tables_for,
    deduplicated_lists_for,
    dictionary_columns_for,
    form_deferral_rule_for,
    forms_sense_index_rule_for,
    forms_source_rule_for,
    template_filters_for,
)
from polmorfex.pipeline.form_headers import (
    form_header_rule_for,
)
from polmorfex.pipeline.inflected_cleanup import (
    derived_head_rules_for,
)
from polmorfex.pipeline.kaikki_deferral import (
    KaikkiListed,
)
from polmorfex.pipeline.pl_cleanup import (
    PL_CLEANUP_SOURCES,
)
from polmorfex.pipeline.related_cleanup import (
    RELATED_CLEANUP_SOURCES,
    RELATED_SOURCE_COLUMNS,
)
from polmorfex.pipeline.sense_id import (
    expand_column_names,
    split_id_columns_for,
)
from polmorfex.pipeline.shared_cells import shared_cells_for
from polmorfex.pipeline.singleton_lists import (
    COMPACT_BOOL_COLUMNS,
    COMPACT_SENSE_INDEX,
    DEDUPLICATE_ROWS,
    DEFERRED_DIRNAME,
    DERIVED_PREFIX_COLUMNS,
    DERIVED_TEMPLATE_COLUMNS,
    UNQUOTED_JSON_COLUMNS,
    constant_columns_for,
    drop_columns,
    expand_columns,
    expand_labelled_columns,
    filtered_value_patterns_for,
    filtered_values_for,
    mapped_columns_for,
    required_columns_for,
    self_form_of_check_for,
    shape_constant_columns_for,
    singleton_columns_for,
    singleton_depths_for,
    sparse_columns_for,
    table_splits_for,
    uniform_list_columns_for,
    unwrapped_labelled_for,
    unwrapped_objects_for,
)
from polmorfex.pipeline.source_words.exported_source import ExportedSource
from polmorfex.pipeline.source_words.functions import (
    count_listed,
    input_columns,
    list_records,
    row_folder,
    with_synthetic_columns,
)
from polmorfex.pipeline.source_words.hooks import SOURCE_EXPORTS
from polmorfex.pipeline.source_words.registry import reshape_of
from polmorfex.pipeline.source_words.source_row import SourceRow
from polmorfex.pipeline.source_words.table_writers import TableWriters
from polmorfex.pipeline.source_words.table_writers.cell_cleanup import (
    CellCleanup,
)
from polmorfex.pipeline.source_words.table_writers.column_layout import (
    COLUMN_LAYOUTS,
    ColumnLayout,
)
from polmorfex.pipeline.source_words.table_writers.companions import (
    Companions,
)
from polmorfex.pipeline.source_words.table_writers.deferred_forms import (
    DeferredForms,
)
from polmorfex.pipeline.source_words.table_writers.form_exceptions import (
    FormExceptions,
)
from polmorfex.pipeline.source_words.table_writers.form_headers import (
    FormHeaders,
)
from polmorfex.pipeline.source_words.table_writers.list_cleanup import (
    ListCleanup,
)
from polmorfex.pipeline.source_words.table_writers.row_checks import (
    RowChecks,
)
from polmorfex.pipeline.source_words.table_writers.shared_cells import (
    SharedCells,
)
from polmorfex.pipeline.source_words.table_writers.table_files import (
    TableFiles,
)
from polmorfex.pipeline.table_cleanup import TABLE_CLEANERS
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
)
from polmorfex.pipeline.word_extraction.cells import cell_value
from polmorfex.pipeline.word_extraction.native import native_names
from polmorfex.pipeline.word_extraction.raw_records import (
    native_columns,
    read_scattered_rows,
)
from polmorfex.pipeline.word_extraction.record import Record
from polmorfex.pipeline.word_extraction.registry import (
    FILE_ORDER,
    SOURCE_READERS,
)
from polmorfex.pipeline.word_extraction.word_table import WordTable

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from polmorfex.pipeline.source_words.hooks import SourceExport
    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.word_extraction.types import ScatteredRows


@dataclass(frozen=True, slots=True)
class RawSource:
    """The raw export of one source, read from its files."""

    root: Path
    source: str
    files: dict[str, dict[str, dict[str, Any]]]

    def columns(self, table: str) -> tuple[str, ...]:
        """Return the column names of ``table`` across all files."""
        return tuple(
            dict.fromkeys(
                name
                for tables in self.files.values()
                if table in tables
                for name in native_columns(tables[table])
                if name != "dataset"
            )
        )

    def ordered_files(self) -> list[str]:
        """Return the files of the source in its declared order."""
        order = FILE_ORDER.get(self.source, ())
        return sorted(
            self.files,
            key=lambda file: (
                order.index(file) if file in order else len(order)
            ),
        )

    def mergeable(self) -> bool:
        """Tell whether all files of the source have the same tables.

        Files with the same tables, columns and JSON columns are
        written to one table, one file after the other.
        """
        files = list(self.files.values())
        first = files[0]
        return len(files) > 1 and all(
            tables.keys() == first.keys()
            and all(
                tables[name]["columns"] == first[name]["columns"]
                and tables[name]["json_columns"] == first[name]["json_columns"]
                for name in tables
            )
            for tables in files[1:]
        )

    def records(self, table: str) -> Iterator[Record]:
        """Yield the records of ``table``, files in the source order."""
        yield from self.records_in(table, self.ordered_files())

    def scattered_rows(
        self, table: str, files: Sequence[str], key_column: str
    ) -> ScatteredRows:
        """Return the rows of keys whose rows do not stand together."""
        tables = [
            (self.root / raw_table["path"], file, raw_table)
            for file in files
            if (raw_table := self.files[file].get(table)) is not None
        ]
        return read_scattered_rows(tables, key_column)

    def records_in(self, table: str, files: Sequence[str]) -> Iterator[Record]:
        """Yield the records of ``table`` in ``files``, in their order.

        The records come from the ``Record`` factory, one file after
        the other; files without ``table`` are skipped.
        """
        for file in files:
            raw_table = self.files[file].get(table)
            if raw_table is None:
                continue
            path = self.root / raw_table["path"]
            yield from Record.read(path, file, table, raw_table)

    def table_rows(
        self,
        table: str,
        files: list[str],
        reshaped: Reshape | None,
    ) -> Iterator[SourceRow]:
        """Yield the rows of ``table`` of ``files`` with a sample key.

        The rows of one record have the same key. If the rows are
        tokens, their ``sentence`` counts the records over all the
        ``files``.
        """
        if reshaped is None:
            for record in self.records_in(table, files):
                raw_table = self.files[record.file][table]
                if len(record.cells) != len(raw_table["columns"]):
                    msg = (
                        f"Stage 00a row {record.number} of"
                        f" {self.source}/{table} has keys outside its columns"
                    )
                    raise ValueError(msg)
                yield SourceRow(
                    f"{record.file}\t{record.number}", record.cells
                )
            return
        first = self.files[files[0]][table]
        split = reshaped.splitter(first["path"])
        columns = reshaped.columns(first)
        for number, record in enumerate(
            self.records_in(table, files), start=1
        ):
            key = f"{record.file}\t{record.number}"
            for row in reshaped.rows_for(record, number, split, columns):
                yield SourceRow(key, row)

    def export_table(
        self,
        root: Path,
        table: str,
        files: list[str],
        *,
        options: tuple[bool, SourceExport | None] = (False, None),
    ) -> dict[str, dict[str, Any]]:
        """Copy ``table`` of ``files`` to TSVs and summarize them."""
        public, export = options
        source = self.source
        first = self.files[files[0]][table]
        reshaped = reshape_of(source)
        columns, json_list = input_columns(reshaped, first)
        unwrapped = singleton_columns_for(source, columns)
        unwrapped_depths = singleton_depths_for(source, unwrapped)
        unwrapped_objs, unwrapped_labelled = (
            unwrapped_objects_for(source, unwrapped),
            unwrapped_labelled_for(source, unwrapped),
        )
        expanded_columns = expand_labelled_columns(
            expand_columns(columns, unwrapped_objs), unwrapped_labelled
        )
        sparse = sparse_columns_for(source, expanded_columns)
        remaining = drop_columns(expanded_columns, sparse)
        constants = constant_columns_for(source, remaining)
        after_const = drop_columns(remaining, tuple(constants))
        mapped = mapped_columns_for(source, after_const)
        derived_prefixes = {
            target: spec
            for target, spec in DERIVED_PREFIX_COLUMNS.get(source, {}).items()
            if target in after_const and spec.source in after_const
        }
        derived_templates = (
            {
                target: spec
                for target, spec in DERIVED_TEMPLATE_COLUMNS.get(
                    source, {}
                ).items()
                if target in after_const and spec.source in after_const
            }
            if table == "lexical_entries"
            else {}
        )
        shape_constants = shape_constant_columns_for(source, after_const)
        kept_columns = drop_columns(
            after_const,
            (*mapped, *derived_prefixes, *derived_templates, *shape_constants),
        )
        companions = companion_tables_for(source, kept_columns)
        main_companion_cols = tuple(
            col
            for spec, cols in companions
            if not spec.table_part
            for col in cols
        )
        active_columns = drop_columns(kept_columns, main_companion_cols)
        required = required_columns_for(source, kept_columns)
        self_form_of = self_form_of_check_for(source, kept_columns)
        filtered_values = filtered_values_for(source, kept_columns)
        filtered_patterns = filtered_value_patterns_for(source, kept_columns)
        uniform_lists = uniform_list_columns_for(source, active_columns)
        form_deferral = form_deferral_rule_for(source, active_columns)
        form_header_rule = form_header_rule_for(source, active_columns)
        forms_source_rule = forms_source_rule_for(source, active_columns)
        derived_head_rules = derived_head_rules_for(source, active_columns)
        template_filters = template_filters_for(source, active_columns)
        dedup_groups = deduplicated_lists_for(source, kept_columns)
        active_columns = with_synthetic_columns(source, active_columns)
        dictionary_specs = dictionary_columns_for(source, active_columns)
        split_ids = split_id_columns_for(source, active_columns, mapped=mapped)
        name = Path(first["path"]).with_suffix(TSV_SUFFIX)
        path = root / (Path(source) / name.name if len(files) > 1 else name)
        encoder = (
            export.encoder(
                (root, path.parent), table, active_columns, public=public
            )
            if export
            else None
        )
        compact_index = COMPACT_SENSE_INDEX.get(source)
        layout = COLUMN_LAYOUTS.get(source, ColumnLayout)(
            active_columns=active_columns,
            sparse=sparse,
            constants=constants,
            derived_head_rules=derived_head_rules,
            companions=companions,
            dictionary_specs=dictionary_specs,
            splits={
                s.table_name: s
                for s in table_splits_for(source, active_columns)
            },
            source=source,
            clean_etymology=source in ETYMOLOGY_CLEANUP_SOURCES,
            clean_related=(
                source in RELATED_CLEANUP_SOURCES
                and set(RELATED_SOURCE_COLUMNS) <= set(active_columns)
            ),
            clean_pl_etymology=(
                source in PL_CLEANUP_SOURCES
                and {"etymology_texts", "etymology_links"}
                <= set(active_columns)
            ),
            forms_source_rule=forms_source_rule,
            forms_sense_index_rule=forms_sense_index_rule_for(
                source, active_columns
            ),
            cleaner=(
                factory(
                    record.cells for record in self.records_in(table, files)
                )
                if (factory := TABLE_CLEANERS.get(source)) is not None
                else None
            ),
        )
        table_files = TableFiles(
            root=root, source=source, public=public, layout=layout
        )
        checks = RowChecks(
            files=table_files,
            layout=layout,
            self_form_of=self_form_of,
            required=required,
            shape_constants=shape_constants,
            template_filters=template_filters,
            derived_prefixes=derived_prefixes,
            derived_templates=derived_templates,
            mapped=mapped,
            mapped_values={},
            unwrapped=unwrapped,
            unwrapped_depths=unwrapped_depths,
            unwrapped_objs=unwrapped_objs,
            unwrapped_labelled=unwrapped_labelled,
            filtered_values={
                k: frozenset(v) for k, v in filtered_values.items()
            },
            filtered_patterns={
                k: tuple(re.compile(p) for p in pats)
                for k, pats in filtered_patterns.items()
            },
            form_deferral=form_deferral,
            form_header_rule=form_header_rule,
            text_cleanup=TEXT_CLEANUP_SPECS.get(source),
            json_columns=frozenset(json_list),
        )
        list_records(
            checks,
            split_ids,
            encoder,
            lambda: self.table_rows(table, files, reshaped),
        )
        count_listed(
            KaikkiListed(source, split_ids, dedup_groups, compact_index),
            checks,
            self.table_rows(table, files, reshaped),
        )
        shared = SharedCells(
            files=table_files,
            split_ids=split_ids,
            shared_cells=shared_cells_for(
                source, expand_column_names(active_columns, split_ids)
            ),
        )
        writers = TableWriters(
            files=table_files,
            checks=checks,
            columns=columns,
            layout=layout,
            json_columns=json_list,
            cells=CellCleanup(
                layout=layout,
                json_columns=json_list,
                text_cleanup=TEXT_CLEANUP_SPECS.get(source),
                files=table_files,
                compact_bools=tuple(
                    c
                    for c in COMPACT_BOOL_COLUMNS.get(source, ())
                    if c in kept_columns
                ),
                unquoted_json=tuple(
                    c
                    for c in UNQUOTED_JSON_COLUMNS.get(source, ())
                    if c in kept_columns
                ),
                conditional_defaults=conditional_defaults_for(
                    source, active_columns
                ),
                compact_sense_index=(
                    compact_index
                    if compact_index is not None
                    and compact_index.column in active_columns
                    else None
                ),
                clean_pl_forms=(
                    source in PL_CLEANUP_SOURCES
                    and "forms.form" in active_columns
                ),
            ),
            list_cleanup=ListCleanup(
                columns=columns,
                layout=layout,
                template_filters=template_filters,
                dedup_groups=dedup_groups,
            ),
            uniform_lists=uniform_lists,
            encoder=encoder,
            # A row folder drops the duplicates itself, before folding.
            deduplicate_rows=(
                source in DEDUPLICATE_ROWS
                and derived_rows_for(source, columns) is None
            ),
            row_folder=row_folder(
                self, table, files, columns, layout.record_lists
            ),
            shared=shared,
            companions=Companions(
                files=table_files, layout=layout, shared=shared
            ),
            form_deferred=DeferredForms(files=table_files, layout=layout),
            form_exceptions=FormExceptions(files=table_files, layout=layout),
            headers=FormHeaders(
                files=table_files, form_header_rule=form_header_rule
            ),
            active={},
            derived_exceptions={},
        )
        with ExitStack() as stack:
            writers.write_rows(stack, self, (table, files, path), reshaped)
        writers.etymology_sidecars.finalize_etymology_nodes()
        return writers.collect_summaries(
            reshaped.describe(first) if reshaped else {}
        )

    def export_source(
        self,
        root: Path,
        public: frozenset[str],
    ) -> ExportedSource:
        """Copy every table of one source and return its summary."""
        shutil.rmtree(root / self.source, ignore_errors=True)
        shutil.rmtree(
            root / DEFERRED_DIRNAME / self.source, ignore_errors=True
        )
        tables: dict[str, dict[str, dict[str, Any]]] = {}
        rows = 0
        deferred = 0
        files = self.ordered_files()
        if self.mergeable():
            groups = {self.source: files}
        else:
            groups = {file: [file] for file in files}
        is_public = self.source in public
        factory = SOURCE_EXPORTS.get(self.source)
        export = factory() if factory else None
        for key, members in groups.items():
            for table in self.files[members[0]]:
                summaries = self.export_table(
                    root,
                    table,
                    members,
                    options=(is_public, export),
                )
                for name, summary in summaries.items():
                    tables.setdefault(key, {})[name] = summary
                    rows += int(summary["rows"])
                    if "deferred_file" in summary:
                        deferred += int(summary["deferred_file"]["rows"])
        if export is not None:
            export.finish(root, tables, public=is_public)
        return ExportedSource(self.source, tables, rows, deferred)

    def extract_words(self, directory: Path) -> Path:
        """Write the word table of this source into ``directory``.

        The table has one row per word, with the native cells of the
        record it comes from, and is returned as ``words.tsv``.
        """
        with ExitStack() as stack:
            out = WordTable(stack, directory, self.source, public=False)
            SOURCE_READERS[self.source](self, out)
        return directory / "words.tsv"

    def native_words(
        self,
        out: WordTable,
        *,
        fields: tuple[str, ...],
        tables: tuple[str, ...] = ("records",),
        lists: tuple[str, ...] = (),
    ) -> None:
        """Export the words of the ``fields`` and ``lists``.

        The tables to read are the ones named in ``tables``.
        """
        active_tables = tuple(
            name
            for name in tables
            if any(name in ft for ft in self.files.values())
        )
        columns = tuple(
            dict.fromkeys(
                name for name in active_tables for name in self.columns(name)
            )
        )
        out.start(native_names(columns))
        for current in active_tables:
            for record in self.records(current):
                values = record.values_for(columns)
                json_cells = record.file.endswith(
                    (".json", ".jsonl", ".jsonl.gz", ".parquet")
                )
                emitted = False
                for field in fields:
                    word = cell_value(
                        record.cells.get(field, ""), json_cell=json_cells
                    )
                    words = (
                        re.split(r"[/,;]", word) if field in lists else [word]
                    )
                    for value in words:
                        # Separators belong to the source's list syntax.
                        item = value.strip() if field in lists else value
                        if item and (field not in lists or item != "-"):
                            out.write(item, record, field, values)
                            emitted = True
                if not emitted:
                    out.write("", record, fields[0], values)
