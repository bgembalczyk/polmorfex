"""Shared base state for normalized plWordNet table writers."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.io import SampledTsvWriter


@dataclass(slots=True)
class PlWordNetWriterBase:
    """Common fields for plWordNet companion-table writers."""

    root: Path
    directory: Path
    rel_types: dict[str, str]
    public: bool = True
    rel_writer: SampledTsvWriter | None = None
    ex_writer: SampledTsvWriter | None = None
    _seen_types: set[str] = field(default_factory=set)

    def _file_meta(
        self,
        writer: SampledTsvWriter,
        columns: tuple[str, ...],
        affected_rows: int,
    ) -> dict[str, Any]:
        """Build SUMMARY metadata for one companion table file."""
        meta: dict[str, Any] = writer.summary(self.root)
        meta["columns"] = list(columns)
        meta["json_columns"] = []
        meta["affected_rows"] = affected_rows
        return meta
