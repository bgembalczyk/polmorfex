"""The Stage 00c adapter of korba."""

import json
from typing import TYPE_CHECKING, Any
from xml.etree import ElementTree as ET

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers import Entry
from polmorfex.readers.lexical import TEI_NS, korba_segment_record

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row


def element(data: dict[str, Any]) -> ET.Element:
    """Rebuild an XML element from its JSON data."""
    elem = ET.Element(data["tag"], data.get("attributes", {}))
    elem.text = data.get("text")
    elem.tail = data.get("tail")
    for child in data.get("children", []):
        elem.append(element(child))
    return elem


def korba(row: Row) -> Iterator[Entry]:
    """Parse the ``orth`` row of a KORBA token into entries."""
    if row["source_field"] != "orth":
        return
    seg = ET.Element(f"{TEI_NS}seg")
    fs = ET.SubElement(seg, f"{TEI_NS}fs")
    orth = ET.SubElement(fs, f"{TEI_NS}f", {"name": "orth"})
    ET.SubElement(orth, f"{TEI_NS}string").text = text(row, "orth")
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
