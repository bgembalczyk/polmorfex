"""Constants of the ``ccpl_table`` stage."""

from polmorfex.pipeline.token_rows import TokenRows

SENTENCE_COLUMNS = (
    "id",
    "orth",
    "lex.base",
    "lex.ctag",
    "ns",
    "chunk",
    "parse_error",
    "raw_xml",
    "dataset",
)
COLUMNS = SENTENCE_COLUMNS
JSON_COLUMNS = tuple(name for name in COLUMNS if name not in {"id", "dataset"})
# The columns of the content of a token: one element for each token.
TOKEN_COLUMNS = ("orth", "lex.base", "lex.ctag")
# Each token has a row: its content, and whether a space follows it.
TOKEN_ROWS = TokenRows(
    TOKEN_COLUMNS, positions=("ns",), shared=("id", "dataset")
)
# The tags whose elements are listed in a column of their own.
LISTED = ("tok", "lex", "chunk")
NS = "ns"
ERROR_KEYS = frozenset({"parse_error", "raw_xml"})
RECORD_KEYS = frozenset({"tag", "attributes", "text", "tail", "children"})
CHILD_KEYS = frozenset({"tag", "tail"})
TOKEN_KEYS = frozenset({"tag", "text", "tail", "children"})
DISAMBIGUATED = {"disamb": "1"}
