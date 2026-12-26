"""Functions of the ``source_words`` stage."""

from dataclasses import replace
from typing import TYPE_CHECKING, Any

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
from polmorfex.pipeline.sense_id import (
    expand_column_names,
    expand_row_values,
)
from polmorfex.pipeline.singleton_lists import (
    DEDUPLICATE_ROWS,
)
from polmorfex.pipeline.unisegments_cleanup import UniSegmentsCompaction

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping

    from polmorfex.pipeline.listed_deferral import Hit
    from polmorfex.pipeline.sense_id import SplitIdSpec
    from polmorfex.pipeline.source_words.hooks import TableEncoder
    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.source_words.source_row import SourceRow
    from polmorfex.pipeline.source_words.table_writers.row_checks import (
        RowChecks,
    )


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
    encoder: TableEncoder | None,
) -> Callable[[dict[str, str]], tuple[Mapping[str, str], Hit]]:
    """Return how a row of the table gives its cells and its fault."""
    source = checks.layout.source
    broken = ITEM_DEFERRAL_SPECS.get(source)
    defaults = conditional_defaults_for(source, checks.layout.active_columns)

    def written(processed: dict[str, str]) -> tuple[Mapping[str, str], Hit]:
        """Return the cells of a row and why its values are wrong."""
        cells = checks.cleaned(processed)
        if encoder is not None:
            return encoder.written(cells)
        if checks.layout.compacts():
            cells = UniSegmentsCompaction.compact(cells)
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
    rows: Iterator[SourceRow],
) -> list[dict[str, str]]:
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
    return kept


def list_records(
    checks: RowChecks,
    split_ids: dict[str, SplitIdSpec],
    encoder: TableEncoder | None,
    rows: Callable[[], Iterator[SourceRow]],
) -> None:
    """Prepare the listed conditions of the table, if it has any.

    ``rows`` gives the rows of the table anew for each counting pass.
    """
    count_uw(checks, rows())
    source = checks.layout.source
    conditions = LISTED_CONDITIONS.get(source, ())
    if not (conditions or ITEM_DEFERRAL_SPECS.get(source) or encoder):
        return
    lists = RecordLists(conditions, _written_cells(checks, split_ids, encoder))
    kept = _count_records(lists, checks, rows()) if lists.counts() else []
    if encoder is not None:
        encoder.prepare_listed(
            map(checks.cleaned, kept), listed=bool(conditions)
        )
    checks.layout.record_lists = lists
