"""The ``Capability`` enum: what the pipeline uses a source for."""

from enum import StrEnum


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
