"""The ``SourceFlag`` bit mask enum."""

from enum import IntEnum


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
