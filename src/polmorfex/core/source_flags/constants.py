"""Constants and lookup tables derived from ``SourceFlag``."""

from polmorfex.core.morphology import EMPTY_CELL
from polmorfex.core.source_flags.source_flag import SourceFlag

ALL_SOURCES: tuple[SourceFlag, ...] = tuple(SourceFlag)
# Sources of lemmas; Polish WFN only links lemmas listed elsewhere.
LEMMA_SOURCES: tuple[SourceFlag, ...] = (
    SourceFlag.MORPHYNET,
    SourceFlag.UNISEGMENTS_METAMORPHOSIS,
    SourceFlag.SGJP,
    SourceFlag.POLIMORF,
    SourceFlag.NKJP1M,
    SourceFlag.KORBA,
)
# MorphyNet is derivational only, so it never marks inflections.
INFLECTION_SOURCES: tuple[SourceFlag, ...] = LEMMA_SOURCES[1:]

MASKS = range(1 << len(ALL_SOURCES))
FULL_NAMES = tuple(
    ",".join(sorted(s.source_id for s in ALL_SOURCES if mask & s))
    for mask in MASKS
)
SHORT_NAMES = tuple(
    ",".join(sorted(s.short_name for s in ALL_SOURCES if mask & s))
    or EMPTY_CELL
    for mask in MASKS
)
MASK_BY_NAME: dict[str, SourceFlag] = {
    name: source
    for source in ALL_SOURCES
    for name in (source.source_id, source.short_name)
}

# SPDX IDs of open licenses used by project sources.
PUBLIC_LICENSES = frozenset(
    {
        "BSD-2-Clause",
        "CC0-1.0",
        "CC-BY-4.0",
        "CC-BY-SA-3.0",
        "CC-BY-SA-4.0",
        "GPL-3.0-only",
        "LicenseRef-plWordNet",
    }
)

# Openly licensed, but their manifests forbid committing any of their
# text: offensive posts, anonymised only partly.
NEVER_SAMPLED = frozenset({"ban_pl"})
