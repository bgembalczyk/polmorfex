"""Cell restoration and scattered rows of ``word_extraction``."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    escape,
    json_text,
    unescape,
)
from polmorfex.pipeline.constants import (
    SENTENCE_START_COLUMN,
    TOKEN_INDEX_COLUMN,
    TOKEN_RECORD_COLUMN,
)
from polmorfex.pipeline.derived_rows import scattered_lines
from polmorfex.pipeline.etymology_cleanup import ETYMOLOGY_LINKS_KEY
from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DERIVED_FORMS_SENSE_INDEX_KEY,
    DERIVED_FORMS_SOURCE_KEY,
    CompanionMerger,
    LoadedDictionary,
    expand_dictionary_cells,
)
from polmorfex.pipeline.inflected_cleanup import (
    DERIVED_HEAD_TEMPLATES_KEY,
    HeadTemplateRestorer,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    ALTERNATIVES_KEY,
    ETYMOLOGY_TEMPLATES_KEY,
    HEAD_NAME_KEY,
    INFLECTION_TEMPLATE_KEY,
    PARADIGM_KEY,
    KaikkiEnFormRestorer,
)
from polmorfex.pipeline.lifted_tables import (
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.lifted_tables.constants import LISTS_KEY
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.nkjp_cleanup import NKJP_LEMMAS_KEY, restore_lemma
from polmorfex.pipeline.obserwatorium_uw_cleanup import UW_KEY, UwMerger
from polmorfex.pipeline.pl_cleanup import PL_ETYMOLOGY_KEY
from polmorfex.pipeline.pl_compaction import (
    PL_SYNTHETIC_COLUMNS,
    restore_pl_cells,
)
from polmorfex.pipeline.plwordnet_cleanup import (
    PLWN_ENTRIES_KEY,
    PLWN_SYNSETS_KEY,
)
from polmorfex.pipeline.related_cleanup import (
    RELATED_KEY,
    RELATED_SOURCE_COLUMNS,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    collapse_column_names,
)
from polmorfex.pipeline.shared_cells import unfold_names
from polmorfex.pipeline.singleton_lists import (
    COMPACT_BOOL_COLUMNS_KEY,
    COMPACT_SENSE_INDEX_KEY,
    CONSTANT_COLUMNS_KEY,
    DERIVED_PREFIX_COLUMNS_KEY,
    DERIVED_TEMPLATE_COLUMNS_KEY,
    MAPPED_COLUMNS_KEY,
    SHAPE_CONSTANT_COLUMNS_KEY,
    UNIFORM_LISTS_KEY,
    UNQUOTED_JSON_COLUMNS_KEY,
    UNWRAPPED_LABELLED_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
    expand_mapped_cells,
    expand_sense_index_cell,
    expand_shape_constants,
    join_unwrapped_labelled,
    join_unwrapped_objects,
    rewrap_cells,
)
from polmorfex.pipeline.token_rows import TokenRows
from polmorfex.pipeline.unisegments_cleanup import (
    COMPACT_FEATURES_KEY,
    restore_row,
)
from polmorfex.pipeline.word_extraction.constants import RESTORE_CELL_KEYS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence
    from pathlib import Path


def parse_jsonl_rows(
    lines: Iterable[str | bytes], file: str, summary: dict[str, Any]
) -> Iterator[Row]:
    """Return the cells of each of the Stage 00a JSON ``lines``."""
    structured = set(summary["json_columns"])
    defaults = dict.fromkeys(summary["columns"], "")
    for line in lines:
        values = json.loads(line)
        cells = Row(defaults)
        for key, value in values.items():
            cells[key] = (
                json_text(value) if key in structured else escape(str(value))
            )
        if file.endswith(".useg") and "annotation_json" in values:
            annotation = values["annotation_json"]
            cells["annotation_json"] = escape(
                annotation
                if isinstance(annotation, str)
                else json.dumps(annotation, ensure_ascii=False)
            )
        yield cells


def read_scattered_rows(
    tables: Sequence[tuple[Path, str, dict[str, Any]]], key_column: str
) -> dict[str, list[Row]]:
    """Return the rows of the keys that stand in several places.

    ``tables`` are the path, file and summary of Stage 00a tables read
    one after the other.
    """
    found: dict[str, list[Row]] = {}
    described = {path: (file, summary) for path, file, summary in tables}
    for path, line in scattered_lines(tuple(described), key_column):
        for row in parse_jsonl_rows((line,), *described[path]):
            found.setdefault(row[key_column], []).append(row)
    return found


def _restore_derived_prefixes(
    cells: dict[str, str], summary: dict[str, Any]
) -> dict[str, str]:
    """Restore prefix-derived, template-derived, and mapped columns."""
    if derived_templates := summary.get(DERIVED_TEMPLATE_COLUMNS_KEY):
        for target, spec in derived_templates.items():
            src_val = cells.get(str(spec["source"]), "")
            cells[target] = f"{spec['prefix']}{src_val}" if src_val else ""
    derived_prefixes = summary.get(DERIVED_PREFIX_COLUMNS_KEY)
    if not derived_prefixes:
        return cells
    for target, spec in derived_prefixes.items():
        src_val = cells.get(str(spec["source"]), "")
        sep = str(spec.get("separator", ":"))
        cells[target] = (
            json_text(str(json.loads(src_val)).split(sep, 1)[0])
            if src_val
            else ""
        )
    if mapped_cols := summary.get(MAPPED_COLUMNS_KEY):
        return expand_mapped_cells(cells, mapped_cols)
    return cells


def _restore_scalar_cells(
    cells: dict[str, str],
    summary: dict[str, Any],
    dictionaries: dict[str, LoadedDictionary],
) -> dict[str, str]:
    """Restore constants, compact scalars, dicts, and prefix cols."""
    if constants := summary.get(CONSTANT_COLUMNS_KEY):
        cells.update(constants)
    if compact_bools := summary.get(COMPACT_BOOL_COLUMNS_KEY):
        for col in compact_bools:
            cells[col] = "true" if cells.get(col, "") == "1" else "false"
    # A dictionary may hold the plain values of an unquoted column.
    if dictionaries:
        cells = expand_dictionary_cells(cells, dictionaries)
    if unquoted := summary.get(UNQUOTED_JSON_COLUMNS_KEY):
        for col in unquoted:
            if raw := cells.get(col, ""):
                cells[col] = json_text(unescape(raw))
    if lemmas := summary.get(NKJP_LEMMAS_KEY):
        restore_lemma(cells, lemmas)
    return _restore_derived_prefixes(cells, summary)


def restore_cells(
    cells: dict[str, str],
    summary: dict[str, Any],
    dictionaries: dict[str, LoadedDictionary],
    restorers: tuple[KaikkiEnFormRestorer, HeadTemplateRestorer],
    row_num: int,
) -> Row:
    """Apply Stage 00b metadata reversals to one row's cell mapping."""
    kaikki_forms, head_restorer = restorers
    cells = _restore_scalar_cells(cells, summary, dictionaries)
    if kaikki_forms.decodes:
        kaikki_forms.restore_decoded(row_num, cells)
    restore_pl_cells(cells)
    if head_restorer.active:
        head_restorer.restore_into(cells, row_num=row_num)
    list_cols = summary.get(LISTS_KEY, {})
    if unwrapped_objs := summary.get(UNWRAPPED_OBJECTS_KEY):
        cells = join_unwrapped_objects(cells, unwrapped_objs, list_cols)
    if unwrapped_labelled := summary.get(UNWRAPPED_LABELLED_KEY):
        cells = join_unwrapped_labelled(cells, unwrapped_labelled)
    if compact_si := summary.get(COMPACT_SENSE_INDEX_KEY):
        si_col = str(compact_si["column"])
        cells = dict(cells)
        cells[si_col] = expand_sense_index_cell(
            cells.get(si_col, ""), compact_si
        )
    if unwrapped := summary.get(UNWRAPPED_LISTS_KEY):
        cells = rewrap_cells(
            cells,
            unwrapped,
            list_cols,
            summary.get(UNWRAPPED_LIST_DEPTHS_KEY, {}),
        )
    if shape_constants := summary.get(SHAPE_CONSTANT_COLUMNS_KEY):
        cells = expand_shape_constants(cells, shape_constants)
    if summary.get(UNIFORM_LISTS_KEY):
        msg = "Collapsed uniform lists cannot be restored"
        raise ValueError(msg)
    return Row(cells)


def needs_restore_cells(
    summary: dict[str, Any],
    dictionaries: dict[str, LoadedDictionary],
    head_restorer: HeadTemplateRestorer,
) -> bool:
    """Return whether ``restore_cells`` needs to run."""
    return (
        bool(dictionaries)
        or head_restorer.active
        or any(summary.get(key) for key in RESTORE_CELL_KEYS)
    )


def restore_ids(
    cells: dict[str, str],
    position: int,
    kaikki_forms: KaikkiEnFormRestorer,
    restore_ids: Callable[[dict[str, str]], None] | None,
) -> None:
    """Restore split ids, after ``pos`` which they are built from."""
    kaikki_forms.restore_into(position, cells)
    if restore_ids is not None:
        restore_ids(cells)


def merge_side_tables(
    position: int,
    cells: dict[str, str],
    companions: CompanionMerger,
    uw: UwMerger,
) -> None:
    """Join the companion and long tables onto one row."""
    if companions.active:
        companions.merge_into(position, cells)
    uw.merge_into(position, cells)


def stored_cells(
    header: list[str],
    values: tuple[str, ...],
    summary: dict[str, Any],
    dictionaries: dict[str, LoadedDictionary],
) -> Row:
    """Return one row, with compacted and mapped columns rebuilt."""
    cells = Row(zip(header, values, strict=True))
    if compacted := summary.get(COMPACT_FEATURES_KEY):
        cells = Row(restore_row(cells, compacted["restored_columns"]))
    mapped_cols = summary.get(MAPPED_COLUMNS_KEY)
    if mapped_cols and not summary.get(DERIVED_PREFIX_COLUMNS_KEY):
        # A source column may still hold a dictionary id here.
        sources = {str(spec["source"]) for spec in mapped_cols.values()}
        decoded = expand_dictionary_cells(
            cells,
            {k: v for k, v in dictionaries.items() if k in sources},
        )
        mapped = expand_mapped_cells(decoded, mapped_cols)
        cells = Row(cells | {name: mapped[name] for name in mapped_cols})
    return cells


def native_columns(summary: dict[str, Any]) -> list[str]:
    """Return the columns of the records of a Stage 00b table.

    The key columns of a lifted column are one column again. The rows
    of tokens keep their own columns, and are numbered by sentence if
    the table has the sentence number.
    """
    companion_cols = [
        col
        for meta in summary.get(COMPANION_TABLES_KEY, {}).values()
        for col in meta.get("value_columns", ())
    ]
    derived_head_cols = summary.get(DERIVED_HEAD_TEMPLATES_KEY, {}).get(
        "columns", ()
    )
    derived_source_col = summary.get(DERIVED_FORMS_SOURCE_KEY, {}).get(
        "column", ""
    )
    derived_si_col = summary.get(DERIVED_FORMS_SENSE_INDEX_KEY, {}).get(
        "column", ""
    )
    has_ety_links = ETYMOLOGY_LINKS_KEY in summary
    has_pl_ety = PL_ETYMOLOGY_KEY in summary
    has_related = RELATED_KEY in summary
    if PLWN_SYNSETS_KEY in summary:
        return [
            "position",
            "id",
            "record",
            *summary.get(CONSTANT_COLUMNS_KEY, ()),
        ]
    if PLWN_ENTRIES_KEY in summary:
        return [
            "position",
            "written_form",
            "part_of_speech",
            *summary.get(DERIVED_TEMPLATE_COLUMNS_KEY, ()),
            "record",
            *summary.get(CONSTANT_COLUMNS_KEY, ()),
        ]
    uw_meta = summary.get(UW_KEY, {})
    replaced = set(uw_meta.get("replaced_columns", ()))
    stored = summary.get(COMPACT_FEATURES_KEY, {}).get(
        "restored_columns", summary["columns"]
    )
    columns = [
        *collapse_column_names(
            unfold_names(stored, summary),
            summary.get(SPLIT_ID_COLUMNS_KEY, {}),
        ),
        *summary.get(CONSTANT_COLUMNS_KEY, ()),
        *summary.get(MAPPED_COLUMNS_KEY, ()),
        *summary.get(DERIVED_PREFIX_COLUMNS_KEY, ()),
        *summary.get(DERIVED_TEMPLATE_COLUMNS_KEY, ()),
        *summary.get(SHAPE_CONSTANT_COLUMNS_KEY, ()),
        *companion_cols,
        *derived_head_cols,
        *dict.fromkeys(
            (
                *summary.get(PARADIGM_KEY, {}).get("columns", ()),
                *summary.get(ALTERNATIVES_KEY, {}).get("restored_columns", ()),
                *summary.get(ETYMOLOGY_TEMPLATES_KEY, {}).get(
                    "restored_columns", ()
                ),
                *(
                    summary[key]["column"]
                    for key in (INFLECTION_TEMPLATE_KEY, HEAD_NAME_KEY)
                    if key in summary
                ),
            )
        ),
        *([derived_source_col] if derived_source_col else []),
        *([derived_si_col] if derived_si_col else []),
        *(["etymology_links"] if has_ety_links else []),
        *(("etymology_texts", "etymology_links") if has_pl_ety else ()),
        *(RELATED_SOURCE_COLUMNS if has_related else ()),
        *uw_meta.get("restored_columns", ()),
    ]
    columns = [name for name in columns if name not in replaced]
    if rows := TokenRows.from_summary(summary):
        if not rows.starts:
            return columns
        numbers = (TOKEN_RECORD_COLUMN, TOKEN_INDEX_COLUMN)
        return [
            *numbers,
            *(name for name in columns if name != SENTENCE_START_COLUMN),
        ]
    columns = [c for c in columns if c not in PL_SYNTHETIC_COLUMNS]
    return original_columns(columns, lifted_columns(summary))
