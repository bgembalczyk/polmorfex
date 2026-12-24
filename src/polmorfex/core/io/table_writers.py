"""Functions that write sampled tables and removal logs."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.io.functions import sample_path_of
from polmorfex.core.io.sampled_tsv_writer import SampledTsvWriter

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from pathlib import Path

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
            table.write(
                values,
                sampled=sampling.includes(values),
                sources=mask,
            )
    return table.summary(root)
