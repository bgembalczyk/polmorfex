"""The Stage 00c adapter of ``nkjp1m``."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.types import Inflection
from polmorfex.readers.base import Entry, tag_pos_meta
from polmorfex.readers.base.entry import Analysis, Context

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.lifted_tables.row import Row


def nkjp_entry(form: str, lemma: str, tag: str, rich_tag: str | None) -> Entry:
    """Normalize one token and its optional rich annotation."""
    meta = tag_pos_meta(rich_tag) if rich_tag is not None else 0
    return Entry(
        form,
        lemma,
        tag,
        token=True,
        inflection=Inflection(
            (lemma,), meta, tag if rich_tag is None else rich_tag
        )
        if lemma
        else None,
    )


def nkjp(row: Row) -> Iterator[Entry]:
    """Parse an NKJP1M row into an entry with its analysis and place."""
    lemma = json.loads(row["lemmas"])
    tag = json.loads(row.get("tags") or "null")
    pos = json.loads(row.get("poses") or "null")
    coarse = json.loads(row.get("cposes") or "null")
    nps = json.loads(row.get("nps") or "null")
    entry = nkjp_entry(
        row.text("word"),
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
    index = row["token_index"]
    yield entry._replace(
        analyses=(analysis,),
        context=Context(
            int(row["source_row"]),
            int(index) if index else None,
            no_space_before=nps if isinstance(nps, bool) else None,
        ),
    )
