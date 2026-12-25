"""The Stage 00c adapter of ``ccpl``."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.normalized_words.functions import element
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.readers.base.entry import Analysis, Context, Part
from polmorfex.source_modules.ccpl.functions import ccl_token

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.lifted_tables.row import Row


def ccpl_analyses(lex: list[dict[str, Any]]) -> tuple[Analysis, ...]:
    """Return the analyses of the ``lex`` elements, lemma with tag."""
    found = []
    for item in lex:
        values = {
            child["tag"]: child.get("text", "") for child in item["children"]
        }
        tag = values.get("ctag", "")
        found.append(
            Analysis(values.get("base", ""), pos=tag.split(":")[0], tag=tag)
        )
    return tuple(found)


def ccpl_parts(segments: list[dict[str, Any]]) -> tuple[Part, ...]:
    """Return the original segments of a merged token, with offsets."""
    parts = []
    start = 0
    for segment in segments:
        orth = segment["orth"] or ""
        analyses = tuple(
            Analysis(base, pos=ctag.split(":")[0], tag=ctag)
            for base, ctag in zip(
                segment["lex.base"], segment["lex.ctag"], strict=True
            )
        )
        parts.append(
            Part(
                orth,
                start,
                start + len(orth),
                no_space_after=segment["ns"],
                analyses=analyses,
            )
        )
        start += len(orth)
    return tuple(parts)


def ccpl(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the tokens of the CCPL sentences."""
    for row in rows:
        data = json.loads(row["token_record"])
        entry = ccl_token(element(data))
        ns = json.loads(row["ns"])
        yield Normalized(
            entry._replace(
                analyses=ccpl_analyses(
                    [c for c in data["children"] if c["tag"] == "lex"]
                ),
                parts=ccpl_parts(data.get("segments", [])),
                context=Context(no_space_after=ns),
            ),
            row,
        )
