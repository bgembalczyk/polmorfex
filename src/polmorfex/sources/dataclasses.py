"""Data classes describing sources and their synchronisation."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.sources.enums import SyncStatus


@dataclass(frozen=True, slots=True)
class SyncResult:
    """Outcome of synchronising one declared file."""

    source_id: str
    path: str
    status: SyncStatus
