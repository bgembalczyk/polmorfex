"""Reading and writing files that stages hand to each other."""

from operator import itemgetter
from typing import TYPE_CHECKING

from polmorfex.stages.source_flags import (
    format_sources,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path

    from polmorfex.stages.filters import RemovedRule


DEFAULT_MAX_REMOVED_ROWS = 5000


LEMMAS_FILENAME = "lemmas.tsv"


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
        pick = itemgetter(*[header.index(name) for name in names])
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header):
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield pick(parts)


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


def load_stage_tsv(tsv_path: Path) -> frozenset[str]:
    """Load the items (first column) of a stage TSV."""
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
