"""Stage 00b tables with one row for each token of a record.

A record of CCPL or NKJP1M is a sentence whose tokens sit in parallel
lists. Stage 00b gives each token a row of its own, with the position
of the record in Stage 00a (``sentence``, counted from 1 over all the
files of the source) and the number of the token in it
(``token_index``, from 1). Each cell of a token is one JSON value.

The cells that belong to the sentence and not to a token are kept in
one more row without ``token_index``, but only if the sentence has any
or has no tokens at all. Stage 00c puts the rows of a sentence back
together in ``read_raw_records``.
"""

from polmorfex.pipeline.token_rows.constants import INDEX, RECORD
from polmorfex.pipeline.token_rows.functions import refuse
from polmorfex.pipeline.token_rows.token_rows import TokenRows

__all__ = [
    "INDEX",
    "RECORD",
    "TokenRows",
    "refuse",
]
