"""Functions of the ``source_words`` stage."""

from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.ccpl_cleanup import (
    CCPL_SOURCE,
    ccpl_sentence_contexts,
)
from polmorfex.pipeline.derived_rows import RowFolder, derived_rows_for
from polmorfex.pipeline.kaikki_deferral import (
    KAIKKI_LISTED_SOURCES,
    KaikkiListed,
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
from polmorfex.pipeline.plwordnet_writer_base import PLWN_SOURCE
from polmorfex.pipeline.singleton_lists import (
    DEDUPLICATE_ROWS,
)
from polmorfex.pipeline.source_words.source_row import SourceRow

if TYPE_CHECKING:
    from collections.abc import Iterator
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.plwordnet_relations import PlwnState
    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.source_words.table_writers import TableWriters
    from polmorfex.pipeline.source_words.table_writers.row_checks import (
        RowChecks,
    )


def make_plwn_writer(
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


def attach_plwn_links(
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


def iter_ccpl_rows(
    raw: RawSource,
    table: str,
    files: list[str],
    reshaped: Reshape,
) -> Iterator[SourceRow]:
    """Yield CCPL rows paired with sentence-level sequence context."""
    first = raw.files[files[0]][table]
    split = reshaped.splitter(first["path"])
    columns = reshaped.columns(first)
    for number, record in enumerate(raw.records_in(table, files), start=1):
        key = f"{record.file}\t{record.number}"
        sent_rows = list(reshaped.rows_for(record, number, split, columns))
        contexts = ccpl_sentence_contexts(sent_rows)
        for row, ctx in zip(sent_rows, contexts, strict=True):
            yield SourceRow(key, row, ctx)


def write_table_rows(
    stack: ExitStack,
    writers: TableWriters,
    raw: RawSource,
    location: tuple[str, list[str], Path],
    reshaped: Reshape | None,
) -> None:
    """Stream rows of one table into ``writers``."""
    table, files, path = location
    if raw.source == CCPL_SOURCE and reshaped is not None:
        for item in iter_ccpl_rows(raw, table, files, reshaped):
            writers.ccpl_context = item.context
            writers.write(stack, table, path, item.row, item.key)
        return
    rows = raw.table_rows(table, files, reshaped)
    if writers.row_folder is not None:
        for kept in writers.row_folder.fold(rows):
            writers.write_kept(stack, table, path, kept)
        if duplicates := writers.row_folder.duplicates:
            writers.list_cleanup.dropped_dup_rows[table] = duplicates
        return
    for item in rows:
        writers.write(stack, table, path, item.row, item.key)


def with_synthetic_columns(source: str, columns: list[str]) -> list[str]:
    """Add the columns that the Kaikki PL compaction fills in."""
    if source in PL_CLEANUP_SOURCES and "forms.form" in columns:
        return [*columns, *PL_SYNTHETIC_COLUMNS]
    return columns


def row_folder(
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


def input_columns(
    reshaped: Reshape | None, first: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Return the columns of the input rows and the JSON ones."""
    if reshaped is None:
        return list(first["columns"]), list(first["json_columns"])
    return reshaped.export_columns(first), reshaped.json_columns(first)


def count_listed(
    listed: KaikkiListed,
    checks: RowChecks,
    rows: Iterator[SourceRow],
) -> None:
    """Count the repeats of a Kaikki table before writing it."""
    if listed.source in KAIKKI_LISTED_SOURCES:
        counted = listed.count((item.row for item in rows), checks)
        checks.layout.listed = counted


def collect_table_summaries(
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
