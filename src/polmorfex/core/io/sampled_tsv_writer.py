"""The ``SampledTsvWriter`` class."""

from typing import TYPE_CHECKING, TextIO

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io.constants import (
    EMAIL,
    PROJECT_SOURCE,
)
from polmorfex.core.io.functions import source_columns
from polmorfex.core.sampling.constants import FULL_SAMPLE_LIMIT
from polmorfex.core.source_flags import format_sources, mask_from_csv
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from contextlib import ExitStack
    from pathlib import Path


class SampledTsvWriter:
    """Stream a full TSV and the public rows selected for its sample."""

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
        self.path, self.sample_path = paths
        self.columns = list(columns)
        csv, flags = source_columns(columns)
        self._csv = csv
        self._flags = flags
        self._public = public_sources
        self.constants = False
        self._compact = tuple(columns.index(col) for col in compact)
        self.sample_columns = list(compact or columns)
        if compact or (not csv and not flags):
            self.sample_columns.append("sources")
        self.rows = 0
        self.sample_rows = 0
        self._buffer: list[tuple[str, bool]] = []
        self._full = self._open(stack, self.path, columns)
        self._sample = self._open(stack, self.sample_path, self.sample_columns)
        stack.callback(self._finish_sample)

    @staticmethod
    def _open(
        stack: ExitStack,
        path: Path,
        columns: Sequence[str],
    ) -> TextIO:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = stack.enter_context(
            path.open("w", encoding="utf-8", newline="\n")
        )
        handle.write("\t".join(columns) + "\n")
        return handle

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
        if not self._csv and not self._flags:
            result.append(format_sources(mask))
        if self._flags and "source_count" in self.columns:
            result[self.columns.index("source_count")] = str(
                flag_mask.bit_count()
            )
        return result

    def _write_sample(self, line: str) -> None:
        self._sample.write(line)
        self.sample_rows += 1

    def _finish_sample(self) -> None:
        small = self.rows <= FULL_SAMPLE_LIMIT
        for line, sampled in self._buffer:
            if small or sampled:
                self._write_sample(line)
        self._buffer.clear()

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
            sampled,
            lambda: self._public_values(sample_values or values, sources),
        )

    def write_public(
        self,
        values: tuple[str, ...],
        public: list[str] | None,
        *,
        sampled: bool,
    ) -> None:
        """Write a row whose sample form the caller already filtered."""
        self._emit(values, sampled, lambda: public)

    def _emit(
        self,
        values: tuple[str, ...],
        sampled: bool,  # noqa: FBT001
        public_values: Callable[[], list[str] | None],
    ) -> None:
        self._full.write("\t".join(values) + "\n")
        self.rows += 1
        if self.rows == FULL_SAMPLE_LIMIT + 1:
            self._finish_sample()
        if self.rows > FULL_SAMPLE_LIMIT and not sampled:
            return
        public = public_values()
        if public is None:
            return
        line = "\t".join(public) + "\n"
        # Open-licensed corpora quote addresses of real people.
        if EMAIL.search(line):
            return
        if self.rows <= FULL_SAMPLE_LIMIT:
            self._buffer.append((line, sampled))
        else:
            self._write_sample(line)

    def summary(self, root: Path) -> dict[str, object]:
        """Describe the closed files for the stage summary."""
        return {
            "path": self.path.relative_to(root).as_posix(),
            "storage": "local",
            "rows": self.rows,
            "bytes": self.path.stat().st_size,
            "sha256": compute_sha256(self.path),
            "columns": self.columns,
            "sample_file": {
                "path": self.sample_path.relative_to(root).as_posix(),
                "storage": "git",
                "rows": self.sample_rows,
                "bytes": self.sample_path.stat().st_size,
                "sha256": compute_sha256(self.sample_path),
                "columns": self.sample_columns,
            },
        }
