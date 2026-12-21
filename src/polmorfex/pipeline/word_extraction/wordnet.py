"""plWordNet extractor of the ``word_extraction`` stage."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.io import escape, unescape
from polmorfex.pipeline.word_extraction.cells import json_text
from polmorfex.pipeline.word_extraction.xml_nodes import children

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


def wordnet(source: RawSource, out: WordTable) -> None:
    """Export the words of plWordNet."""
    synsets = {
        row.cells["id"]: (
            row.cells["record"],
            row.cells["position"],
            str(row.number),
        )
        for row in source.records("synsets")
    }
    out.start(
        (
            "lexicon",
            "entry_id",
            "written_form",
            "part_of_speech",
            "sense_id",
            "synset_id",
            "sense",
            "synset",
            "synset_position",
            "synset_row",
            "entry",
        )
    )
    for record in source.records("lexical_entries"):
        node = json.loads(record.cells["record"])
        word = unescape(record.cells["written_form"])
        prefix = (
            record.cells.get("lexicon", ""),
            record.cells["id"],
            record.cells["written_form"],
            record.cells["part_of_speech"],
        )
        senses = children(node, "Sense")
        for sense in senses or [{}]:
            attrs = sense.get("attributes", {})
            synset_id = attrs.get("synset", "")
            out.write(
                word,
                record,
                "Lemma.writtenForm",
                (
                    *prefix,
                    escape(attrs.get("id", "")),
                    escape(synset_id),
                    json_text(sense) if sense else "",
                    *synsets.get(synset_id, ("", "", "")),
                    record.cells["record"],
                ),
            )
        for form in children(node, "Form"):
            written = form.get("attributes", {}).get("writtenForm", "")
            if written:
                out.write(
                    written,
                    record,
                    "Form.writtenForm",
                    (
                        *prefix,
                        "",
                        "",
                        json_text(form),
                        "",
                        "",
                        "",
                        record.cells["record"],
                    ),
                )
