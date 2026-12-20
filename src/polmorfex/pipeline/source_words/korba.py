"""Read the words of the KORBA segmentations."""

import json
from itertools import groupby
from typing import TYPE_CHECKING

from polmorfex.pipeline.source_words.functions import escape, json_text
from polmorfex.pipeline.source_words.xml_nodes import child_text, children

if TYPE_CHECKING:
    from polmorfex.pipeline.source_words.dataclasses import RawSource
    from polmorfex.pipeline.source_words.word_table import WordTable


def korba(source: RawSource, out: WordTable) -> None:
    """Export the words of the KORBA segmentations."""
    out.start(
        (
            "member",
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
    for _, grouped in groupby(
        source.records("records"),
        key=lambda row: row.cells["member"].rsplit("/", 1)[0],
    ):
        segments = {}
        morphs = []
        used_segments: set[str] = set()
        for record in grouped:
            layer = record.cells["layer"]
            if layer == "ann_segmentation.xml":
                segments[record.cells["id"]] = record
            elif layer == "ann_morphosyntax.xml":
                morphs.append(record)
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
                    record.cells["member"],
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
                    segment.cells["member"],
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
