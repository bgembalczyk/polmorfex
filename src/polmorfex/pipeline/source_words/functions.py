"""Functions of the ``source_words`` stage."""

import re
import shutil
from contextlib import ExitStack
from pathlib import Path
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.ccpl_cleanup import (
    CCPL_SOURCE,
    CcplTokenContext,
    ccpl_sentence_contexts,
)
from polmorfex.pipeline.conditional_defaults import conditional_defaults_for
from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.derived_rows import RowFolder, derived_rows_for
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
    KAIKKI_LISTED_SOURCES,
    KaikkiListed,
)
from polmorfex.pipeline.obserwatorium_uw_cleanup import (
    UW_SOURCE,
    uw_index,
)
from polmorfex.pipeline.pl_cleanup import (
    PL_CLEANUP_SOURCES,
)
from polmorfex.pipeline.pl_compaction import PL_SYNTHETIC_COLUMNS
from polmorfex.pipeline.plwordnet_cleanup import (
    PLWN_ENTRIES_KEY,
    PLWN_ENTRY_SOURCE_COLUMNS,
    PLWN_SYNSET_SOURCE_COLUMNS,
    PLWN_SYNSETS_KEY,
    PlWordNetEntryWriter,
    PlWordNetSynsetWriter,
    write_plwn_links,
)
from polmorfex.pipeline.plwordnet_relations import PlwnState
from polmorfex.pipeline.plwordnet_writer_base import PLWN_SOURCE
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
from polmorfex.pipeline.source_words.registry import reshape_of
from polmorfex.pipeline.source_words.table_writers import TableWriters
from polmorfex.pipeline.source_words.table_writers.cell_cleanup import (
    CellCleanup,
)
from polmorfex.pipeline.source_words.table_writers.column_layout import (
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
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.word_extraction import RawSource


def table_rows(
    raw: RawSource,
    table: str,
    files: list[str],
    reshaped: Reshape | None,
) -> Iterator[tuple[str, Row]]:
    """Yield the rows of the ``table`` of ``files`` with a sample key.

    The rows of one record have the same key. If the rows are tokens,
    their ``sentence`` counts the records over all the ``files``.
    """
    if reshaped is None:
        for record in raw.records_in(table, files):
            raw_table = raw.files[record.file][table]
            if len(record.cells) != len(raw_table["columns"]):
                msg = (
                    f"Stage 00a row {record.number} of {raw.source}/{table}"
                    " has keys outside its columns"
                )
                raise ValueError(msg)
            yield f"{record.file}\t{record.number}", record.cells
        return
    first = raw.files[files[0]][table]
    split = reshaped.splitter(first["path"])
    columns = reshaped.columns(first)
    for number, record in enumerate(raw.records_in(table, files), start=1):
        key = f"{record.file}\t{record.number}"
        for row in reshaped.rows_for(record, number, split, columns):
            yield key, row


def _make_plwn_writer(
    location: tuple[Path, Path],
    identity: tuple[str, str],
    active_columns: list[str],
    *,
    options: tuple[bool, PlwnState | None],
) -> PlWordNetSynsetWriter | PlWordNetEntryWriter | None:
    """Create a plWordNet synset or entry writer when applicable."""
    root, directory = location
    source, table = identity
    public, state = options
    if source != PLWN_SOURCE or state is None:
        return None
    col_set = set(active_columns)
    if table == "synsets" and col_set >= PLWN_SYNSET_SOURCE_COLUMNS:
        return PlWordNetSynsetWriter(
            root=root, directory=directory, state=state, public=public
        )
    if table == "lexical_entries" and col_set >= PLWN_ENTRY_SOURCE_COLUMNS:
        return PlWordNetEntryWriter(
            root=root, directory=directory, state=state, public=public
        )
    return None


def _attach_plwn_links(
    root: Path,
    tables: dict[str, dict[str, dict[str, Any]]],
    state: PlwnState,
    *,
    public: bool,
) -> None:
    """Write the plWordNet tables of all rows and link them.

    Each main table also gets the path of the other one.
    """
    entries = write_plwn_links(root, root / PLWN_SOURCE, state, public=public)
    for file_tables in tables.values():
        for table in file_tables.values():
            for key in table.keys() & entries.keys():
                links, deferred = entries[key]
                table[key] |= links | {
                    f"{name}_file": {"path": other["path"]}
                    for name, other in file_tables.items()
                    if other is not table
                }
                table.update(deferred)


def _iter_ccpl_rows(
    raw: RawSource,
    table: str,
    files: list[str],
    reshaped: Reshape,
) -> Iterator[tuple[str, Row, CcplTokenContext]]:
    """Yield CCPL rows paired with sentence-level sequence context."""
    first = raw.files[files[0]][table]
    split = reshaped.splitter(first["path"])
    columns = reshaped.columns(first)
    for number, record in enumerate(raw.records_in(table, files), start=1):
        key = f"{record.file}\t{record.number}"
        sent_rows = list(reshaped.rows_for(record, number, split, columns))
        contexts = ccpl_sentence_contexts(sent_rows)
        for row, ctx in zip(sent_rows, contexts, strict=True):
            yield key, row, ctx


def _write_table_rows(
    stack: ExitStack,
    writers: TableWriters,
    raw: RawSource,
    location: tuple[str, list[str], Path],
    reshaped: Reshape | None,
) -> None:
    """Stream rows of one table into ``writers``."""
    table, files, path = location
    if raw.source == CCPL_SOURCE and reshaped is not None:
        for key, row, ctx in _iter_ccpl_rows(raw, table, files, reshaped):
            writers.ccpl_context = ctx
            writers.write(stack, table, path, row, key)
        return
    rows = table_rows(raw, table, files, reshaped)
    if writers.row_folder is not None:
        for kept in writers.row_folder.fold(rows):
            writers.write_kept(stack, table, path, kept)
        if duplicates := writers.row_folder.duplicates:
            writers.list_cleanup.dropped_dup_rows[table] = duplicates
        return
    for key, row in rows:
        writers.write(stack, table, path, row, key)


def _with_synthetic_columns(source: str, columns: list[str]) -> list[str]:
    """Add the columns that the Kaikki PL compaction fills in."""
    if source in PL_CLEANUP_SOURCES and "forms.form" in columns:
        return [*columns, *PL_SYNTHETIC_COLUMNS]
    return columns


def _row_folder(
    raw: RawSource, table: str, files: list[str], columns: list[str]
) -> RowFolder | None:
    """Prepare the folding of derived rows, if the source has any."""
    spec = derived_rows_for(raw.source, columns)
    if spec is None:
        return None
    return RowFolder(
        spec,
        columns,
        raw.scattered_rows(table, files, spec.key_column),
        deduplicate=raw.source in DEDUPLICATE_ROWS,
    )


def _input_columns(
    reshaped: Reshape | None, first: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Return the columns of the input rows and the JSON ones."""
    if reshaped is None:
        return list(first["columns"]), list(first["json_columns"])
    return reshaped.export_columns(first), reshaped.json_columns(first)


def _count_listed(
    listed: KaikkiListed,
    checks: RowChecks,
    rows: Iterator[tuple[str, Row]],
) -> None:
    """Count the repeats of a Kaikki table before writing it."""
    if listed.source in KAIKKI_LISTED_SOURCES:
        counted = listed.count((row for _, row in rows), checks)
        checks.layout.listed = counted


def export_table(
    root: Path,
    raw: RawSource,
    table: str,
    files: list[str],
    *,
    options: tuple[bool, PlwnState | None] = (False, None),
) -> dict[str, dict[str, Any]]:
    """Copy the ``table`` of ``files`` to TSVs and summarize them."""
    public, _ = options
    source = raw.source
    first = raw.files[files[0]][table]
    reshaped = reshape_of(source)
    columns, json_list = _input_columns(reshaped, first)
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
        col for spec, cols in companions if not spec.table_part for col in cols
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
    active_columns = _with_synthetic_columns(source, active_columns)
    dictionary_specs = dictionary_columns_for(source, active_columns)
    split_ids = split_id_columns_for(source, active_columns, mapped=mapped)
    name = Path(first["path"]).with_suffix(TSV_SUFFIX)
    path = root / (Path(source) / name.name if len(files) > 1 else name)
    plwn_writer = _make_plwn_writer(
        (root, path.parent),
        (source, table),
        active_columns,
        options=options,
    )
    compact_index = COMPACT_SENSE_INDEX.get(source)
    layout = ColumnLayout(
        active_columns=active_columns,
        sparse=sparse,
        constants=constants,
        derived_head_rules=derived_head_rules,
        companions=companions,
        dictionary_specs=dictionary_specs,
        splits={
            s.table_name: s for s in table_splits_for(source, active_columns)
        },
        source=source,
        clean_etymology=source in ETYMOLOGY_CLEANUP_SOURCES,
        clean_related=(
            source in RELATED_CLEANUP_SOURCES
            and set(RELATED_SOURCE_COLUMNS) <= set(active_columns)
        ),
        clean_pl_etymology=(
            source in PL_CLEANUP_SOURCES
            and {"etymology_texts", "etymology_links"} <= set(active_columns)
        ),
        forms_source_rule=forms_source_rule,
        forms_sense_index_rule=forms_sense_index_rule_for(
            source, active_columns
        ),
        uw_index=(
            uw_index(record.cells for record in raw.records_in(table, files))
            if source == UW_SOURCE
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
        filtered_values={k: frozenset(v) for k, v in filtered_values.items()},
        filtered_patterns={
            k: tuple(re.compile(p) for p in pats)
            for k, pats in filtered_patterns.items()
        },
        form_deferral=form_deferral,
        form_header_rule=form_header_rule,
        text_cleanup=TEXT_CLEANUP_SPECS.get(source),
    )
    _count_listed(
        KaikkiListed(source, split_ids, dedup_groups, compact_index),
        checks,
        table_rows(raw, table, files, reshaped),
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
                source in PL_CLEANUP_SOURCES and "forms.form" in active_columns
            ),
        ),
        list_cleanup=ListCleanup(
            columns=columns,
            layout=layout,
            template_filters=template_filters,
            dedup_groups=dedup_groups,
        ),
        uniform_lists=uniform_lists,
        plwn_writer=plwn_writer,
        # A row folder drops the duplicates itself, before folding.
        deduplicate_rows=(
            source in DEDUPLICATE_ROWS
            and derived_rows_for(source, columns) is None
        ),
        row_folder=_row_folder(raw, table, files, columns),
        shared=shared,
        companions=Companions(files=table_files, layout=layout, shared=shared),
        form_deferred=DeferredForms(files=table_files, layout=layout),
        form_exceptions=FormExceptions(files=table_files, layout=layout),
        headers=FormHeaders(
            files=table_files, form_header_rule=form_header_rule
        ),
        active={},
        related_writers={},
        related_rows_count={},
        related_phrases_writers={},
        related_poorer={},
        related_tags_writers={},
        related_tags_ids={},
        related_collocations={},
        related_notes={},
        pl_form_stats={},
        pl_ety_writers={},
        pl_ety_rows={},
        pl_ety_link_writers={},
        pl_ety_link_rows={},
        pl_deferred={},
        pl_deferred_reasons={},
        derived_exceptions={},
    )
    with ExitStack() as stack:
        _write_table_rows(stack, writers, raw, (table, files, path), reshaped)
    writers.etymology_sidecars.finalize_etymology_nodes()
    return _collect_table_summaries(
        writers,
        reshaped.describe(first) if reshaped else {},
        plwn_writer,
    )


def _collect_table_summaries(
    writers: TableWriters,
    base_lifted: dict[str, Any],
    plwn_writer: PlWordNetSynsetWriter | PlWordNetEntryWriter | None,
) -> dict[str, dict[str, Any]]:
    """Build per-part summary dicts after table export finishes."""
    out: dict[str, dict[str, Any]] = {}
    for part in writers.active:
        summary = writers.active_summary(part, base_lifted)
        if plwn_writer is not None:
            key = (
                PLWN_SYNSETS_KEY
                if isinstance(plwn_writer, PlWordNetSynsetWriter)
                else PLWN_ENTRIES_KEY
            )
            summary[key] = plwn_writer.summary()
            summary |= plwn_writer.deferred_summary()
        out[part] = summary
    return out


def export_source(
    root: Path, public: frozenset[str], raw: RawSource
) -> tuple[str, dict[str, dict[str, dict[str, Any]]], int, int]:
    """Copy every table of one source and return its summary."""
    shutil.rmtree(root / raw.source, ignore_errors=True)
    shutil.rmtree(root / DEFERRED_DIRNAME / raw.source, ignore_errors=True)
    tables: dict[str, dict[str, dict[str, Any]]] = {}
    rows = 0
    deferred = 0
    files = raw.ordered_files()
    if raw.mergeable():
        groups = {raw.source: files}
    else:
        groups = {file: [file] for file in files}
    is_public = raw.source in public
    plwn_state = PlwnState() if raw.source == PLWN_SOURCE else None
    for key, members in groups.items():
        for table in raw.files[members[0]]:
            summaries = export_table(
                root,
                raw,
                table,
                members,
                options=(is_public, plwn_state),
            )
            for name, summary in summaries.items():
                tables.setdefault(key, {})[name] = summary
                rows += int(summary["rows"])
                if "deferred_file" in summary:
                    deferred += int(summary["deferred_file"]["rows"])
    if plwn_state is not None:
        _attach_plwn_links(root, tables, plwn_state, public=is_public)
    return raw.source, tables, rows, deferred
