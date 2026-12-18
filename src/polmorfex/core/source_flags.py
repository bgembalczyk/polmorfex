"""Which sources an item came from, as a bit mask."""

from enum import IntEnum
from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.morphology import EMPTY_CELL
from polmorfex.sources import load_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


class SourceFlag(IntEnum):
    """One bit per imported source; names are the manifest ids.

    Not an ``IntFlag``: combining masks must stay plain ``int``
    arithmetic, which runs tens of millions of times.
    """

    MORPHYNET = 1 << 0
    UNISEGMENTS_METAMORPHOSIS = 1 << 1
    SGJP = 1 << 2
    POLIMORF = 1 << 3
    NKJP1M = 1 << 4
    POLISH_WFN = 1 << 5
    KORBA = 1 << 6

    @property
    def source_id(self) -> str:
        """Directory name of the source."""
        return str(self.name).lower()

    @property
    def short_name(self) -> str:
        """Source name as used in the ``in_<name>`` columns."""
        return self.source_id.removeprefix("unisegments_")

    @property
    def column(self) -> str:
        """Name of the flag column in the stage tables."""
        return f"in_{self.short_name}"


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

_MASKS = range(1 << len(ALL_SOURCES))
_FULL_NAMES = tuple(
    ",".join(sorted(s.source_id for s in ALL_SOURCES if mask & s))
    for mask in _MASKS
)
_SHORT_NAMES = tuple(
    ",".join(sorted(s.short_name for s in ALL_SOURCES if mask & s))
    or EMPTY_CELL
    for mask in _MASKS
)
_MASK_BY_NAME: dict[str, SourceFlag] = {
    name: source
    for source in ALL_SOURCES
    for name in (source.source_id, source.short_name)
}


def source_names(mask: int) -> list[str]:
    """Return ids of the sources set in ``mask``, in bit order."""
    return [source.source_id for source in ALL_SOURCES if mask & source]


def format_sources(mask: int) -> str:
    """Format ``mask`` as the value of a ``sources`` column."""
    return _FULL_NAMES[mask]


def format_short_sources(mask: int) -> str:
    """Format ``mask`` with short names and ``-`` for none."""
    return _SHORT_NAMES[mask]


def flag_columns(sources: tuple[SourceFlag, ...]) -> list[str]:
    """Return the 0/1 column names followed by ``source_count``."""
    return [*(source.column for source in sources), "source_count"]


@cache
def format_flags(mask: int, sources: tuple[SourceFlag, ...]) -> str:
    """Return the values matching :func:`flag_columns`."""
    bits = "\t".join("1" if mask & source else "0" for source in sources)
    return f"{bits}\t{mask.bit_count()}"


def mask_from_flags(
    cells: Iterable[str],
    sources: tuple[SourceFlag, ...],
) -> int:
    """Pack ``0``/``1`` source flag cells matching ``sources``."""
    mask = 0
    for source, cell in zip(sources, cells, strict=True):
        if cell == "1":
            mask |= source
    return mask


def mask_from_csv(sources: str) -> int:
    """Pack a comma-separated source string into a bit mask."""
    mask = 0
    for token in sources.split(","):
        source = _MASK_BY_NAME.get(token.strip())
        if source is not None:
            mask |= source
    return mask


# SPDX IDs of open licenses used by project sources.
_PUBLIC_LICENSES = frozenset(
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
_NEVER_SAMPLED = frozenset({"ban_pl"})


def public_source_mask(sources_dir: Path) -> int:
    """Read which pipeline sources declare an accepted open license."""
    mask = 0
    for source in ALL_SOURCES:
        path = sources_dir / "lexical" / source.source_id / "SOURCE.yaml"
        if (
            path.is_file()
            and load_manifest(path).license_spdx in _PUBLIC_LICENSES
        ):
            mask |= source
    return mask


def public_source_ids(sources_dir: Path) -> frozenset[str]:
    """Return the ids of the sources whose values may be committed."""
    found: set[str] = set()
    for path in sources_dir.glob("*/*/SOURCE.yaml"):
        manifest = load_manifest(path)
        if manifest.license_spdx in _PUBLIC_LICENSES:
            found.add(manifest.source_id)
    return frozenset(found) - _NEVER_SAMPLED
