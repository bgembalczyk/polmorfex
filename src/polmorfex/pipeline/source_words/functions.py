"""Functions of the ``source_words`` stage."""

from dataclasses import replace
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.ccpl_cleanup import (
    ccpl_sentence_contexts,
)
from polmorfex.pipeline.conditional_defaults import (
    conditional_defaults_for,
    encode_defaults,
)
from polmorfex.pipeline.derived_rows import RowFolder, derived_rows_for
from polmorfex.pipeline.item_deferral import (
    ITEM_DEFERRAL_SPECS,
    split_broken_items,
)
from polmorfex.pipeline.kaikki_deferral import (
    KAIKKI_LISTED_SOURCES,
    KaikkiListed,
)
from polmorfex.pipeline.kaikki_en_cleanup import RECORDS_PART
from polmorfex.pipeline.listed_deferral import (
    LISTED_CONDITIONS,
    NO_HIT,
    RecordLists,
)
from polmorfex.pipeline.obserwatorium_uw_cleanup import uw_listed
from polmorfex.pipeline.pl_cleanup import (
    PL_CLEANUP_SOURCES,
)
from polmorfex.pipeline.pl_compaction import PL_SYNTHETIC_COLUMNS
from polmorfex.pipeline.plwordnet_cleanup import (
    PLWN_ENTRY_SOURCE_COLUMNS,
    PLWN_SYNSET_SOURCE_COLUMNS,
    PlWordNetEntryWriter,
    PlWordNetSynsetWriter,
    write_plwn_links,
)
from polmorfex.pipeline.plwordnet_writer_base import PLWN_SOURCE
from polmorfex.pipeline.sense_id import (
    expand_column_names,
    expand_row_values,
)
from polmorfex.pipeline.singleton_lists import (
    DEDUPLICATE_ROWS,
)
from polmorfex.pipeline.source_words.source_row import SourceRow
from polmorfex.pipeline.unisegments_cleanup import compact_row

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from pathlib import Path

    from polmorfex.pipeline.listed_deferral import Hit
    from polmorfex.pipeline.plwordnet_relations import PlwnState
    from polmorfex.pipeline.sense_id import SplitIdSpec
    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.source_words.reshape import Reshape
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


def with_synthetic_columns(source: str, columns: list[str]) -> list[str]:
    """Add the columns that the Kaikki PL compaction fills in."""
    if source in PL_CLEANUP_SOURCES and "forms.form" in columns:
        return [*columns, *PL_SYNTHETIC_COLUMNS]
    return columns


def row_folder(
    raw: RawSource,
    table: str,
    files: list[str],
    columns: list[str],
    lists: RecordLists | None,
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
        aside=(
            (lambda row: bool(lists.hit(row)[0]))
            if lists is not None and lists.conditions
            else None
        ),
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


def count_uw(checks: RowChecks, rows: Iterator[SourceRow]) -> None:
    """Count the repeats of the UW tables before writing them."""
    if checks.layout.uw_index is None:
        return
    unlisted = replace(checks, mapped_values={})
    kept = []
    # Identical rows are written once, so they are counted once.
    for row in {tuple(item.row.items()): item.row for item in rows}.values():
        processed, _, hits = unlisted.prepare_row(row)
        if not hits:
            _, _, hits = unlisted.check_post_prepare_deferral(
                RECORDS_PART, processed
            )
        if not hits:
            kept.append(unlisted.uw_cleaned(processed))
    checks.layout.uw_listed = uw_listed(kept)


def _written_cells(
    checks: RowChecks,
    split_ids: dict[str, SplitIdSpec],
    plwn_writer: PlWordNetSynsetWriter | PlWordNetEntryWriter | None,
) -> Callable[[dict[str, str]], tuple[Mapping[str, str], Hit]]:
    """Return how a row of the table gives its cells and its fault."""
    source = checks.layout.source
    broken = ITEM_DEFERRAL_SPECS.get(source)
    defaults = conditional_defaults_for(source, checks.layout.active_columns)

    def written(processed: dict[str, str]) -> tuple[Mapping[str, str], Hit]:
        """Return the cells of a row and why its values are wrong."""
        cells = checks.cleaned(processed)
        if plwn_writer is not None:
            return plwn_writer.written(cells)
        if checks.layout.compacts():
            cells = compact_row(cells)
        if defaults:
            cells = dict(cells)
            encode_defaults(defaults, cells)
        if split_ids:
            names = list(cells)
            cells = dict(
                zip(
                    expand_column_names(names, split_ids),
                    expand_row_values(names, cells, split_ids),
                    strict=True,
                )
            )
        if broken is None:
            return cells, NO_HIT
        cells, items = split_broken_items(cells, broken)
        if not items:
            return cells, NO_HIT
        # The reason of the first listed value of this record.
        key = cells[broken.key_column]
        reason = next(item.reason for item in broken.items if item.key == key)
        return cells, (reason, tuple(dict.fromkeys(i.column for i in items)))

    return written


def _count_records(
    lists: RecordLists,
    checks: RowChecks,
    plwn_writer: PlWordNetSynsetWriter | PlWordNetEntryWriter | None,
    rows: Iterator[SourceRow],
) -> None:
    """Count the repeats among the rows which nothing else defers."""
    unlisted = replace(checks, mapped_values={})
    kept = []
    for item in rows:
        processed, _, hits = unlisted.prepare_row(item.row)
        if not hits:
            _, _, hits = unlisted.check_post_prepare_deferral(
                RECORDS_PART, processed
            )
        # Only the main table is tested.
        if not hits and not checks.layout.matching_split(processed):
            kept.append(processed)
    lists.count(kept)
    if isinstance(plwn_writer, PlWordNetEntryWriter):
        plwn_writer.count_examples(map(checks.cleaned, kept))


def list_records(
    checks: RowChecks,
    split_ids: dict[str, SplitIdSpec],
    plwn_writer: PlWordNetSynsetWriter | PlWordNetEntryWriter | None,
    rows: Callable[[], Iterator[SourceRow]],
) -> None:
    """Prepare the listed conditions of the table, if it has any.

    ``rows`` gives the rows of the table anew for each counting pass.
    """
    count_uw(checks, rows())
    source = checks.layout.source
    conditions = LISTED_CONDITIONS.get(source, ())
    if not (conditions or ITEM_DEFERRAL_SPECS.get(source) or plwn_writer):
        return
    lists = RecordLists(
        conditions, _written_cells(checks, split_ids, plwn_writer)
    )
    if lists.counts():
        _count_records(lists, checks, plwn_writer, rows())
    if plwn_writer is not None:
        plwn_writer.state.listed = bool(conditions)
    checks.layout.record_lists = lists
