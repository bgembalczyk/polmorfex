"""The Stage 00c adapter of ``nkjp1m``."""

import json
from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers.base.entry import Analysis, Context
from polmorfex.source_modules.nkjp1m.reader import Nkjp1mReader

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry


def nkjp(row: Row) -> Iterator[Entry]:
    """Parse an NKJP1M row into an entry with its analysis and place."""
    lemma = json.loads(row["lemmas"])
    tag = json.loads(row.get("tags") or "null")
    pos = json.loads(row.get("poses") or "null")
    coarse = json.loads(row.get("cposes") or "null")
    nps = json.loads(row.get("nps") or "null")
    entry = Nkjp1mReader.parse_entry(
        text(row, "word"),
        lemma,
        tag if isinstance(tag, str) else "",
        tag if isinstance(tag, str) else pos if isinstance(pos, str) else None,
    )
    analysis = Analysis(
        entry.lemma,
        entry.homonym,
        pos if isinstance(pos, str) else "",
        tag if isinstance(tag, str) else "",
        coarse if isinstance(coarse, str) else "",
    )
    yield entry._replace(
        analyses=(analysis,),
        context=Context(
            int(row["source_row"]),
            int(row["token_index"]),
            no_space_before=nps if isinstance(nps, bool) else None,
        ),
    )
