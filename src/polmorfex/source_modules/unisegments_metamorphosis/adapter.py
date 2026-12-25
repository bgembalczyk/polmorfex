"""The Stage 00c adapter of ``unisegments_metamorphosis``."""

import json
from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import tabular, text
from polmorfex.readers.base import InflectionMeta
from polmorfex.readers.base.entry import (
    Analysis,
    Entry,
    Feature,
    Morph,
)
from polmorfex.source_modules.unisegments_metamorphosis.constants import (
    UNISEGMENTS_COLUMNS,
)
from polmorfex.source_modules.unisegments_metamorphosis.parsers import (
    unisegments_pos,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.lifted_tables.row import Row


def unisegments_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
    """Read segmented entries from UniSegments pol-Metamorphosis."""
    for line in lines_iter:
        form, lemmas, upos, segmentation, *_ = line.split("\t")
        group = tuple(lemmas.split("|"))
        tags = unisegments_pos(upos, len(group))
        for i, lemma in enumerate(group):
            yield Entry(
                form,
                lemma,
                tags[i],
                segmentation=segmentation.replace(" ", ""),
                inflection=(group, int(InflectionMeta.HAS_NON_BREV), "")
                if i == 0
                else None,
            )


def unisegments(row: Row) -> Iterator[Entry]:
    """Normalize a segmented form with its grammar and spans."""
    form = text(row, "form")
    annotation = json.loads(text(row, "annotation_json") or "{}")
    groups = annotation.get("UD_feats", "").split("||")
    upos = text(row, "upos").split("|")
    entries = list(
        tabular(
            row,
            UNISEGMENTS_COLUMNS,
            unisegments_entries,
        )
    )
    morphs = tuple(
        morph_of(form, item["span"])
        for item in annotation.get("segmentation", [])
    )
    for number, entry in enumerate(entries):
        feats = groups[number] if len(groups) == len(entries) else ""
        yield entry._replace(
            analyses=(
                Analysis(
                    entry.lemma,
                    pos=upos[number] if len(upos) == len(entries) else upos[0],
                    features=tuple(
                        Feature(*pair.split("=", 1))
                        for pair in feats.split("|")
                        if "=" in pair
                    ),
                ),
            ),
            morphs=morphs,
        )


def morph_of(form: str, span: list[int]) -> Morph:
    """Return the morph of the characters ``span`` of ``form``."""
    contiguous = span == list(range(span[0], span[-1] + 1))
    return Morph(
        "".join(form[index] for index in span),
        span[0] if contiguous else None,
        span[-1] + 1 if contiguous else None,
        tuple(span),
    )
