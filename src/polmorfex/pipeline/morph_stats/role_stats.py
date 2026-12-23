"""The ``RoleStats`` class."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.morphology import ZERO_ENDING
from polmorfex.pipeline.morph_stats.clitic_stats import CliticStats
from polmorfex.pipeline.morph_stats.constants import ROLE_ORDER
from polmorfex.pipeline.morph_stats.ending_stats import EndingStats
from polmorfex.pipeline.morph_stats.interfix_stats import InterfixStats
from polmorfex.pipeline.morph_stats.prefix_stats import PrefixStats
from polmorfex.pipeline.morph_stats.separator_stats import SeparatorStats
from polmorfex.pipeline.morph_stats.stem_stats import StemStats
from polmorfex.pipeline.morph_stats.suffix_stats import SuffixStats

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class RoleStats:
    """The stats of every morph, kept apart by the role it plays."""

    prefixes: defaultdict[str, PrefixStats] = field(
        default_factory=lambda: defaultdict(PrefixStats)
    )
    suffixes: defaultdict[str, SuffixStats] = field(
        default_factory=lambda: defaultdict(SuffixStats)
    )
    interfixes: defaultdict[str, InterfixStats] = field(
        default_factory=lambda: defaultdict(InterfixStats)
    )
    separators: defaultdict[str, SeparatorStats] = field(
        default_factory=lambda: defaultdict(SeparatorStats)
    )
    clitics: defaultdict[str, CliticStats] = field(
        default_factory=lambda: defaultdict(CliticStats)
    )
    endings: defaultdict[str, EndingStats] = field(
        default_factory=lambda: defaultdict(EndingStats)
    )
    stems: defaultdict[str, StemStats] = field(
        default_factory=lambda: defaultdict(StemStats)
    )

    def role_sets(self) -> dict[str, set[str]]:
        """List the morphs of each role that can share a surface."""
        return {
            "prefix": set(self.prefixes),
            "stem": set(self.stems),
            "interfix": set(self.interfixes),
            "suffix": set(self.suffixes),
            "ending": {m for m in self.endings if m != ZERO_ENDING},
            "clitic": set(self.clitics),
        }

    def by_role(self) -> dict[str, Mapping[str, BaseMorphStats]]:
        """Return the stats of the roles counted in ``morph_roles``."""
        return {
            "prefix": self.prefixes,
            "stem": self.stems,
            "interfix": self.interfixes,
            "suffix": self.suffixes,
            "ending": self.endings,
            "clitic": self.clitics,
        }

    def inventory_summary(
        self,
        role_sets: dict[str, set[str]],
        base_lemmas: set[str],
    ) -> dict[str, object]:
        """Summarize the counted stats for the inventory section.

        ``role_sets`` comes from :meth:`role_sets` and ``base_lemmas``
        is the set of base lemmas the inventory checks against.
        """
        prefix_kinds = Counter(
            "both"
            if st.kinds == {"derivational", "inflectional"}
            else ",".join(sorted(st.kinds))
            for st in self.prefixes.values()
        )
        suffix_kinds = Counter(
            ",".join(sorted(st.kinds)) for st in self.suffixes.values()
        )
        all_morphs: set[str] = set()
        for morphs in role_sets.values():
            all_morphs.update(morphs)
        role_counts = Counter(
            sum(1 for role in ROLE_ORDER if morph in role_sets[role])
            for morph in all_morphs
        )
        multi_role = {
            str(count): total
            for count, total in sorted(role_counts.items())
            if count > 1
        }
        return {
            "prefixes": {
                "total": len(self.prefixes),
                "by_kind": dict(sorted(prefix_kinds.items())),
            },
            "suffixes": {
                "total": len(self.suffixes),
                "by_kind": dict(sorted(suffix_kinds.items())),
            },
            "interfixes": {
                "total": len(self.interfixes),
                "morphs": sorted(self.interfixes),
            },
            "separators": {
                "total": len(self.separators),
                "morphs": sorted(self.separators),
            },
            "clitics": {
                "total": len(self.clitics),
                "morphs": sorted(self.clitics),
            },
            "endings": {
                "total": len(self.endings),
                "includes_zero_ending": ZERO_ENDING in self.endings,
            },
            "stems": {
                "total": len(self.stems),
                "stems_that_are_base_lemmas": sum(
                    1 for morph in self.stems if morph in base_lemmas
                ),
            },
            "multi_role_morphs": {
                "total": sum(multi_role.values()),
                "by_role_count": multi_role,
            },
        }
