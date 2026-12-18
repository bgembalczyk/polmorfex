"""Reading and writing helpers for stage TSV and YAML files."""

from operator import itemgetter
from typing import TYPE_CHECKING

import yaml

from polmorfex.core.io.table_info import TableInfo
from polmorfex.core.paths import SUMMARY_FILENAME
from polmorfex.core.source_flags import (
    ALL_SOURCES,
    LEMMA_SOURCES,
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
