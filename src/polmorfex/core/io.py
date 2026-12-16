"""Reading and writing the TSV and YAML files stages hand around."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, TextIO

import yaml

from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.source_flags import format_sources
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Iterable,
        Iterator,
        Mapping,
        Sequence,
    )
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.core.filters import RemovedRule

DEFAULT_MAX_REMOVED_ROWS = 5000
_COUNT_COLUMNS = ("morph", "words")


@dataclass(frozen=True, slots=True)
class TableInfo:
    """One written table."""

    path: Path
    rows: int
    sha256: str


def table_info(path: Path, rows: int) -> TableInfo:
    """Describe the already written table at ``path``."""
    return TableInfo(path, rows, compute_sha256(path))


def prepare_output_dir(output_dir: Path) -> Path:
    """Create ``output_dir`` and drop a stale summary of an old run.

    An interrupted run leaves no ``SUMMARY.yaml``, though its tables
    may still be a mix of old and new. Returns the summary path.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / SUMMARY_FILENAME
    summary_path.unlink(missing_ok=True)
    return summary_path


def write_summary_yaml(
    summary_path: Path, summary: Mapping[str, object]
) -> None:
    """Write ``summary`` as a ``SUMMARY.yaml``."""
    summary_path.write_text(
        yaml.safe_dump(dict(summary), sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def read_tsv_header(path: Path) -> list[str]:
    """Return the column names of a TSV file."""
    with path.open("r", encoding="utf-8") as handle:
        return handle.readline().rstrip("\r\n").split("\t")


def read_columns(
    tsv_path: Path,
    names: Sequence[str],
) -> Iterator[tuple[str, ...]]:
    """Yield the requested columns of each row, found by header name."""
    with tsv_path.open("r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\r\n").split("\t")
        missing = [name for name in names if name not in header]
        if missing:
            msg = f"{tsv_path} lacks columns: {', '.join(missing)}"
            raise ValueError(msg)
        indexes = [header.index(name) for name in names]
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header):
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield tuple(parts[index] for index in indexes)


def read_column_set(tsv_path: Path, column: str) -> set[str]:
    """Return the distinct values of one column."""
    return {value for (value,) in read_columns(tsv_path, (column,))}


def read_key_value_map(
    tsv_path: Path, key_column: str, value_column: str
) -> dict[str, str]:
    """Map one column of a TSV file to another."""
    return {
        row[0]: row[1]
        for row in read_columns(tsv_path, (key_column, value_column))
    }


def load_lemma_set(tsv_path: Path) -> frozenset[str]:
    """Load the items (first column) of a source-flagged stage TSV."""
    if not tsv_path.is_file():
        msg = (
            f"Required input stage file not found: {tsv_path}. "
            "Run the preceding stage first."
        )
        raise FileNotFoundError(msg)
    items: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\r\n").split("\t")
        if not any(column.startswith("in_") for column in header):
            msg = f"No in_<source> columns in header of {tsv_path}"
            raise ValueError(msg)
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header):
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            items.add(parts[0])
    return frozenset(items)


def write_tsv(path: Path, columns: Sequence[str], rows: Iterable[str]) -> None:
    """Write a header and tab-separated rows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(columns) + "\n")
        out.writelines(f"{row}\n" for row in rows)


def write_tsv_summary(
    root: Path,
    path: Path,
    columns: Sequence[str],
    rows: Sequence[str],
    *,
    storage: str | None = None,
) -> dict[str, object]:
    """Write a TSV and describe it for a ``SUMMARY.yaml``."""
    write_tsv(path, columns, rows)
    summary: dict[str, object] = {"path": path.relative_to(root).as_posix()}
    if storage is not None:
        summary["storage"] = storage
    summary["rows"] = len(rows)
    summary["bytes"] = path.stat().st_size
    summary["sha256"] = compute_sha256(path)
    summary["columns"] = list(columns)
    return summary


def write_count_table(
    root: Path,
    path: Path,
    counts: Mapping[str, int],
    *,
    storage: str | None = None,
) -> dict[str, object]:
    """Write ``morph -> words`` counts sorted by morph."""
    rows = [f"{morph}\t{count}" for morph, count in sorted(counts.items())]
    return write_tsv_summary(root, path, _COUNT_COLUMNS, rows, storage=storage)


class SampledTsvWriter:
    """A TSV streamed row by row, together with its sample."""

    def __init__(
        self,
        stack: ExitStack,
        path: Path,
        sample_path: Path,
        columns: Sequence[str],
    ) -> None:
        """Open both files and write their headers."""
        self.path = path
        self.sample_path = sample_path
        self.columns = list(columns)
        self.rows = 0
        self.sample_rows = 0
        self._full = self._open(stack, path)
        self._sample = self._open(stack, sample_path)

    def _open(self, stack: ExitStack, path: Path) -> TextIO:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = stack.enter_context(
            path.open("w", encoding="utf-8", newline="\n")
        )
        handle.write("\t".join(self.columns) + "\n")
        return handle

    def write(self, values: tuple[str, ...], *, sampled: bool) -> None:
        """Append a row, also to the sample when ``sampled``."""
        line = "\t".join(values) + "\n"
        self._full.write(line)
        self.rows += 1
        if sampled:
            self._sample.write(line)
            self.sample_rows += 1

    def summary(
        self, root: Path, *, storage: str | None = None
    ) -> dict[str, object]:
        """Describe the closed files for ``SUMMARY.yaml``."""
        summary: dict[str, object] = {
            "path": self.path.relative_to(root).as_posix()
        }
        sample: dict[str, object] = {
            "path": self.sample_path.relative_to(root).as_posix()
        }
        if storage is not None:
            summary["storage"] = storage
            sample["storage"] = "git"
        summary["rows"] = self.rows
        summary["bytes"] = self.path.stat().st_size
        summary["sha256"] = compute_sha256(self.path)
        summary["columns"] = list(self.columns)
        sample["rows"] = self.sample_rows
        sample["sha256"] = compute_sha256(self.sample_path)
        summary["sample_file"] = sample
        return summary


def write_removed_logs[K](
    output_dir: Path,
    removed: list[RemovedRule[K]],
    *,
    key_header: str,
    key_text: Callable[[K], str],
    max_rows: int,
) -> tuple[dict[str, int], list[dict[str, object]]]:
    """Write ``removed/<rule>.tsv`` files and return their summaries."""
    removed_dir = output_dir / "removed"
    removed_dir.mkdir(parents=True, exist_ok=True)
    expected = {f"{rule.name}.tsv" for rule in removed}
    for existing in removed_dir.glob("*.tsv"):
        if existing.name not in expected:
            existing.unlink()

    counts: dict[str, int] = {}
    summaries: list[dict[str, object]] = []
    for name, description, matches in removed:
        counts[name] = len(matches)
        out_path = removed_dir / f"{name}.tsv"
        written = matches[:max_rows]
        with out_path.open("w", encoding="utf-8", newline="\n") as out:
            out.write(f"{key_header}\tsources\n")
            for key, mask in written:
                out.write(f"{key_text(key)}\t{format_sources(mask)}\n")
        summaries.append(
            {
                "name": name,
                "description": description,
                "removed_count": len(matches),
                "file": f"removed/{out_path.name}",
                "written_rows": len(written),
                "truncated": len(matches) > len(written),
            }
        )
    return counts, summaries
