"""Stage 00b cleanup of the NKJP1M token cells, and its reading.

A lemma equal to its token is not stored. A broken lemma goes to
``deferred``, and its cell holds a marker, as an empty cell already
means the token.
"""

from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.item_deferral import DeferredItem
from polmorfex.pipeline.text_cleanup import ZERO_WIDTH_RE

if TYPE_CHECKING:
    from collections.abc import Mapping

NKJP_SOURCE = "nkjp1m"
NKJP_LEMMAS_KEY = "restated_lemmas"
DEFERRED_LEMMA = "_"
WRONG_AGGLUTINATE_LEMMA = "wrong_agglutinate_lemma"
AFFIX_NOTATION_LEMMA = "affix_notation_lemma"


def broken_lemma(lemma: str, tag: str) -> str:
    """Return why ``lemma`` is broken, or ``""`` if it is not."""
    if tag.partition(":")[0] == "aglt" and lemma != "być":
        return WRONG_AGGLUTINATE_LEMMA
    if lemma.startswith("+") and lemma != "+":
        return AFFIX_NOTATION_LEMMA
    return ""


def clean_token_cells(row: dict[str, str]) -> list[DeferredItem]:
    """Shorten the plain cells of ``row``; return the broken ones."""
    token = row["tokens"] = ZERO_WIDTH_RE.sub("", row["tokens"])
    lemma = row["lemmas"]
    if not lemma:
        msg = f"Token without a lemma: {row}"
        raise ValueError(msg)
    if reason := broken_lemma(lemma, row.get("tags", "")):
        row["lemmas"] = DEFERRED_LEMMA
        return [DeferredItem("", lemma, reason, "lemmas")]
    if lemma == token:
        row["lemmas"] = ""
    elif lemma == DEFERRED_LEMMA:
        msg = f"Lemma {lemma!r} marks a deferred one: {row}"
        raise ValueError(msg)
    return []


def lemmas_metadata() -> dict[str, Any]:
    """Describe the stored lemmas for ``SUMMARY.yaml``."""
    return {
        "column": "lemmas",
        "empty_means": "tokens",
        "deferred": DEFERRED_LEMMA,
    }


def restore_lemma(cells: dict[str, str], meta: Mapping[str, str]) -> None:
    """Put the lemma back into the JSON cells of one token.

    A deferred lemma is not read back, so it is empty.
    """
    column = meta["column"]
    if not cells[column]:
        cells[column] = cells[meta["empty_means"]]
    elif cells[column] == json_text(meta["deferred"]):
        cells[column] = json_text("")
