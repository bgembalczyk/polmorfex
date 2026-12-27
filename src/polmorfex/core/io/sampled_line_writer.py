"""Shared bounded sampling for line-oriented stage files."""

import heapq
from functools import partial
from typing import TYPE_CHECKING, TypeVar

from polmorfex.core.constants import (
    FULL_SAMPLE_LIMIT,
    MAX_SAMPLE_BYTES,
    MAX_SAMPLE_ROWS,
    MIN_SAMPLE_ROWS,
    SAMPLE_MODULUS,
)
from polmorfex.core.io.constants import EMAIL
from polmorfex.core.io.escaping import escape
from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.sampling import in_canary_sample

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from contextlib import ExitStack
    from pathlib import Path

_Item = TypeVar("_Item")


class LineSampler:
    """Keep a deterministic, bounded sample of consecutive records."""

    def __init__(
        self,
        stack: ExitStack,
        sample_path: Path,
        sample_columns: Sequence[str],
        line_hash: Callable[[str], int],
    ) -> None:
        """Open the sample file and initialize the sampler."""
        self._level = 0
        self._bytes = 0
        self._kept: list[tuple[int, int, str]] = []
        self._reserve: list[tuple[int, int, str]] = []
        self._reserve_open = True
        self.sample_path = sample_path
        self.sample_columns = list(sample_columns)
        self._hash = line_hash
        self.rows = 0
        self.sample_rows = 0
        self._has_sample = False
        self._buffer: list[tuple[str, bool, int]] = []
        self.sample_path.parent.mkdir(parents=True, exist_ok=True)
        self._sample = stack.enter_context(self.sample_path.open("wb"))
        stack.callback(self._finish_sample)

    def _write_sample_line(self, line: str) -> None:
        self._sample.write(line.encode())

    def render_line(self, line: str) -> str:
        """Return ``line`` as the sample writes and measures it.

        The hash and the selection of a record use ``line`` as given;
        subclasses may reformat what ends up in the file.
        """
        return line

    def write_header(self) -> None:
        """Write the header when sampling a TSV."""
        self._write_sample_line("\t".join(self.sample_columns) + "\n")

    def _write_sample(self, line: str, row: int) -> None:
        """Keep ``line`` unless the current thinning level drops it."""
        digest = self._hash(line)
        if digest % (1 << self._level):
            return
        rendered = self.render_line(line)
        self._kept.append((digest, row, rendered))
        self._bytes += len(rendered.encode())
        while self._kept and (
            len(self._kept) > MAX_SAMPLE_ROWS or self._bytes > MAX_SAMPLE_BYTES
        ):
            self._level += 1
            self._kept = [
                item for item in self._kept if not item[0] % (1 << self._level)
            ]
            self._bytes = sum(len(item[2].encode()) for item in self._kept)
        self._close_reserve_if_enough()

    def _close_reserve_if_enough(self) -> None:
        """Stop collecting the reserve once no top-up can be needed.

        Thinning drops whole keys and the byte limit drops whole rows,
        so the sample is safe when it holds many distinct keys of rows
        narrow enough to keep a hundred of them after halving.
        """
        if not self._reserve_open or self.rows <= FULL_SAMPLE_LIMIT:
            return
        keys = len({item[0] for item in self._kept})
        if (
            keys >= 3 * MIN_SAMPLE_ROWS
            and 2 * MIN_SAMPLE_ROWS * self._bytes
            <= MAX_SAMPLE_BYTES * len(self._kept)
        ):
            self._reserve_open = False
            self._reserve.clear()

    def _add_reserve(self, digest: int, row: int, line: str) -> None:
        entry = (-digest, row, line)
        if len(self._reserve) < MIN_SAMPLE_ROWS:
            heapq.heappush(self._reserve, entry)
        else:
            heapq.heappushpop(self._reserve, entry)

    def _flush_buffer(self) -> None:
        small = self.rows <= FULL_SAMPLE_LIMIT
        for line, sampled, row in self._buffer:
            if small or sampled:
                self._write_sample(line, row)
        self._buffer.clear()

    def _top_up(self) -> None:
        """Fill a short sample of a large table from the reserve."""
        if self.rows <= FULL_SAMPLE_LIMIT:
            return
        have = {row for _, row, _ in self._kept}
        for negative, row, line in sorted(self._reserve, reverse=True):
            rendered = self.render_line(line)
            size = len(rendered.encode())
            if len(self._kept) >= MIN_SAMPLE_ROWS:
                break
            if row in have or self._bytes + size > MAX_SAMPLE_BYTES:
                continue
            self._kept.append((-negative, row, rendered))
            self._bytes += size

    def _finish_sample(self) -> None:
        self._flush_buffer()
        self._top_up()
        self._kept.sort(key=lambda item: item[1])
        self.sample_rows = len(self._kept)
        self._has_sample = bool(self._kept)
        if not self._has_sample:
            self._kept.clear()
            self._reserve.clear()
            self.sample_path.unlink(missing_ok=True)
            return
        for _, _, line in self._kept:
            self._write_sample_line(line)
        self._kept.clear()
        self._reserve.clear()

    def sample(
        self,
        *,
        sampled: bool,
        public_line: Callable[[], str | None],
        key_hash: Callable[[], int],
    ) -> None:
        """Count a record and keep its public line if selected."""
        self.rows += 1
        if self.rows == FULL_SAMPLE_LIMIT + 1:
            self._flush_buffer()
        digest = key_hash() if self._reserve_open else 0
        spare = self._reserve_open and (
            len(self._reserve) < MIN_SAMPLE_ROWS
            or -digest > self._reserve[0][0]
        )
        if self.rows > FULL_SAMPLE_LIMIT and not (sampled or spare):
            return
        public = public_line()
        if public is None or EMAIL.search(public):
            return
        if spare:
            self._add_reserve(digest, self.rows, public)
        if self.rows <= FULL_SAMPLE_LIMIT:
            self._buffer.append((public, sampled, self.rows))
        elif sampled:
            self._write_sample(public, self.rows)

    def sample_items(
        self,
        items: Iterator[_Item],
        word_of: Callable[[_Item], str],
        line_of: Callable[[_Item], str],
    ) -> Iterator[_Item]:
        """Collect a TSV sample as the records pass through.

        ``word_of`` gives the word that decides the sample of an item
        and ``line_of`` renders its sample line.
        """
        for item in items:
            form = escape(word_of(item))
            self.sample(
                sampled=in_canary_sample(form, SAMPLE_MODULUS),
                public_line=partial(line_of, item),
                key_hash=partial(thinning_hash, form),
            )
            yield item

    def keep_columns(self, kept: Sequence[str]) -> None:
        """Drop from the closed sample the columns the table dropped."""
        if not self._has_sample:
            return
        positions = [
            number
            for number, name in enumerate(self.sample_columns)
            if name in kept
        ]
        path = self.sample_path
        lines = path.read_text(encoding="utf-8").split("\n")
        projected = (
            "\t".join(cells[number] for number in positions)
            for cells in (line.split("\t") for line in lines[:-1])
        )
        path.write_text(
            "".join(f"{line}\n" for line in projected), encoding="utf-8"
        )
        self.sample_columns = list(kept)

    def sample_summary(self, root: Path) -> dict[str, object] | None:
        """Describe the closed sample, or ``None`` when it kept no row.

        A sample without rows has no file; the summary then gets no
        ``sample_file`` entry.
        """
        if not self._has_sample:
            return None
        return {
            "path": self.sample_path.relative_to(root).as_posix(),
            "storage": "git",
            "rows": self.sample_rows,
            "bytes": self.sample_path.stat().st_size,
            "columns": self.sample_columns,
        }


class SampledLineWriter(LineSampler):
    """Stream complete records and a bounded sample."""

    def __init__(
        self,
        stack: ExitStack,
        paths: tuple[Path, Path],
        columns: Sequence[str],
        sample_columns: Sequence[str],
    ) -> None:
        """Open the full file and its sample."""
        self.path, sample_path = paths
        self.columns = list(columns)
        self._full_written_bytes = 0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._full = stack.enter_context(self.path.open("wb"))
        super().__init__(stack, sample_path, sample_columns, self._line_hash)

    def _write_full_line(self, line: str) -> None:
        data = line.encode()
        self._full.write(data)
        self._full_written_bytes += len(data)

    def _line_hash(self, line: str) -> int:
        return thinning_hash(line.rstrip("\n"))

    def _emit_line(
        self,
        line: str,
        *,
        sampled: bool,
        public_line: Callable[[], str | None],
        key_hash: Callable[[], int],
    ) -> None:
        self._write_full_line(line)
        self.sample(
            sampled=sampled, public_line=public_line, key_hash=key_hash
        )

    def summary(self, root: Path) -> dict[str, object]:
        """Describe the closed files for the stage summary."""
        entry: dict[str, object] = {
            "path": self.path.relative_to(root).as_posix(),
            "storage": "local",
            "rows": self.rows,
            "bytes": self._full_written_bytes,
            "columns": self.columns,
        }
        sample = self.sample_summary(root)
        if sample is not None:
            entry["sample_file"] = sample
        return entry
