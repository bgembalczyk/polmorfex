"""The ``SplitReason`` enum."""

from enum import StrEnum


class SplitReason(StrEnum):
    """Why a pair could not be split."""

    STEM_MISMATCH = "stem_mismatch"
    PREFIX_MISMATCH = "prefix_mismatch"
    AFFIX_NOT_IN_WORD = "affix_not_in_word"
    PLUS_IN_WORD = "plus_in_word"
