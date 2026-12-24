"""Patterns the filter functions match against."""

import re

URL = re.compile(
    r"https?:|://|www\.|\S@\S|^@"
    r"|\.(?:pl|com|net|org|eu|de|ru|uk|info|io|tv|biz|gov|edu)(?:[/:?]|$)"
)
NUMBER = r"\d+(?:[.,]\d+)?"
UNITS = (
    "mm|cm|nm|km|m|dag|kg|mg|g|t|ml|l|ha|zł|zl|gr|pln|usd|eur|mln|mld|tys|k|"
    "kw|mw|gw|w|v|mah|ah|khz|mhz|ghz|hz|kb|mb|gb|tb|px|p|x|kmh|km/h|mph|"
    "sek|s|min|h|godz|lat|r|%"
)
NUMBER_WITH_UNIT = re.compile(rf"{NUMBER}(?:[-x]{NUMBER})?-?(?:{UNITS})\.?")
# A number with an ending or a second part: ``5ty``, ``10-latek``.
NUMBER_WORD = re.compile(
    rf"{NUMBER}(?:-{NUMBER})?-?[^\W\d_]+(?:-[^\W\d_]+)*\.?"
)
# Leetspeak swaps a letter or two for look-alike digits.
LEET_DIGITS = re.compile(r"[013457]{1,2}")
# A word counts as leetspeak only with this many letters or more.
LEET_MIN_LETTERS = 3
ROMAN = re.compile(
    r"(?=[ivxlcdm]{2})m{0,3}(?:cm|cd|d?c{0,3})"
    r"(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
)

__all__ = [
    "LEET_DIGITS",
    "LEET_MIN_LETTERS",
    "NUMBER",
    "NUMBER_WITH_UNIT",
    "NUMBER_WORD",
    "ROMAN",
    "UNITS",
    "URL",
]
