"""Constants of the ``ccpl_table`` stage."""

import re

from polmorfex.pipeline.token_rows import TokenRows

# What a token says, and the tokens it was merged from.
CONTENT_COLUMNS = ("orth", "lex.base", "lex.ctag")
NS = "ns"
SEGMENTS = "segments"
SEGMENT_KEYS = (*CONTENT_COLUMNS, NS)
SEGMENT_COLUMNS = tuple(f"{SEGMENTS}.{key}" for key in SEGMENT_KEYS)
SENTENCE_COLUMNS = (
    *CONTENT_COLUMNS,
    *SEGMENT_COLUMNS,
    NS,
    "dataset",
)
COLUMNS = SENTENCE_COLUMNS
JSON_COLUMNS = tuple(name for name in COLUMNS if name != "dataset")
# The columns of the content of a token: one element for each token.
TOKEN_COLUMNS = (*CONTENT_COLUMNS, *SEGMENT_COLUMNS)
# Each token has a row: its content, and whether a space follows it.
TOKEN_ROWS = TokenRows(
    TOKEN_COLUMNS, positions=(NS,), shared=("dataset",), numbered=False
)
# The tags whose elements are listed in a column of their own.
LISTED = ("tok", "lex", "chunk")
ERROR_KEYS = frozenset({"parse_error", "raw_xml"})
CHUNK_KEYS = frozenset({"tag", "attributes", "text", "tail"})
CHUNK_ATTRIBUTES = frozenset({"id", "type"})
# The parts of a broken document that tell where a token and a
# sentence begin and end.
MARKS = re.compile(r"<tok>|</tok>|<ns\s*/>|<sentence\b[^>]*>|</sentence>")
NS_MARK = re.compile(r"<ns\s*/>")
ORTH = re.compile(r"<orth>(?P<orth>[^<]*)</orth>")
RECORD_KEYS = frozenset({"tag", "attributes", "text", "tail", "children"})
CHILD_KEYS = frozenset({"tag", "tail"})
TOKEN_KEYS = frozenset({"tag", "text", "tail", "children"})
DISAMBIGUATED = {"disamb": "1"}
# The agglutinants of the verb "być": the form, its number and person.
AGLUTINANTS = {
    "m": ("sg", "pri"),
    "em": ("sg", "pri"),
    "ś": ("sg", "sec"),
    "eś": ("sg", "sec"),
    "śmy": ("pl", "pri"),
    "ście": ("pl", "sec"),
}
NUMBERS = frozenset({"sg", "pl"})
PAST_FIELDS = (4, 5)
AGLT_FIELDS = 3  # aglt:number:person, then aspect and "wok"
PAST_MARKS = frozenset({"agl", "nagl"})
CONDITIONAL_PERSON = "ter"

__all__ = [
    "AGLT_FIELDS",
    "AGLUTINANTS",
    "CHILD_KEYS",
    "CHUNK_ATTRIBUTES",
    "CHUNK_KEYS",
    "COLUMNS",
    "CONDITIONAL_PERSON",
    "CONTENT_COLUMNS",
    "DISAMBIGUATED",
    "ERROR_KEYS",
    "JSON_COLUMNS",
    "LISTED",
    "MARKS",
    "NS",
    "NS_MARK",
    "NUMBERS",
    "ORTH",
    "PAST_FIELDS",
    "PAST_MARKS",
    "RECORD_KEYS",
    "SEGMENTS",
    "SEGMENT_COLUMNS",
    "SEGMENT_KEYS",
    "SENTENCE_COLUMNS",
    "TOKEN_COLUMNS",
    "TOKEN_KEYS",
    "TOKEN_ROWS",
]
