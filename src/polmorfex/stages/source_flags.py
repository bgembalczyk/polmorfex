"""Which sources a collected item came from, as a bit mask."""

from enum import IntFlag


class SourceFlag(IntFlag):
    """One bit per imported source; names are the manifest ids."""

    MORPHYNET = 1 << 0
    UNISEGMENTS_METAMORPHOSIS = 1 << 1
    SGJP = 1 << 2
    POLIMORF = 1 << 3
    NKJP1M = 1 << 4

    @property
    def source_id(self) -> str:
        """Directory name of the source."""
        return str(self.name).lower()

    @property
    def column(self) -> str:
        """Name of the flag column in the stage tables."""
        return f"in_{self.source_id.removeprefix('unisegments_')}"


ALL_SOURCES: tuple[SourceFlag, ...] = tuple(SourceFlag)
# MorphyNet is derivational only, so it never marks inflections.
INFLECTION_SOURCES: tuple[SourceFlag, ...] = ALL_SOURCES[1:]


def source_names(mask: int) -> list[str]:
    """Return ids of the sources set in ``mask``, in bit order."""
    return [source.source_id for source in ALL_SOURCES if mask & source]


def format_sources(mask: int) -> str:
    """Format ``mask`` as the value of a ``sources`` column."""
    return ",".join(sorted(source_names(mask)))


def flag_columns(sources: tuple[SourceFlag, ...]) -> list[str]:
    """Return the 0/1 column names followed by ``source_count``."""
    return [*(source.column for source in sources), "source_count"]


def format_flags(mask: int, sources: tuple[SourceFlag, ...]) -> str:
    """Return the values matching :func:`flag_columns`."""
    bits = "\t".join("1" if mask & source else "0" for source in sources)
    return f"{bits}\t{mask.bit_count()}"
