"""The Stage 00c adapter of ``korba``."""

import json
from typing import TYPE_CHECKING
from xml.etree.ElementTree import Element, SubElement

from polmorfex.pipeline.normalized_words.functions import element, text
from polmorfex.readers import Entry
from polmorfex.readers.lexical import TEI_NS
from polmorfex.source_modules.korba.parsers import korba_segment_record

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row


def korba(row: Row) -> Iterator[Entry]:
    """Parse the ``orth`` row of a KORBA token into entries."""
    if row["source_field"] != "orth":
        return
    seg = Element(f"{TEI_NS}seg")
    fs = SubElement(seg, f"{TEI_NS}fs")
    orth = SubElement(fs, f"{TEI_NS}f", {"name": "orth"})
    SubElement(orth, f"{TEI_NS}string").text = text(row, "orth")
    for field in ("interps", "disamb"):
        if row[field]:
            fs.append(element(json.loads(row[field])))
    if record := korba_segment_record(seg):
        form, lemmas, meta, tag = record
        yield Entry(
            form,
            lemmas[0],
            tag,
            token=True,
            inflection=(tuple(lemmas), meta, tag),
        )
