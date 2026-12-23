"""The ``StreamAudit`` class."""

from collections import Counter
from dataclasses import dataclass, field

from polmorfex.pipeline.morph_inventory.constants import EXAMPLE_LIMIT


@dataclass(slots=True)
class StreamAudit:
    """Count the inputs of Stage 04 that do not fit together."""

    counts: Counter[str] = field(default_factory=Counter)
    examples: dict[str, list[str]] = field(default_factory=dict)

    def note(self, kind: str, example: str) -> None:
        """Count a case of ``kind``; keep the first few examples."""
        self.counts[kind] += 1
        found = self.examples.setdefault(kind, [])
        if len(found) < EXAMPLE_LIMIT:
            found.append(example)

    def summary(self) -> dict[str, object]:
        """Describe what was counted, for the stage summary."""
        return {
            kind: {"count": count, "examples": self.examples[kind]}
            for kind, count in sorted(self.counts.items())
        }
