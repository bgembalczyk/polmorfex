"""Functions of the ``source_words`` stage."""

import re
import shutil
import time
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import SOURCE_WORDS_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.source_flags import public_source_ids, require_supported
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_CLEANUP_SOURCES,
)
from polmorfex.pipeline.form_cleanup import (
    companion_tables_for,
    deduplicated_lists_for,
    dictionary_columns_for,
    form_deferral_rule_for,
    template_filters_for,
)
from polmorfex.pipeline.form_headers import (
    form_header_rule_for,
)
from polmorfex.pipeline.inflected_cleanup import (
    derived_head_rule_for,
)
from polmorfex.pipeline.singleton_lists import (
    DEDUPLICATE_ROWS,
    DEFERRED_DIRNAME,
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
    table_split_for,
    uniform_list_columns_for,
    unwrapped_labelled_for,
    unwrapped_objects_for,
)
from polmorfex.pipeline.source_words.constants import TSV_SUFFIX
from polmorfex.pipeline.source_words.dataclasses import (
    SourceWordsOptions,
    SourceWordsResult,
)
from polmorfex.pipeline.source_words.registry import RESHAPED
from polmorfex.pipeline.source_words.table_writers import TableWriters
from polmorfex.pipeline.word_extraction import RawSource

if TYPE_CHECKING:
    from collections.abc import Iterator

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


def partition_name(value: str) -> str:
    """Return the name of the table of the rows with a ``value``."""
    name = value.removesuffix(".xml")
    if not name or "/" in name or name.startswith("."):
        msg = f"Cannot name a Stage 00b table after {value!r}"
        raise ValueError(msg)
    return name


def export_table(
    root: Path,
    raw: RawSource,
    table: str,
    files: list[str],
    *,
    public: bool,
) -> dict[str, dict[str, Any]]:
    """Copy the ``table`` of ``files`` to TSVs and summarize them.

    The result has the table, or a table for each value of its
    partition column, in the order of their first rows.
    """
    source = raw.source
    first = raw.files[files[0]][table]
    reshaped = RESHAPED.get(source)
    if reshaped is None:
        columns = list(first["columns"])
        json_list = list(first["json_columns"])
        partition = None
    else:
        columns = reshaped.export_columns(first)
        json_list = reshaped.json_columns(first)
        partition = reshaped.partition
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
    shape_constants = shape_constant_columns_for(source, after_const)
    kept_columns = drop_columns(after_const, (*mapped, *shape_constants))
    companions = companion_tables_for(source, kept_columns)
    main_companion_cols = tuple(
        col for spec, cols in companions if not spec.table_part for col in cols
    )
    active_columns = drop_columns(kept_columns, main_companion_cols)
    required = required_columns_for(source, active_columns)
    self_form_of = self_form_of_check_for(source, active_columns)
    filtered_values = filtered_values_for(source, active_columns)
    filtered_patterns = filtered_value_patterns_for(source, active_columns)
    uniform_lists = uniform_list_columns_for(source, active_columns)
    form_deferral = form_deferral_rule_for(source, active_columns)
    form_header_rule = form_header_rule_for(source, active_columns)
    derived_head_rule = derived_head_rule_for(source, active_columns)
    template_filters = template_filters_for(source, active_columns)
    dedup_groups = deduplicated_lists_for(source, active_columns)
    dictionary_specs = dictionary_columns_for(source, active_columns)
    split = table_split_for(source, active_columns)
    merged = len(files) > 1
    name = Path(first["path"]).with_suffix(TSV_SUFFIX)
    path = root / (Path(source) / name.name if merged else name)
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
        shape_constants=shape_constants,
        filtered_values={k: frozenset(v) for k, v in filtered_values.items()},
        filtered_patterns={
            k: tuple(re.compile(p) for p in pats)
            for k, pats in filtered_patterns.items()
        },
        uniform_lists=uniform_lists,
        form_deferral=form_deferral,
        form_header_rule=form_header_rule,
        derived_head_rule=derived_head_rule,
        template_filters=template_filters,
        clean_etymology=source in ETYMOLOGY_CLEANUP_SOURCES,
        dedup_groups=dedup_groups,
        deduplicate_rows=source in DEDUPLICATE_ROWS,
        companions=companions,
        dictionary_specs=dictionary_specs,
        split=split,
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
        head_exc_writers={},
        head_matched={},
        dedup_removed={},
        dedup_affected={},
        tmpl_filtered_removed={},
        tmpl_filtered_affected={},
        etymology_nodes={},
        etymology_nodes_rows={},
        seen_rows={},
        dropped_dup_rows={},
        companion_writers={},
        dict_writers={},
        dict_ids={},
        mapped_values={},
    )
    with ExitStack() as stack:
        for key, row in table_rows(raw, table, files, reshaped):
            part = partition_name(row[partition]) if partition else table
            target = (
                path.with_name(f"{part}{TSV_SUFFIX}") if partition else path
            )
            writers.write(stack, part, target, row, key)
    base_lifted = reshaped.describe(first) if reshaped else {}
    return {
        part: writers.active_summary(part, base_lifted)
        for part in writers.active
    }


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
    for key, members in groups.items():
        for table in raw.files[members[0]]:
            summaries = export_table(
                root, raw, table, members, public=raw.source in public
            )
            for name, summary in summaries.items():
                tables.setdefault(key, {})[name] = summary
                rows += int(summary["rows"])
                if "deferred_file" in summary:
                    deferred += int(summary["deferred_file"]["rows"])
    return raw.source, tables, rows, deferred


@atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Copy the completed Stage 00a tables as tab-separated tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = load_yaml(
        (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    selected = tuple(dict.fromkeys(opts.sources)) or tuple(
        sorted(raw_summary["tables"])
    )
    require_supported(selected)
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / SUMMARY_FILENAME
    summary: dict[str, Any] = (
        load_yaml(summary_path.read_text(encoding="utf-8"))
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
    summary.pop("pipeline_sources", None)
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
        summary_path,
        len(selected),
        sum(summary["stats"]["per_source"][source] for source in selected),
        round(time.perf_counter() - t0, 2),
        deferred=sum(
            summary["stats"]["deferred_per_source"].get(source, 0)
            for source in selected
        ),
    )
