"""Reading of Stage 00b tables stored with ``row_compaction``."""

from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    read_columns,
    read_tsv_batches_arrow,
    read_tsv_header,
    str_column,
)
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS_KEY,
    load_column_dictionaries,
    resolve_dictionary_path,
)
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.row_compaction import (
    LEXEMES_KEY,
    ROW_COMPACTION_KEY,
    DefaultValue,
    DerivedRow,
)
from polmorfex.pipeline.singleton_lists import (
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATED_ROWS_KEY,
)
from polmorfex.pipeline.word_extraction.record import Record

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

# What this reader restores, and the keys that need no restoring. The
# general reader handles the other rules, but not together with these.
_SUPPORTED_KEYS = frozenset(
    {
        "path",
        "storage",
        "rows",
        "bytes",
        "columns",
        "json_columns",
        "sample_file",
        "deferred_file",
        CONSTANT_COLUMNS_KEY,
        DEDUPLICATED_ROWS_KEY,
        DICTIONARY_COLUMNS_KEY,
        ROW_COMPACTION_KEY,
    }
)


def is_compacted(summary: dict[str, Any]) -> bool:
    """Return whether the rows of the table need this reader."""
    return ROW_COMPACTION_KEY in summary


def _load_lexemes(
    path: Path, summary: dict[str, Any]
) -> dict[str, tuple[str, ...]]:
    """Return the cells of each lexeme by its id."""
    meta = summary[ROW_COMPACTION_KEY][LEXEMES_KEY]
    lexemes_path = resolve_dictionary_path(path, summary["path"], meta["path"])
    return {
        cells[0]: cells[1:]
        for cells in read_columns(lexemes_path, meta["columns"])
    }


def _load_tags(
    path: Path,
    summary: dict[str, Any],
    default: DefaultValue,
    derived: DerivedRow,
) -> dict[str, tuple[str, str, str]]:
    """Return what the id of each tag stands for.

    This is the tag, the default value of its rows, and the tag of the
    row derived from each of them.
    """
    dictionaries = load_column_dictionaries(path, summary)
    if dictionaries.keys() != {default.tag_column}:
        msg = (
            f"Compacted table {path} needs a dictionary of"
            f" {default.tag_column!r} only"
        )
        raise ValueError(msg)
    tags = {
        key: (
            tag,
            default.value if default.applies_to(tag) else "",
            derived.tag_of(tag),
        )
        for key, tag in dictionaries[default.tag_column].lookup.items()
    }
    return {"": ("", "", ""), **tags}


def _restored_rows(
    path: Path, summary: dict[str, Any], names: list[str]
) -> Iterator[tuple[tuple[str, ...], str]]:
    """Yield the cells of the stored rows, in the order of ``names``.

    With each row comes the tag of the row derived from it, or ``""``.
    The columns of a batch are restored one by one, which takes less
    time than changing every row.
    """
    rules = summary[ROW_COMPACTION_KEY]
    default = DefaultValue.from_metadata(rules)
    tags = _load_tags(path, summary, default, DerivedRow.from_metadata(rules))
    lexemes = _load_lexemes(path, summary)
    lexeme_id, *lexeme_columns = rules[LEXEMES_KEY]["columns"]
    header = read_tsv_header(path)
    for batch in read_tsv_batches_arrow(path, header):
        if not batch.num_rows:
            continue
        columns: dict[str, Sequence[str]] = {
            name: str_column(batch, name) for name in header
        }
        cells = zip(*map(lexemes.__getitem__, columns[lexeme_id]), strict=True)
        columns.update(zip(lexeme_columns, cells, strict=True))
        tag_ids = columns[default.tag_column]
        columns[default.tag_column], usual, derived_tags = zip(
            *map(tags.__getitem__, tag_ids), strict=True
        )
        columns[default.column] = [
            (value if value != default.missing else "") if value else common
            for value, common in zip(
                columns[default.column], usual, strict=True
            )
        ]
        rows = zip(*(columns[name] for name in names), strict=True)
        yield from zip(rows, derived_tags, strict=True)


def read_compacted_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read the rows of a compacted table as the source has them."""
    if unknown := summary.keys() - _SUPPORTED_KEYS:
        msg = f"Compacted table {path} also has {sorted(unknown)}"
        raise ValueError(msg)
    rules = summary[ROW_COMPACTION_KEY]
    derived = DerivedRow.from_metadata(rules)
    names: list[str] = rules[LEXEMES_KEY]["source_columns"]
    constants: dict[str, str] = summary.get(CONSTANT_COLUMNS_KEY, {})
    number = 0
    for values, derived_tag in _restored_rows(path, summary, names):
        cells = Row(zip(names, values, strict=True))
        cells.update(constants)
        number += 1
        yield Record(file, table, number, cells)
        if derived_tag:
            changed = {
                derived.form_column: derived.prefix
                + cells[derived.form_column],
                derived.tag_column: derived_tag,
            }
            number += 1
            yield Record(file, table, number, Row({**cells, **changed}))
