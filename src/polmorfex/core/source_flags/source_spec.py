"""The ``SourceSpec`` registry entry of one source."""

from dataclasses import dataclass
from typing import Self

from polmorfex.core.source_flags.capability import Capability
from polmorfex.core.source_flags.source_flag import SourceFlag


@dataclass(frozen=True, slots=True)
class SourceSpec:
    """What the pipeline knows about a source besides its manifest."""

    source_id: str
    capabilities: frozenset[Capability]
    # The bit of the source in the masks, if it has one.
    flag: SourceFlag | None = None
    # False if its manifest forbids committing any of its text.
    sampled: bool = True

    @classmethod
    def of(
        cls,
        source_id: str,
        *capabilities: Capability,
        sampled: bool = True,
    ) -> Self:
        """Build the entry of ``source_id``; every source has words."""
        return cls(
            source_id,
            frozenset({Capability.WORDS, *capabilities}),
            SourceFlag.__members__.get(source_id.upper()),
            sampled=sampled,
        )
