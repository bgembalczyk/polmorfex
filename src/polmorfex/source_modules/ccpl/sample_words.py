"""The words of a CCPL record, for the Stage 00a samples."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.source_modules.ccpl.table import split_record

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


def orth_texts(node: object) -> Iterable[str]:
    """Yield the text of the ``orth`` elements of a CCL tree."""
    stack = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if item.get("tag") == "orth" and isinstance(item.get("text"), str):
                yield item["text"]
            stack.extend(reversed(item.get("children") or []))


def ccpl_words(record: Mapping[str, Any]) -> list[str]:
    """Return the forms of the tokens of a CCPL sentence.

    The tokens of one verb form are the form that Stage 00b merges them
    into, as the table of Stage 00b has a row of the merged token. The
    tokens of a document that is not XML are the ones it recovers.
    """
    tree = record.get("record")
    cells = {
        "id": "",
        "record": json.dumps(tree, ensure_ascii=False),
        "dataset": "",
    }
    try:
        row = split_record(cells)
    except ValueError:
        # Stage 00b refuses such a sentence; here it only has to be
        # sampled, so it keeps the forms of its tokens as they are.
        return list(orth_texts(tree))
    return [orth for orth in json.loads(row["orth"] or "[]") if orth]
