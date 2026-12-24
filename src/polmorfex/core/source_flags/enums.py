"""The ``SourceFlag`` and ``Capability`` enums."""

from enum import IntEnum, StrEnum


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


class Capability(StrEnum):
    """One kind of data the pipeline takes from a source."""

    # Every source contributes words to Stage 01.
    WORDS = "words"
    # Its words are spared by some of the Stage 01 filters.
    DICTIONARY = "dictionary"
    # Its lemmas are marked in the ``in_<name>`` columns of Stage 03a.
    LEMMAS = "lemmas"
    # Its forms and tags make the inflection pairs of Stage 02.
    INFLECTIONS = "inflections"
    # Its links make the derivation pairs of Stage 02.
    DERIVATIONS = "derivations"
    # Its word relations are written by Stage 01.
    RELATIONS = "relations"
    # It marks morph boundaries, which Stage 04 carries to its result.
    BOUNDARIES = "boundaries"
    # It counts occurrences of the forms.
    FREQUENCIES = "frequencies"
    # Stage 02 reads its list of affixes to trust a Polish WFN cut.
    AFFIX_LISTS = "affix_lists"
