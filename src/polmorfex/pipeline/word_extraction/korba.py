"""KORBA extractor of the ``word_extraction`` stage."""

import json
from itertools import groupby
from typing import TYPE_CHECKING

from polmorfex.core.io import escape
from polmorfex.pipeline.word_extraction.cells import json_text
from polmorfex.pipeline.word_extraction.constants import (
    KORBA_MORPHOLOGY,
    KORBA_SEGMENTATION,
)
from polmorfex.pipeline.word_extraction.xml_nodes import (
    child_text,
    children,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.word_extraction.dataclasses import Record
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


def korba_document(record: Record) -> str:
    """Return the document of a KORBA row: the folder of its member."""
    return record.cells["member"].rsplit("/", 1)[0]


def korba_documents(
    source: RawSource,
) -> Iterator[tuple[list[Record], list[Record]]]:
    """Group the rows of the KORBA layers by document.

    Each layer has a table, with the documents in the same order. Give
    the rows of the morphosyntax of each document and of its
    segmentation, which a document may lack. Segmentation without a
    document of morphosyntax is refused.
    """
    segmentation = groupby(source.records(KORBA_SEGMENTATION), korba_document)
    pending = next(segmentation, None)
    for document, morphs in groupby(
        source.records(KORBA_MORPHOLOGY), korba_document
    ):
        segments: list[Record] = []
        if pending and pending[0] == document:
            segments = list(pending[1])
            pending = next(segmentation, None)
        yield list(morphs), segments
    if pending:
        msg = f"KORBA segmentation of {pending[0]} has no morphosyntax"
        raise ValueError(msg)


def korba(source: RawSource, out: WordTable) -> None:
    """Export the words of the KORBA segmentations."""
    out.start(
        (
            "morphology_id",
            "segmentation_id",
            "segmentation_row",
            "segmentation_word",
            "text_reference",
            "orth",
            "interps",
            "disamb",
            "other_fields",
            "segmentation_record",
        )
    )
    for morphs, segmentation_rows in korba_documents(source):
        segments = {row.cells["id"]: row for row in segmentation_rows}
        used_segments: set[str] = set()
        for record in morphs:
            node = json.loads(record.cells["record"])
            segment_id = (
                node.get("attributes", {}).get("corresp", "").partition("#")[2]
            )
            segment = segments.get(segment_id)
            if segment is not None:
                used_segments.add(segment_id)
            segmentation = (
                json.loads(segment.cells["record"]) if segment else {}
            )
            segmentation_word = child_text(segmentation) if segment else ""
            fs = children(node, "fs")
            fields = children(fs[0], "f") if fs else []
            by_name = {
                f.get("attributes", {}).get("name", ""): f for f in fields
            }
            orth = child_text(by_name["orth"]) if "orth" in by_name else ""
            rest = [
                f
                for f in fields
                if f.get("attributes", {}).get("name")
                not in {"orth", "interps", "disamb"}
            ]
            out.write(
                orth or segmentation_word,
                record,
                "orth",
                (
                    record.cells["id"],
                    escape(segment_id),
                    str(segment.number) if segment else "",
                    escape(segmentation_word),
                    escape(
                        segmentation.get("attributes", {}).get("corresp", "")
                    ),
                    escape(orth),
                    json_text(by_name.get("interps"))
                    if "interps" in by_name
                    else "",
                    json_text(by_name.get("disamb"))
                    if "disamb" in by_name
                    else "",
                    json_text(rest),
                    segment.cells["record"] if segment else "",
                ),
            )
        for segment_id, segment in segments.items():
            if segment_id in used_segments:
                continue
            data = json.loads(segment.cells["record"])
            word = child_text(data)
            out.write(
                word,
                segment,
                "segmentation",
                (
                    "",
                    segment.cells["id"],
                    str(segment.number),
                    escape(word),
                    escape(data.get("attributes", {}).get("corresp", "")),
                    "",
                    "",
                    "",
                    "",
                    segment.cells["record"],
                ),
            )
