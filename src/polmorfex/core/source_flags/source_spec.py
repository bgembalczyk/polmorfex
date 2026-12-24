"""The ``SourceSpec`` registry entry of one source."""

from dataclasses import dataclass
from typing import Self

from polmorfex.core.source_flags.enums import Capability, SourceFlag


@dataclass(frozen=True, slots=True)
class SourceSpec:
    """What the pipeline knows about a source besides its manifest."""

    source_id: str
    capabilities: frozenset[Capability]
    # The bit of the source in the masks, if it has one.
    flag: SourceFlag | None = None
    # Non-standard licenses this source alone declares acceptable.
    extra_licenses: frozenset[str] = frozenset()

    @classmethod
    def of(
        cls,
        source_id: str,
        *capabilities: Capability,
        extra_licenses: frozenset[str] = frozenset(),
    ) -> Self:
        """Build the entry of ``source_id``; every source has words."""
        all_caps: set[Capability] = set(capabilities)
        all_caps.add(Capability.WORDS)
        return cls(
            source_id,
            frozenset(all_caps),
            SourceFlag.__members__.get(source_id.upper()),
            extra_licenses,
        )
