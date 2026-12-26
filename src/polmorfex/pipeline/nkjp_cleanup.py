"""Stage 00b cleanup and deferral of the NKJP1M tokens.

A lemma equal to its token is not stored. A token with a broken lemma,
and one which the user listed, goes to ``deferred`` with all its cells.
"""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text
from polmorfex.pipeline.constants import SENTENCE_START_COLUMN
from polmorfex.pipeline.text_cleanup import ZERO_WIDTH_RE

if TYPE_CHECKING:
    from collections.abc import Mapping

WRONG_AGGLUTINATE_LEMMA = "wrong_agglutinate_lemma"
AFFIX_NOTATION_LEMMA = "affix_notation_lemma"
# Listed by the user on 2026-12-26; they defer correct data too.
SENTENCE_START_REASON = "sentence_start_token"
OTHER_LEMMA_REASON = "lemma_other_than_token"
NO_SPACE_REASON = "no_space_before"


class NkjpLemmas:
    """The token cells of ``nkjp1m``: cleaning, deferral, metadata."""

    @staticmethod
    def broken_lemma(lemma: str, tag: str) -> str:
        """Return why ``lemma`` is broken, or ``""`` if it is not."""
        if tag.partition(":")[0] == "aglt" and lemma != "być":
            return WRONG_AGGLUTINATE_LEMMA
        if lemma.startswith("+") and lemma != "+":
            return AFFIX_NOTATION_LEMMA
        return ""

    @staticmethod
    def clean(row: dict[str, str]) -> None:
        """Shorten the plain cells of one token."""
        token = row["tokens"] = ZERO_WIDTH_RE.sub("", row["tokens"])
        if not row["lemmas"]:
            msg = f"Token without a lemma: {row}"
            raise ValueError(msg)
        if row["lemmas"] == token:
            row["lemmas"] = ""

    @staticmethod
    def deferral(row: Mapping[str, str]) -> tuple[str, tuple[str, ...]]:
        """Return why the token of these JSON cells is deferred."""
        cells = {
            name: str(json.loads(row.get(name) or '""'))
            for name in ("tokens", "lemmas", "tags")
        }
        broken = NkjpLemmas.broken_lemma(cells["lemmas"], cells["tags"])
        NkjpLemmas.clean(cells)
        if broken:
            return broken, ("lemmas",)
        if row[SENTENCE_START_COLUMN]:
            return SENTENCE_START_REASON, (SENTENCE_START_COLUMN,)
        if cells["lemmas"]:
            return OTHER_LEMMA_REASON, ("lemmas",)
        if row.get("nps") == "true":
            return NO_SPACE_REASON, ("nps",)
        return "", ()

    @staticmethod
    def metadata() -> dict[str, Any]:
        """Describe the stored lemmas for ``SUMMARY.yaml``."""
        return {"column": "lemmas", "empty_means": "tokens"}

    @staticmethod
    def restore(cells: dict[str, str], meta: Mapping[str, str]) -> None:
        """Put the lemma back into the JSON cells of one token."""
        column = meta["column"]
        if cells[column] in {"", json_text("")}:
            cells[column] = cells[meta["empty_means"]]
