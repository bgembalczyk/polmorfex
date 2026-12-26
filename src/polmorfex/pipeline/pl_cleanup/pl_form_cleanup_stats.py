"""Counters class of the Kaikki PL cleanup package."""

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class PlFormCleanupStats:
    """Counters for ``forms.form`` artifact cleanup in Kaikki PL."""

    citation_stripped: int = 0
    zero_width_stripped: int = 0
    newline_split: int = 0
    slash_split: int = 0
    qualifier_tagged: int = 0
    added_entries: int = 0

    def merge(self, other: PlFormCleanupStats) -> None:
        """Accumulate counters from ``other``."""
        self.citation_stripped += other.citation_stripped
        self.zero_width_stripped += other.zero_width_stripped
        self.newline_split += other.newline_split
        self.slash_split += other.slash_split
        self.qualifier_tagged += other.qualifier_tagged
        self.added_entries += other.added_entries

    def to_summary(self) -> dict[str, Any]:
        """Serialize counters for ``SUMMARY.yaml``."""
        return {
            "citation_stripped": self.citation_stripped,
            "zero_width_stripped": self.zero_width_stripped,
            "newline_split": self.newline_split,
            "slash_split": self.slash_split,
            "qualifier_tagged": self.qualifier_tagged,
            "added_entries": self.added_entries,
        }
