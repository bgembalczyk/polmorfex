"""The Stage 00b table of CCPL: a row for each token of a sentence.

A Stage 00a record of CCPL is a sentence, or a document without
sentences, as a tree. Stage 00b spreads the tags directly under it over
columns: ``ns`` (the tokens followed by no space) and ``chunk``, and
for the tokens (the ``tok`` tags) the columns of their content, below.
``token_rows`` gives every token a row, without the number of the
sentence or the token: the rows of a sentence follow one another, and
the row that is not a token has no analyses (``lex.base``). A document
that is not well-formed XML keeps its ``parse_error`` and ``raw_xml``.
The document, layer, path, tag and ``id`` of the record are not kept.

A token holds one ``orth`` (the form), one or more ``lex`` (an analysis
with its ``base`` and ``ctag``, always marked ``disamb="1"``) and any
number of ``ann`` (a ``chan`` of proper names, maybe the ``head``, and
a number as ``text``), in this order. The columns are ``orth``,
``lex.base`` and ``lex.ctag``, the last two lists with one element for
each ``lex``. The ``ann`` elements and the ``lex`` directly under the
sentence are accepted but not kept, as nothing reads them. The
whitespace between elements is not kept, and nothing else is accepted.

The tokens that make up one past or conditional form of a verb are
merged into one token before the rows are made: ``kupiła`` + ``m``
(``praet`` + ``aglt``), ``chciał`` + ``by`` (``praet`` + ``qub``) and
``chciał`` + ``by`` + ``m``. The merged token has the joined ``orth``,
the lemma of the verb, an SGJP tag ``praet:number:gender:person:aspect``
(or ``cond:...``; the person is ``ter`` without an agglutinant) and the
``ns`` of its last segment. Its ``segments`` hold the original tokens
(``orth``, ``lex.base``, ``lex.ctag``, ``ns``); other tokens have
``[]``. A group is merged only if each token but the last is followed
by no space, each token has one analysis, and the verb and the
agglutinant agree in number; otherwise every token stays as it was.
Stage 00b moves all merged tokens with their segments to ``deferred/``.
The active table omits the four ``segments.*`` columns.
"""

from polmorfex.source_modules.ccpl.table.constants import (
    CHILD_KEYS,
    COLUMNS,
    DISAMBIGUATED,
    ERROR_KEYS,
    JSON_COLUMNS,
    LISTED,
    NS,
    RECORD_KEYS,
    SEGMENT_COLUMNS,
    SEGMENT_KEYS,
    SENTENCE_COLUMNS,
    TOKEN_COLUMNS,
    TOKEN_ROWS,
)
from polmorfex.source_modules.ccpl.table.functions import (
    check,
    json_text,
    merge_verbs,
    recover_tokens,
    split_record,
)
from polmorfex.source_modules.ccpl.table.named_tuples import Found
from polmorfex.source_modules.ccpl.table.tokens import (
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
    "SEGMENT_COLUMNS",
    "SEGMENT_KEYS",
    "SENTENCE_COLUMNS",
    "TOKEN_COLUMNS",
    "TOKEN_ROWS",
    "Found",
    "blank",
    "build_token",
    "check",
    "json_text",
    "merge_verbs",
    "recover_tokens",
    "split_record",
    "split_token",
    "text_of",
]
