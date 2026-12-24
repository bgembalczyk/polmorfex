"""The ``SampledTsvWriter`` class."""

from typing import TYPE_CHECKING, override

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io.constants import PROJECT_SOURCE
from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.io.sampled_line_writer import SampledLineWriter
from polmorfex.core.io.source_columns import SourceColumns
from polmorfex.core.source_flags import format_sources, mask_from_csv

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from contextlib import ExitStack
    from pathlib import Path


class SampledTsvWriter(SampledLineWriter):
    """Stream a full TSV and the public rows selected for its sample.

    A sample never exceeds ``MAX_SAMPLE_ROWS`` rows or
    ``MAX_SAMPLE_BYTES`` bytes. When it grows past either, every second
    key is dropped, chosen by a hash of the leading ``key_columns``
    cells (all cells when 0), so the rows that stay do not depend on
    the order or on the other rows. A table over ``FULL_SAMPLE_LIMIT``
    rows whose sample is shorter than ``MIN_SAMPLE_ROWS`` is topped up
    with the rows of the smallest key hashes, as far as the byte limit
    allows.
    """

    def __init__(
        self,
        stack: ExitStack,
        paths: tuple[Path, Path],
        columns: Sequence[str],
        *,
        public_sources: int,
        compact: Sequence[str] = (),
    ) -> None:
        """Open both TSVs and set their columns."""
        self.key_columns = 1
        sources = SourceColumns.of(columns)
        self._csv = sources.csv_indices
        self._flags = sources.flags
        self._public = public_sources
        self.constants = False
        self._compact = tuple(columns.index(col) for col in compact)
        sample_columns = list(compact or columns)
        has_provenance = (
            bool(sources.csv_indices or sources.flags) or "dataset" in columns
        )
        if compact or not has_provenance:
            sample_columns.append("sources")
        super().__init__(stack, paths, columns, sample_columns)
        self._write_full_line("\t".join(self.columns) + "\n")
        self.write_header()

    def _public_values(
        self,
        values: tuple[str, ...],
        sources: int,
    ) -> list[str] | None:
        if self.constants:
            return [*values, PROJECT_SOURCE]
        result = list(values)
        mask = sources & self._public
        flag_mask = 0
        for i in self._csv:
            public = mask_from_csv(values[i]) & self._public
            result[i] = format_sources(public) or EMPTY_CELL
            mask |= public
        for i, bit in self._flags:
            if values[i] == "1" and self._public & bit:
                flag_mask |= bit
            else:
                result[i] = "0"
        mask |= flag_mask
        if not mask:
            return None
        if self._compact:
            return [*(values[i] for i in self._compact), format_sources(mask)]
        if not self._csv and not self._flags and "dataset" not in self.columns:
            result.append(format_sources(mask))
        if self._flags and "source_count" in self.columns:
            result[self.columns.index("source_count")] = str(
                flag_mask.bit_count()
            )
        return result

    def _key_hash(self, cells: Sequence[str]) -> int:
        count = self.key_columns or len(cells)
        return thinning_hash("\t".join(cells[:count]))

    @override
    def _line_hash(self, line: str) -> int:
        return self._key_hash(line.rstrip("\n").split("\t"))

    def write(
        self,
        values: tuple[str, ...],
        *,
        sampled: bool,
        sources: int = 0,
        sample_values: tuple[str, ...] | None = None,
    ) -> None:
        """Write a row and buffer eligible rows up to the limit."""
        self._emit(
            values,
            sampled=sampled,
            public_values=lambda: self._public_values(
                sample_values or values, sources
            ),
        )

    def write_public(
        self,
        values: tuple[str, ...],
        public: list[str] | None,
        *,
        sampled: bool,
        key: str | None = None,
    ) -> None:
        """Write a row whose sample form the caller already filtered.

        ``key`` is the word that orders the sample when it is cut; by
        default the leading ``key_columns`` of the row.
        """
        self._emit(
            values,
            sampled=sampled,
            public_values=lambda: public,
            key=key,
        )

    def write_raw_public(
        self,
        row: str,
        public: str | None,
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Write a pre-joined TSV row and its filtered sample row."""
        self._emit_line(
            f"{row}\n",
            sampled=sampled,
            public_line=lambda: f"{public}\n" if public else None,
            key_hash=lambda: thinning_hash(key),
        )

    def _emit(
        self,
        values: tuple[str, ...],
        *,
        sampled: bool,
        public_values: Callable[[], list[str] | None],
        key: str | None = None,
    ) -> None:
        def public_line() -> str | None:
            """Build the public sample row from the callable values."""
            public = public_values()
            return "\t".join(public) + "\n" if public is not None else None

        self._emit_line(
            "\t".join(values) + "\n",
            sampled=sampled,
            public_line=public_line,
            key_hash=lambda: (
                self._key_hash(values) if key is None else thinning_hash(key)
            ),
        )
