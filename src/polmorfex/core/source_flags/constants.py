"""The source registry and the lookup tables derived from it."""

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.source_flags.enums import Capability, SourceFlag
from polmorfex.core.source_flags.registry import (
    SourceSet,
)
from polmorfex.core.source_flags.source_spec import SourceSpec

# Every source the pipeline can read, with what it uses it for. A
# manifest without an entry here is refused before any stage runs.
SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec.of(
        "morphynet",
        Capability.DICTIONARY,
        Capability.LEMMAS,
        Capability.DERIVATIONS,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "unisegments_metamorphosis",
        Capability.DICTIONARY,
        Capability.LEMMAS,
        Capability.INFLECTIONS,
        Capability.RELATIONS,
        Capability.BOUNDARIES,
        annotation="manual",
    ),
    SourceSpec.of(
        "sgjp",
        Capability.DICTIONARY,
        Capability.LEMMAS,
        Capability.INFLECTIONS,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "polimorf",
        Capability.DICTIONARY,
        Capability.LEMMAS,
        Capability.INFLECTIONS,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "nkjp1m",
        Capability.LEMMAS,
        Capability.INFLECTIONS,
        Capability.RELATIONS,
        Capability.FREQUENCIES,
    ),
    SourceSpec.of(
        "polish_wfn",
        Capability.DICTIONARY,
        Capability.DERIVATIONS,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "korba",
        Capability.LEMMAS,
        Capability.INFLECTIONS,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "kaikki_plwiktionary",
        Capability.DICTIONARY,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "kaikki_enwiktionary",
        Capability.DICTIONARY,
        Capability.RELATIONS,
    ),
    SourceSpec.of(
        "plwordnet",
        Capability.DICTIONARY,
        Capability.RELATIONS,
    ),
    SourceSpec.of("ccpl", Capability.RELATIONS),
    SourceSpec.of("obserwatorium_uw", Capability.RELATIONS),
    SourceSpec.of("klauze_dog_names", Capability.RELATIONS),
    SourceSpec.of("it_english_borrowings", Capability.RELATIONS),
    SourceSpec.of(
        "wiktionary_prefixes",
        Capability.AFFIX_LISTS,
        affix_type="prefix",
    ),
    SourceSpec.of(
        "wiktionary_suffixes",
        Capability.AFFIX_LISTS,
        affix_type="suffix",
    ),
    SourceSpec.of("ojikm_slownik"),
    SourceSpec.of("zabawa_english_loans"),
    SourceSpec.of("ban_pl_vulgarisms"),
    SourceSpec.of("8tags"),
    # Openly licensed, but its manifest forbids committing any of its
    # text: offensive posts, anonymised only partly.
    SourceSpec.of("ban_pl", sampled=False),
    SourceSpec.of("mtg_sociolect_wojcik"),
    SourceSpec.of("ojikm_korpus"),
    SourceSpec.of("polish_youth_slang_classification"),
    SourceSpec.of("psychatog_mtg_slang"),
    SourceSpec.of("slangu_pl"),
)
SPECS_BY_ID: dict[str, SourceSpec] = {spec.source_id: spec for spec in SOURCES}


ALL_SOURCES: tuple[SourceFlag, ...] = tuple(SourceFlag)
# Sources of lemmas; Polish WFN only links lemmas listed elsewhere.
LEMMA_SOURCES: tuple[SourceFlag, ...] = tuple(
    flag
    for flag in SourceFlag
    if Capability.LEMMAS in SPECS_BY_ID[flag.source_id].capabilities
)
# MorphyNet is derivational only, so it never marks inflections.
INFLECTION_SOURCES: tuple[SourceFlag, ...] = tuple(
    flag
    for flag in SourceFlag
    if Capability.INFLECTIONS in SPECS_BY_ID[flag.source_id].capabilities
)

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

NEVER_SAMPLED = frozenset(
    spec.source_id for spec in SOURCES if not spec.sampled
)

# Declared and fetchable, but left out when no allowlist is given
# (``--all-sources``). Naming one in ``--config`` or ``--source`` still
# selects it.
DISABLED_BY_DEFAULT: SourceSet = SourceSet(
    "DISABLED_BY_DEFAULT",
    {
        "8tags",
        "ban_pl",
        "ban_pl_vulgarisms",
        "it_english_borrowings",
        "klauze_dog_names",
        "korba",
        "mtg_sociolect_wojcik",
        "ojikm_korpus",
        "ojikm_slownik",
        "polish_youth_slang_classification",
        "psychatog_mtg_slang",
        "slangu_pl",
        "zabawa_english_loans",
    },
)
