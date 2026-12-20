"""The Stage 00b table of CCPL: a row for each token of a sentence.

A Stage 00a record of CCPL is a sentence, or a document without
sentences, as a tree. Stage 00b spreads the tags directly under it over
columns: ``ns`` (the tokens followed by no space) and ``chunk``, and
for the tokens (the ``tok`` tags) the columns of their content, below.
``token_rows`` gives every token a row. A document that is not
well-formed XML keeps its ``parse_error`` and ``raw_xml``. The
document, layer, path and tag of the record are not kept.

A token holds one ``orth`` (the form), one or more ``lex`` (an analysis
with its ``base`` and ``ctag``, always marked ``disamb="1"``) and any
number of ``ann`` (a ``chan`` of proper names, maybe the ``head``, and
a number as ``text``), in this order. The columns are ``orth``,
``lex.base`` and ``lex.ctag``, the last two lists with one element for
each ``lex``. The ``ann`` elements and the ``lex`` directly under the
sentence are accepted but not kept, as nothing reads them. The
whitespace between elements is not kept, and nothing else is accepted.
"""

from polmorfex.pipeline.ccpl_table.constants import (
    CHILD_KEYS,
    COLUMNS,
    DISAMBIGUATED,
    ERROR_KEYS,
    JSON_COLUMNS,
    LISTED,
    NS,
    RECORD_KEYS,
    SENTENCE_COLUMNS,
    TOKEN_COLUMNS,
    TOKEN_ROWS,
)
from polmorfex.pipeline.ccpl_table.functions import (
    check,
    json_text,
    split_record,
)
from polmorfex.pipeline.ccpl_table.tokens import (
    blank,
    build_token,
    split_token,
    text_of,
)

__all__ = [
    "CHILD_KEYS",
    "COLUMNS",
    "DISAMBIGUATED",
    "ERROR_KEYS",
    "JSON_COLUMNS",
    "LISTED",
    "NS",
    "RECORD_KEYS",
    "SENTENCE_COLUMNS",
    "TOKEN_COLUMNS",
    "TOKEN_ROWS",
    "blank",
    "build_token",
    "check",
    "json_text",
    "split_record",
    "split_token",
    "text_of",
]
