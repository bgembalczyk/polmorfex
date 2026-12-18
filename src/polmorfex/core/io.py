"""Reading and writing the TSV and YAML files stages hand around."""

import re
from contextlib import ExitStack
from dataclasses import dataclass
from operator import itemgetter
from typing import TYPE_CHECKING, TextIO

import yaml

from polmorfex.core.morphology import EMPTY_CELL
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    ALL_SOURCES,
    LEMMA_SOURCES,
    format_sources,
    mask_from_csv,
)
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import (
        Callable,
        Iterable,
        Iterator,
        Mapping,
        Sequence,
    )
    from pathlib import Path

    from polmorfex.core.filters import RemovedRule

FULL_SAMPLE_LIMIT = 1000
DEFAULT_SAMPLE_MODULUS = 100
# Source name of rows defined by this project rather than imported.
PROJECT_SOURCE = "polmorfex"
EMAIL = re.compile(r"[\w.+-]@[\w-]+\.\w")
COUNT_COLUMNS = ("morph", "words")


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
    summary_path.with_name(f"sample_{summary_path.name}").unlink(
        missing_ok=True
    )
    return summary_path


def write_summary_yaml(
    summary_path: Path,
    summary: Mapping[str, object],
    public_keys: tuple[str, ...] = (),
) -> None:
    """Write ``summary`` as a ``SUMMARY.yaml``."""
    summary_path.write_text(
        yaml.safe_dump(dict(summary), sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    samples: dict[str, object] = {}

    def collect(value: object) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "sample_file" and isinstance(child, dict):
                    samples[child["path"]] = child
                else:
                    collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    collect(dict(summary))
    sample = {
        "stage": summary["stage"],
        **{key: summary[key] for key in public_keys},
        "tables": dict(sorted(samples.items())),
    }
    summary_path.with_name(f"sample_{summary_path.name}").write_text(
        yaml.safe_dump(sample, sort_keys=False, allow_unicode=True),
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
        # Millions of rows: itemgetter beats a generator per row, but
        # returns a bare value for a single index.
        pick: Callable[[list[str]], tuple[str, ...]] = (
            itemgetter(*indexes)
            if len(indexes) > 1
            else lambda parts: (parts[indexes[0]],)
        )
        width = len(header)
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != width:
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield pick(parts)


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


def load_lemma_masks(words_path: Path) -> dict[str, int]:
    """Map words that lemma sources list as lemmas to those sources."""
    if not words_path.is_file():
        msg = (
            f"Required input stage file not found: {words_path}. "
            "Run the preceding stage first."
        )
        raise FileNotFoundError(msg)
    accepted = sum(LEMMA_SOURCES)
    masks: dict[str, int] = {}
    for word, listed in read_columns(words_path, ("word", "lemma_in")):
        mask = mask_from_csv(listed) & accepted
        if mask:
            masks[word] = mask
    return masks


def write_tsv(path: Path, columns: Sequence[str], rows: Iterable[str]) -> None:
    """Write a header and tab-separated rows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(columns) + "\n")
        out.writelines(f"{row}\n" for row in rows)


def source_columns(
    columns: Sequence[str],
) -> tuple[tuple[int, ...], tuple[tuple[int, int], ...]]:
    """Return CSV source indices and flag ``(index, bit)`` pairs."""
    csv = tuple(
        i
        for i, col in enumerate(columns)
        if col == "sources" or col.endswith("_sources")
    )
    flags = tuple(
        (columns.index(source.column), int(source))
        for source in ALL_SOURCES
        if source.column in columns
    )
    return csv, flags


def read_source_masks(
    path: Path,
    keys: tuple[str, ...],
) -> dict[tuple[str, ...], int]:
    """Read row provenance keyed by columns, with legacy TSV support."""
    if not path.is_file():
        return {}
    header = read_tsv_header(path)
    csv, flags = source_columns(header)
    if not csv and not flags:
        return {}
    columns = (
        keys
        + tuple(header[i] for i in csv)
        + tuple(header[i] for i, _ in flags)
    )
    masks: dict[tuple[str, ...], int] = {}
    for row in read_columns(path, columns):
        key = row[: len(keys)]
        mask = masks.get(key, 0)
        values = row[len(keys) :]
        for value in values[: len(csv)]:
            mask |= mask_from_csv(value)
        for (_, bit), value in zip(flags, values[len(csv) :], strict=True):
            if value == "1":
                mask |= bit
        masks[key] = mask
    return masks


@dataclass(frozen=True, slots=True)
class TsvSampling:
    """Open-source mask and stable selection parameters for a table."""

    public_sources: int
    modulus: int = DEFAULT_SAMPLE_MODULUS
    key_columns: int = 1
    constants: bool = False


def write_tsv_summary(
    root: Path,
    path: Path,
    columns: Sequence[str],
    rows: Iterable[str | tuple[str, int]],
    sampling: TsvSampling,
) -> dict[str, object]:
    """Write a full TSV and its public sample."""
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (path, path.with_name(f"sample_{path.name}")),
            columns,
            public_sources=sampling.public_sources,
        )
        table.constants = sampling.constants
        for row in rows:
            text, mask = (row, 0) if isinstance(row, str) else row
            values = tuple(text.split("\t"))
            key = "\t".join(values[: sampling.key_columns])
            table.write(
                values,
                sampled=in_canary_sample(key, sampling.modulus),
                sources=mask,
            )
    return table.summary(root)


def write_count_table(
    root: Path,
    path: Path,
    counts: Mapping[str, int],
    masks: Mapping[str, int],
    sampling: TsvSampling,
) -> dict[str, object]:
    """Write sorted morph counts with contributing sources."""
    rows = (
        (f"{morph}\t{count}", masks.get(morph, 0))
        for morph, count in sorted(counts.items())
    )
    return write_tsv_summary(root, path, COUNT_COLUMNS, rows, sampling)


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


def write_removed_logs[K](
    output_dir: Path,
    removed: list[RemovedRule[K]],
    *,
    key_header: str,
    key_text: Callable[[K], str],
    sampling: TsvSampling,
) -> tuple[dict[str, int], list[dict[str, object]]]:
    """Write full removal logs and their public samples."""
    removed_dir = output_dir / "removed"
    removed_dir.mkdir(parents=True, exist_ok=True)
    expected = {
        f"{prefix}{rule.name}.tsv"
        for rule in removed
        for prefix in ("", "sample_")
    }
    for existing in removed_dir.glob("*.tsv"):
        if existing.name not in expected:
            existing.unlink()

    counts: dict[str, int] = {}
    summaries: list[dict[str, object]] = []
    for name, description, matches in removed:
        counts[name] = len(matches)
        out_path = removed_dir / f"{name}.tsv"
        table = write_tsv_summary(
            output_dir,
            out_path,
            (*key_header.split("\t"), "sources"),
            (
                f"{key_text(key)}\t{format_sources(mask)}"
                for key, mask in matches
            ),
            sampling,
        )
        summaries.append(
            {
                **table,
                "name": name,
                "description": description,
                "removed_count": len(matches),
                "file": f"removed/{out_path.name}",
                "written_rows": len(matches),
                "truncated": False,
            }
        )
    return counts, summaries
