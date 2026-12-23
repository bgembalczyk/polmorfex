"""XML exporters of the ``raw_sources`` stage."""

import gzip
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.core.constants import XML_ID
from polmorfex.pipeline.raw_sources.constants import (
    LEXICON_DEPTH,
    LEXICON_RECORD_DEPTH,
)
from polmorfex.pipeline.raw_sources.hooks import (
    XML_ARCHIVE_RULES,
    XmlArchiveRules,
)

if TYPE_CHECKING:
    import zipfile

    from polmorfex.pipeline.raw_sources.tables import Tables


def xml_name(element: ET.Element) -> str:
    """Return the tag of ``element``, naming comments too."""
    tag: object = element.tag
    if isinstance(tag, str):
        return tag
    return "#comment" if tag is ET.Comment else "#processing_instruction"


def tag_name(element: ET.Element) -> str:
    """Return the tag of ``element`` without its namespace."""
    return xml_name(element).rsplit("}", 1)[-1]


def xml_data(
    element: ET.Element,
    records: list[tuple[str, ET.Element]] | None = None,
    split: str = "",
    path: str = "0",
) -> dict[str, object]:
    """Convert ``element`` into a nested dictionary."""
    result: dict[str, object] = {"tag": xml_name(element)}
    if element.attrib:
        result["attributes"] = element.attrib
    if element.text is not None:
        result["text"] = element.text
    if element.tail is not None:
        result["tail"] = element.tail
    if len(element):
        children: list[dict[str, object]] = []
        for number, child in enumerate(element):
            child_path = f"{path}/{number}"
            if records is not None and tag_name(child) == split:
                records.append((child_path, child))
                children.append({"record_path": child_path})
            else:
                children.append(xml_data(child, records, split, child_path))
        result["children"] = children
    return result


def export_xml_archive(tables: Tables, archive: zipfile.ZipFile) -> None:
    """Export the XML documents of ``archive`` as ``records``.

    There is no ``documents`` table: the skeleton of a document only
    links its records, and KORBA headers only describe the texts. A
    document that does not parse becomes one row with an empty
    ``node_path``; its ``record`` holds ``parse_error`` and ``raw_xml``.
    A CCPL document without sentences becomes one row of its root
    element, which Stage 00b needs to mark it.
    """
    records = tables.jsonl(
        "records",
        ("member", "layer", "node_path", "tag", "id", "record"),
        ("record",),
    )
    rules = XML_ARCHIVE_RULES.get(tables.source, XmlArchiveRules())
    for member in archive.infolist():
        if member.is_dir() or member.filename.startswith("__MACOSX/"):
            continue
        layer = Path(member.filename).name if rules.layer_from_name else "ccl"
        data = archive.read(member)
        try:
            root = ET.fromstring(  # noqa: S314
                data,
                parser=ET.XMLParser(  # noqa: S314
                    target=ET.TreeBuilder(
                        insert_comments=True, insert_pis=True
                    )
                ),
            )
        except ET.ParseError as exc:
            error = str(exc)
            raw_xml = data.decode("utf-8")
            tables.row(
                records,
                (
                    member.filename,
                    layer,
                    "",
                    "",
                    "",
                    {"parse_error": error, "raw_xml": raw_xml},
                ),
            )
            continue
        split = {
            "ann_morphosyntax.xml": "seg",
            "ann_segmentation.xml": "seg",
            "text.xml": "ab",
            "ccl": "sentence",
        }.get(layer, "")
        found: list[tuple[str, ET.Element]] = []
        document = xml_data(root, found, split)
        if not found and rules.root_row_when_empty:
            tables.row(
                records,
                (member.filename, layer, "0", tag_name(root), "", document),
            )
        for path, element in found:
            tables.row(
                records,
                (
                    member.filename,
                    layer,
                    path,
                    tag_name(element),
                    element.get(XML_ID, element.get("id", "")),
                    xml_data(element),
                ),
            )


def export_wordnet(tables: Tables, path: Path) -> None:
    """Export the entries and synsets of a plWordNet XML file."""
    entries = tables.jsonl(
        "lexical_entries",
        (
            "lexicon",
            "position",
            "id",
            "written_form",
            "part_of_speech",
            "record",
        ),
        ("record",),
    )
    synsets = tables.jsonl(
        "synsets", ("lexicon", "position", "id", "record"), ("record",)
    )
    stack: list[ET.Element] = []
    lexicon = ""
    position = 0
    with gzip.open(path, "rb") as handle:
        for event, elem in ET.iterparse(handle, events=("start", "end")):  # noqa: S314
            if event == "start":
                stack.append(elem)
                if tag_name(elem) == "Lexicon":
                    lexicon = elem.get("id", "")
                    position = 0
                continue
            if len(stack) == LEXICON_RECORD_DEPTH:
                tag = tag_name(elem)
                position += 1
                base = (
                    lexicon,
                    position,
                    elem.get("id", ""),
                )
                payload = xml_data(elem)
                if tag == "LexicalEntry":
                    lemma = elem.find("Lemma")
                    written = (
                        lemma.get("writtenForm", "")
                        if lemma is not None
                        else ""
                    )
                    pos = (
                        lemma.get("partOfSpeech", "")
                        if lemma is not None
                        else ""
                    )
                    tables.row(entries, (*base, written, pos, payload))
                elif tag == "Synset":
                    tables.row(synsets, (*base, payload))
                else:
                    msg = f"Unexpected plWordNet element: {tag}"
                    raise ValueError(msg)
                stack[-2].remove(elem)
            elif len(stack) == LEXICON_DEPTH:
                # The lexicon description (label, licence, citation)
                # is metadata, so it is not exported.
                stack[-2].remove(elem)
            stack.pop()


def export_xml_zip(
    tables: Tables, path: Path, archive: zipfile.ZipFile
) -> None:
    """Export an XML archive as a ZIP exporter of ``raw_sources``."""
    del path
    export_xml_archive(tables, archive)
