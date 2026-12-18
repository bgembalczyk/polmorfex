"""Functions that write sampled tables and removal logs."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.io.constants import COUNT_COLUMNS, SAMPLE_PREFIX
from polmorfex.core.io.functions import sample_path_of
from polmorfex.core.io.sampled_tsv_writer import SampledTsvWriter
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import format_sources

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from pathlib import Path

    from polmorfex.core.filters import RemovedRule
    from polmorfex.core.io.tsv_sampling import TsvSampling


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
            (path, sample_path_of(path)),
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
        for prefix in ("", SAMPLE_PREFIX)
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
