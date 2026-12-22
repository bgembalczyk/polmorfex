"""The ``SeparatorStats`` class."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.record_context import RecordContext


@dataclass(slots=True)
class SeparatorStats(BaseMorphStats):
    """Aggregated metadata for an orthographic separator morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        prev_morph: str | None,
        next_morph: str | None,
    ) -> None:
        """Accumulate one separator with adjacent stem and ending."""
        self.record_common(rctx)
        if prev_morph is not None:
            self.stems.add(prev_morph)
        if next_morph is not None:
            self.endings.add(next_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the separator counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.stems)),
            str(len(self.endings)),
        )
