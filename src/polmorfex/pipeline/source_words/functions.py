"""Functions of the ``source_words`` stage."""

import re
import shutil
import time
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import SOURCE_WORDS_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import public_source_ids, require_supported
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
    write_plwn_relation_types,
)
from polmorfex.pipeline.plwordnet_writer_base import PLWN_SOURCE
from polmorfex.pipeline.related_cleanup import (
    RELATED_CLEANUP_SOURCES,
    RELATED_SOURCE_COLUMNS,
)
from polmorfex.pipeline.row_compaction import RowCompactor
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
from polmorfex.pipeline.source_words.dataclasses import (
    SourceWordsOptions,
    SourceWordsResult,
)
from polmorfex.pipeline.source_words.registry import reshape_of
from polmorfex.pipeline.source_words.table_writers import TableWriters
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
)
from polmorfex.pipeline.word_extraction import RawSource

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.types import Row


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
    options: tuple[bool, dict[str, str] | None],
) -> PlWordNetSynsetWriter | PlWordNetEntryWriter | None:
    """Create a plWordNet synset or entry writer when applicable."""
    root, directory = location
    source, table = identity
    public, plwn_rel_types = options
    if source != PLWN_SOURCE:
        return None
    rel_map = plwn_rel_types if plwn_rel_types is not None else {}
    col_set = set(active_columns)
    if table == "synsets" and col_set >= PLWN_SYNSET_SOURCE_COLUMNS:
        return PlWordNetSynsetWriter(
            root=root, directory=directory, rel_types=rel_map, public=public
        )
    if table == "lexical_entries" and col_set >= PLWN_ENTRY_SOURCE_COLUMNS:
        return PlWordNetEntryWriter(
            root=root, directory=directory, rel_types=rel_map, public=public
        )
    return None


def _attach_plwn_relation_types(
    root: Path,
    source: str,
    tables: dict[str, dict[str, dict[str, Any]]],
    rel_types: dict[str, str] | None,
    *,
    public: bool,
) -> None:
    """Write shared plWordNet ``relation_types.tsv`` and link it."""
    if not rel_types:
        return
    rt_meta = write_plwn_relation_types(
        root, root / source, rel_types, public=public
    )
    if rt_meta is None:
        return
    for file_tables in tables.values():
        for tbl_meta in file_tables.values():
            for key in (PLWN_SYNSETS_KEY, PLWN_ENTRIES_KEY):
                if key in tbl_meta:
                    tbl_meta[key]["relation_types_file"] = rt_meta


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
        return
    for key, row in rows:
        writers.write(stack, table, path, row, key)
    if writers.row_compactor is not None:
        writers.row_compactor.finish()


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
        spec, columns, raw.scattered_rows(table, files, spec.key_column)
    )


def export_table(
    root: Path,
    raw: RawSource,
    table: str,
    files: list[str],
    *,
    options: tuple[bool, dict[str, str] | None] = (False, None),
) -> dict[str, dict[str, Any]]:
    """Copy the ``table`` of ``files`` to TSVs and summarize them."""
    public, plwn_rel_types = options
    source = raw.source
    first = raw.files[files[0]][table]
    reshaped = reshape_of(source)
    if reshaped is None:
        columns, json_list = (
            list(first["columns"]),
            list(first["json_columns"]),
        )
    else:
        columns, json_list = (
            reshaped.export_columns(first),
            reshaped.json_columns(first),
        )
    unwrapped = singleton_columns_for(source, columns)
    unwrapped_depths = singleton_depths_for(source, unwrapped)
    unwrapped_objs = unwrapped_objects_for(source, unwrapped)
    unwrapped_labelled = unwrapped_labelled_for(source, unwrapped)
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
    splits = {
        s.table_name: s for s in table_splits_for(source, active_columns)
    }
    name = Path(first["path"]).with_suffix(TSV_SUFFIX)
    path = root / (Path(source) / name.name if len(files) > 1 else name)
    plwn_writer = _make_plwn_writer(
        (root, path.parent),
        (source, table),
        active_columns,
        options=options,
    )
    compact_index = COMPACT_SENSE_INDEX.get(source)
    writers = TableWriters(
        root=root,
        source=source,
        columns=columns,
        active_columns=active_columns,
        json_columns=json_list,
        unwrapped=unwrapped,
        unwrapped_depths=unwrapped_depths,
        unwrapped_objs=unwrapped_objs,
        unwrapped_labelled=unwrapped_labelled,
        sparse=sparse,
        required=required,
        self_form_of=self_form_of,
        constants=constants,
        mapped=mapped,
        derived_prefixes=derived_prefixes,
        derived_templates=derived_templates,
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
        shape_constants=shape_constants,
        filtered_values={k: frozenset(v) for k, v in filtered_values.items()},
        filtered_patterns={
            k: tuple(re.compile(p) for p in pats)
            for k, pats in filtered_patterns.items()
        },
        uniform_lists=uniform_lists,
        form_deferral=form_deferral,
        form_header_rule=form_header_rule,
        forms_source_rule=forms_source_rule,
        forms_sense_index_rule=forms_sense_index_rule_for(
            source, active_columns
        ),
        compact_sense_index=(
            compact_index
            if compact_index is not None
            and compact_index.column in active_columns
            else None
        ),
        derived_head_rules=derived_head_rules,
        template_filters=template_filters,
        clean_etymology=source in ETYMOLOGY_CLEANUP_SOURCES,
        clean_related=(
            source in RELATED_CLEANUP_SOURCES
            and set(RELATED_SOURCE_COLUMNS) <= set(active_columns)
        ),
        clean_pl_forms=(
            source in PL_CLEANUP_SOURCES and "forms.form" in active_columns
        ),
        clean_pl_etymology=(
            source in PL_CLEANUP_SOURCES
            and {"etymology_texts", "etymology_links"} <= set(active_columns)
        ),
        plwn_writer=plwn_writer,
        text_cleanup=TEXT_CLEANUP_SPECS.get(source),
        dedup_groups=dedup_groups,
        deduplicate_rows=source in DEDUPLICATE_ROWS,
        companions=companions,
        dictionary_specs=dictionary_specs,
        shared_cells=shared_cells_for(
            source, expand_column_names(active_columns, split_ids)
        ),
        row_folder=_row_folder(raw, table, files, columns),
        conditional_defaults=conditional_defaults_for(source, active_columns),
        split_ids=split_ids,
        splits=splits,
        public=public,
        active={},
        deferred={},
        deferred_by_reason={},
        deferred_by_cols={},
        deferred_forms={},
        deferred_forms_reasons={},
        deferred_forms_rows={},
        form_headers={},
        form_headers_rows={},
        form_headers_standard={},
        forms_source_exc_writers={},
        forms_source_matched={},
        forms_si_exc_writers={},
        forms_si_matched={},
        forms_si_replaced={},
        head_exc_writers={},
        head_matched={},
        dedup_removed={},
        dedup_affected={},
        tmpl_filtered_removed={},
        tmpl_filtered_affected={},
        etymology_nodes={},
        etymology_nodes_rows={},
        etymology_nodes_paths={},
        etymology_nodes_varying={},
        etymology_links={},
        etymology_links_rows={},
        deferred_links={},
        alternatives={},
        long_etymology={},
        inflection_exceptions={},
        related_writers={},
        related_rows_count={},
        related_phrases_writers={},
        related_repeats_writers={},
        related_lists={},
        related_poorer={},
        related_tags_writers={},
        related_tags_ids={},
        related_colloc_writers={},
        colloc_template_writers={},
        colloc_template_ids={},
        related_colloc_affected={},
        related_colloc_items={},
        related_colloc_deferred_writers={},
        related_colloc_deferred_reasons={},
        related_colloc_deferred_by_cols={},
        related_notes={},
        pl_form_stats={},
        pl_ety_writers={},
        pl_ety_rows={},
        pl_ety_link_writers={},
        pl_ety_link_rows={},
        pl_deferred={},
        pl_deferred_reasons={},
        text_cleanup_stats={},
        seen_rows={},
        dropped_dup_rows={},
        companion_writers={},
        dict_writers={},
        derived_exceptions={},
        shared_writers={},
        shared_ids={},
        dict_ids={},
        mapped_values={},
        row_compactor=RowCompactor.of(source, active_columns),
        uw_index=(
            uw_index(record.cells for record in raw.records_in(table, files))
            if source == UW_SOURCE
            else None
        ),
    )
    with ExitStack() as stack:
        _write_table_rows(stack, writers, raw, (table, files, path), reshaped)
    writers.finalize_etymology_nodes()
    base_lifted = reshaped.describe(first) if reshaped else {}
    return _collect_table_summaries(
        writers,
        base_lifted,
        (root, path.parent),
        (plwn_writer, plwn_rel_types),
        public=public,
    )


def _collect_table_summaries(
    writers: TableWriters,
    base_lifted: dict[str, Any],
    location: tuple[Path, Path],
    plwn: tuple[
        PlWordNetSynsetWriter | PlWordNetEntryWriter | None,
        dict[str, str] | None,
    ],
    *,
    public: bool,
) -> dict[str, dict[str, Any]]:
    """Build per-part summary dicts after table export finishes."""
    root, directory = location
    plwn_writer, plwn_rel_types = plwn
    out: dict[str, dict[str, Any]] = {}
    for part in writers.active:
        summary = writers.active_summary(part, base_lifted)
        if plwn_writer is not None:
            rt_meta = (
                write_plwn_relation_types(
                    root, directory, plwn_writer.rel_types, public=public
                )
                if plwn_rel_types is None
                else None
            )
            key = (
                PLWN_SYNSETS_KEY
                if isinstance(plwn_writer, PlWordNetSynsetWriter)
                else PLWN_ENTRIES_KEY
            )
            summary[key] = plwn_writer.summary(rt_meta)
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
    plwn_rel_types: dict[str, str] | None = (
        {} if raw.source == PLWN_SOURCE else None
    )
    for key, members in groups.items():
        for table in raw.files[members[0]]:
            summaries = export_table(
                root,
                raw,
                table,
                members,
                options=(is_public, plwn_rel_types),
            )
            for name, summary in summaries.items():
                tables.setdefault(key, {})[name] = summary
                rows += int(summary["rows"])
                if "deferred_file" in summary:
                    deferred += int(summary["deferred_file"]["rows"])
    _attach_plwn_relation_types(
        root, raw.source, tables, plwn_rel_types, public=is_public
    )
    return raw.source, tables, rows, deferred


@atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Copy the completed Stage 00a tables as tab-separated tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = cast(
        "dict[str, Any]",
        load_yaml(
            (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
        ),
    )
    table_names: Iterable[str] = raw_summary["tables"]
    selected = tuple(dict.fromkeys(opts.sources)) or tuple(sorted(table_names))
    require_supported(selected)
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / SUMMARY_FILENAME
    summary: dict[str, Any] = (
        cast(
            "dict[str, Any]",
            load_yaml(summary_path.read_text(encoding="utf-8")),
        )
        if summary_path.is_file()
        else {
            "stage": SOURCE_WORDS_DIRNAME,
            "description": "Stage 00a tables as tab-separated tables.",
            "tables": {},
            "stats": {
                "per_source": {},
                "total_records": 0,
                "deferred_per_source": {},
                "total_deferred": 0,
            },
        }
    )
    summary["stats"].setdefault("deferred_per_source", {})
    if not opts.sources:
        summary["tables"] = {}
        summary["stats"]["per_source"] = {}
        summary["stats"]["deferred_per_source"] = {}
    public = public_source_ids(opts.sources_dir)
    inputs = [
        RawSource(opts.raw_dir, source, raw_summary["tables"][source])
        for source in selected
    ]
    for source, tables, count, deferred_count in parallel_map(
        partial(export_source, opts.output_dir, public),
        inputs,
        min(len(inputs), worker_count(opts.workers)),
    ):
        summary["tables"][source] = tables
        summary["stats"]["per_source"][source] = count
        if deferred_count:
            summary["stats"]["deferred_per_source"][source] = deferred_count
        else:
            summary["stats"]["deferred_per_source"].pop(source, None)
        summary["stats"]["total_records"] = sum(
            summary["stats"]["per_source"].values()
        )
        summary["stats"]["total_deferred"] = sum(
            summary["stats"]["deferred_per_source"].values()
        )
        summary["tables"] = dict(sorted(summary["tables"].items()))
        summary["stats"]["per_source"] = dict(
            sorted(summary["stats"]["per_source"].items())
        )
        summary["stats"]["deferred_per_source"] = dict(
            sorted(summary["stats"]["deferred_per_source"].items())
        )
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
    return SourceWordsResult(
        summary_path=summary_path,
        sources=len(selected),
        records=sum(
            summary["stats"]["per_source"][source] for source in selected
        ),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        deferred=sum(
            summary["stats"]["deferred_per_source"].get(source, 0)
            for source in selected
        ),
    )
