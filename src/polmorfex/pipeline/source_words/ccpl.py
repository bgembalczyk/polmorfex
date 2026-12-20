"""Read the words of the CCPL corpus."""

import html
import json
import re
from itertools import groupby
from typing import TYPE_CHECKING

from polmorfex.pipeline.source_words.functions import (
    escape,
    json_text,
    unescape,
)
from polmorfex.pipeline.source_words.xml_nodes import (
    children,
    tag_name,
    text,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Any

    from polmorfex.pipeline.source_words.dataclasses import RawSource, Record
    from polmorfex.pipeline.source_words.word_table import WordTable


def ccpl_nodes(
    record: Record, node: dict[str, Any], records: dict[str, Record]
) -> Iterator[tuple[Record, dict[str, Any]]]:
    """Yield the token nodes of a CCPL node, following record links."""
    if "record_path" in node:
        child = records[node["record_path"]]
        yield from ccpl_nodes(
            child, json.loads(child.cells["record"]), records
        )
    elif tag_name(node) in {"tok", "ns"}:
        yield record, node
    else:
        for child_node in node.get("children", []):
            yield from ccpl_nodes(record, child_node, records)


def ccpl_tokens(
    document: Record, records: dict[str, Record], out: WordTable
) -> bool:
    """Write the tokens of a CCPL document; return True if any."""
    emitted = False
    index = 0
    preceding_ns = ""
    previous = None
    for record, child in ccpl_nodes(
        document, json.loads(document.cells["document"]), records
    ):
        if record != previous:
            index = 0
            preceding_ns = ""
            previous = record
        if tag_name(child) == "ns":
            preceding_ns = json_text(child)
            continue
        index += 1
        orth = children(child, "orth")
        word = text(orth[0]) if orth else ""
        out.write(
            word,
            record,
            "tok.orth",
            (
                record.cells["member"],
                record.cells.get("id", ""),
                str(index),
                preceding_ns,
                json_text(children(child, "lex")),
                json_text(child),
                "",
            ),
        )
        preceding_ns = ""
        emitted = True
    return emitted


def ccpl_empty(document: Record, out: WordTable) -> None:
    """Write a placeholder row for a CCPL document without tokens."""
    out.write(
        "",
        document,
        "document",
        (
            document.cells["member"],
            "",
            "",
            "",
            "",
            "",
            document.cells["parse_error"],
        ),
    )


def ccpl(source: RawSource, out: WordTable) -> None:
    """Export the words of the CCPL documents."""
    out.start(
        (
            "member",
            "sentence_id",
            "token_index",
            "preceding_ns",
            "analyses",
            "token_record",
            "parse_error",
        )
    )
    groups = groupby(
        source.records("records"),
        key=lambda row: (row.file, row.cells["member"]),
    )
    current = next(groups, None)
    for document in source.records("documents"):
        if document.cells["parse_error"]:
            text = unescape(document.cells["raw_xml"])
            words = re.findall(r"<orth>([^<]*)</orth>", text)
            if not words:
                ccpl_empty(document, out)
            for index, orth in enumerate(words, start=1):
                out.write(
                    html.unescape(orth),
                    document,
                    "raw_xml.orth",
                    (
                        document.cells["member"],
                        "",
                        str(index),
                        "",
                        "[]",
                        escape(f"<orth>{orth}</orth>"),
                        document.cells["parse_error"],
                    ),
                )
            continue
        records = {}
        if current is not None and current[0] == (
            document.file,
            document.cells["member"],
        ):
            records = {
                record.cells["node_path"]: record for record in current[1]
            }
            current = next(groups, None)
        if not ccpl_tokens(document, records, out):
            ccpl_empty(document, out)
