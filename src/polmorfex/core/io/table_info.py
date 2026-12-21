"""The ``TableInfo`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class TableInfo:
    """One written table."""

    path: Path
    rows: int
    sha256: str

    @classmethod
    def from_file(cls, path: Path, rows: int) -> TableInfo:
        """Describe the already written table at ``path``."""
        return cls(path, rows, compute_sha256(path))
