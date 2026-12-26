"""The ``SourceSpec`` registry entry of one source."""

from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True, slots=True)
class SourceSpec:
    """What the pipeline knows about a source besides its manifest."""

    source_id: str
    # Non-standard licenses this source alone declares acceptable.
    extra_licenses: frozenset[str] = frozenset()

    @classmethod
    def of(
        cls,
        source_id: str,
        *,
        extra_licenses: frozenset[str] = frozenset(),
    ) -> Self:
        """Build the entry of ``source_id``."""
        return cls(source_id, extra_licenses)
