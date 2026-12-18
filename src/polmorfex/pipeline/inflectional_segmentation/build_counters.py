"""The ``_BuildCounters`` class."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field


@dataclass(slots=True)
class BuildCounters:
    """Counters of the inflectional segmentation build."""

    citation: int = 0
    prefixed: int = 0
    separated: int = 0
    clitic_rows: int = 0
    zero_ending: int = 0
    linguistic: Counter[str] = field(default_factory=Counter)
    prefixes: Counter[str] = field(default_factory=Counter)
    separators: Counter[str] = field(default_factory=Counter)
    clitics: Counter[str] = field(default_factory=Counter)
    stems: Counter[str] = field(default_factory=Counter)
    endings: Counter[str] = field(default_factory=Counter)
    removed_urls: list[str] = field(default_factory=list)
    morph_sources: defaultdict[str, dict[str, int]] = field(
        default_factory=lambda: defaultdict(dict)
    )

    def record_morph(self, name: str, morph: str, sources: int) -> None:
        """Count ``morph`` under ``name`` and merge its ``sources``."""
        counts: Counter[str] = getattr(self, name)
        counts[morph] += 1
        masks = self.morph_sources[name]
        masks[morph] = masks.get(morph, 0) | sources
