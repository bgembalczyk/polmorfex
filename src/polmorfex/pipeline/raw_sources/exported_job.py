"""Summary of one raw export job."""

from contextlib import ExitStack
from typing import TYPE_CHECKING, NamedTuple

from polmorfex.pipeline.raw_sources.constants import SPLIT_SOURCES
from polmorfex.pipeline.raw_sources.tables import Tables
from polmorfex.sources import raw_source_path

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.dataclasses import Input


class ExportedJob(NamedTuple):
    """Summary returned by one raw export job.

    ``label`` names the tables by the declared path of the input, or by
    the source for a split source. ``inputs`` maps each declared path
    to its size.
    """

    source: str
    label: str
    tables: dict[str, dict[str, object]]
    rows: int
    inputs: dict[str, dict[str, object]]

    @classmethod
    def export(
        cls,
        root: Path,
        public: frozenset[str],
        flat: frozenset[str],
        items: tuple[Input, ...],
    ) -> ExportedJob:
        """Export the inputs of one job and return its summary.

        A job is one input, or all the inputs of a split source, which
        share their tables. The tables of a source with a single job go
        straight into the directory of the source; with several, each
        input gets its own. The summary names the tables by the declared
        path of the input, or by the source for a split source, and
        lists every input.
        """
        first = items[0]
        split_source = first.source in SPLIT_SOURCES
        source_dir = root / first.source
        directory = (
            source_dir
            if first.source in flat
            else source_dir / first.declared_path
        )
        if not directory.resolve().is_relative_to(source_dir.resolve()):
            msg = (
                f"Raw export path escapes source directory: "
                f"{first.declared_path}"
            )
            raise ValueError(msg)
        inputs: dict[str, dict[str, object]] = {}
        with ExitStack() as stack:
            tables = Tables(
                stack,
                directory,
                first.source,
                public=first.source in public,
            )
            for item in items:
                tables.split = item.split
                path = raw_source_path(item.path)
                tables.export_file(path)
                inputs[item.declared_path] = {
                    "bytes": path.stat().st_size,
                }
        summaries = {
            name: table.summary(root) for name, table in tables.tables.items()
        }
        rows = sum(table.rows for table in tables.tables.values())
        return cls(
            first.source,
            first.source if split_source else first.declared_path,
            summaries,
            rows,
            inputs,
        )
