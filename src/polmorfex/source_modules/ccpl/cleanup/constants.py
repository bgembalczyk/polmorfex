"""Constants of the CCPL cleanup code."""

import re

CCPL_SOURCE = "ccpl"
BAD_UNICODE_CATEGORIES = frozenset({"Cf", "Cc", "Cs", "Co", "Mn", "Mc", "Me"})
CTAG_RE = re.compile(r"^[a-z0-9]+(?::|$)")
EMOTICON_RE = re.compile(r"x+d+|d+x+")
REPEATED_RE = re.compile(r"(?P<znak>[a-ząćęłńóśźż])(?P=znak){2,}")
CAMELCASE_RE = re.compile(r"[a-ząćęłńóśźż][A-ZĄĆĘŁŃÓŚŹŻ]")
PAST_ENDINGS_RE = re.compile(
    r"(?:ałem|ałam|iłem|iłam|yłem|yłam|ełem|ełam|"
    r"ałeś|ałaś|iłeś|iłaś|yłeś|yłaś|ełeś|ełaś|"
    r"aliśmy|ałyśmy|iliśmy|iłyśmy|yliśmy|yłyśmy|eliśmy|ełyśmy|"
    r"aliście|ałyście|iliście|iłyście|yliście|yłyście|eliście|ełyście)$"
)
PL_DIACRITICS: dict[str, str] = {
    "ą": "a",
    "ć": "c",
    "ę": "e",
    "ł": "l",
    "ń": "n",
    "ó": "o",
    "ś": "s",
    "ź": "z",
    "ż": "z",
}
ROMAN_PROTECTED_POS = frozenset(
    {"ppron12", "ppron3", "prep", "conj", "comp", "qub", "aglt"}
)
ROMAN_CHECK_POS = frozenset({"num", "adj", "subst", "brev"})
SINGLE_LETTER_ALLOWED_POS = frozenset(
    {"prep", "conj", "qub", "comp", "interj", "aglt"}
)

__all__ = [
    "BAD_UNICODE_CATEGORIES",
    "CAMELCASE_RE",
    "CCPL_SOURCE",
    "CTAG_RE",
    "EMOTICON_RE",
    "PAST_ENDINGS_RE",
    "PL_DIACRITICS",
    "REPEATED_RE",
    "ROMAN_CHECK_POS",
    "ROMAN_PROTECTED_POS",
    "SINGLE_LETTER_ALLOWED_POS",
]
