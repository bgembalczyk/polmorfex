"""Reading of Stage 00b tables stored with ``row_compaction``."""

from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    read_tsv_batches_arrow,
    read_tsv_header,
    str_column,
)
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS_KEY,
    load_column_dictionaries,
)
from polmorfex.pipeline.row_compaction import (
    DEFAULT_VALUES_KEY,
    DERIVED_ROWS_KEY,
    DefaultValue,
    DerivedRow,
)
from polmorfex.pipeline.singleton_lists import (
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATED_ROWS_KEY,
)
from polmorfex.pipeline.word_extraction.record import Record

if TYPE_CHECKING:
    from collections.abc import Iterator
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
        DEFAULT_VALUES_KEY,
        DERIVED_ROWS_KEY,
        DICTIONARY_COLUMNS_KEY,
    }
)


def is_compacted(summary: dict[str, Any]) -> bool:
    """Return whether the rows of the table need this reader."""
    return DEFAULT_VALUES_KEY in summary or DERIVED_ROWS_KEY in summary


def read_compacted_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read the rows of a compacted table as the source has them.

    Everything that depends on the tag alone is worked out once per
    tag of the dictionary, not once per row.
    """
    if unknown := summary.keys() - _SUPPORTED_KEYS:
        msg = f"Compacted table {path} also has {sorted(unknown)}"
        raise ValueError(msg)
    default = DefaultValue.from_summary(summary)
    derived = DerivedRow.from_summary(summary)
    column, tag_column, missing = (
        default.column,
        default.tag_column,
        default.missing,
    )
    dictionaries = load_column_dictionaries(path, summary)
    if dictionaries.keys() != {tag_column}:
        msg = f"Compacted table {path} needs a dictionary of {tag_column!r}"
        raise ValueError(msg)
    tags = {
        key: (
            tag,
            default.value if default.applies_to(tag) else "",
            derived.tag_of(tag) if derived else "",
        )
        for key, tag in dictionaries[tag_column].lookup.items()
    }
    tags[""] = ("", "", "")
    header = read_tsv_header(path)
    constants: dict[str, str] = summary.get(CONSTANT_COLUMNS_KEY, {})
    number = 0
    for batch in read_tsv_batches_arrow(path, header):
        columns = [str_column(batch, name) for name in header]
        for values in zip(*columns, strict=True):
            cells = dict(zip(header, values, strict=True))
            cells.update(constants)
            key = cells[tag_column]
            if key not in tags:
                msg = f"Unknown dictionary id {key!r} for {tag_column!r}"
                raise KeyError(msg)
            cells[tag_column], usual, derived_tag = tags[key]
            value = cells[column]
            if not value:
                cells[column] = usual
            elif value == missing:
                cells[column] = ""
            number += 1
            yield Record(file, table, number, cells)
            if derived and derived_tag:
                number += 1
                form = derived.prefix + cells[derived.form_column]
                changed = {
                    derived.form_column: form,
                    derived.tag_column: derived_tag,
                }
                yield Record(file, table, number, {**cells, **changed})
