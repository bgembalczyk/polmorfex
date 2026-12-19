"""The plWordNet adapter for the Stage 00c word normalizers."""

import json
from itertools import groupby
from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.adapters import element
from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers import Entry
from polmorfex.readers.base import single_word
from polmorfex.readers.lexical import (
    PLWN_HYPERNYM,
    PLWN_POS,
    PLWN_SKIP,
    plwn_hypernym_links,
    plwn_links,
    plwn_sense_relation,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.types import Normalized, Row


def plwn(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the rows of plWordNet into relation entries."""
    sense_word: dict[str, str] = {}
    sense_rels: list[tuple[tuple[str, str, str], Row]] = []
    synset_words: dict[str, list[str]] = {}
    synsets: dict[str, tuple[int, str, Row]] = {}
    synset_origins: dict[str, Row] = {}
    for _, group in groupby(
        rows, key=lambda row: (row["source_file"], row["source_row"])
    ):
        first = next(group)
        word = single_word(text(first, "written_form"))
        if not word or word in PLWN_SKIP:
            continue
        origin = {
            key: first[key]
            for key in (
                "source_file",
                "source_table",
                "source_row",
                "source_field",
            )
        }
        elem = element(json.loads(first["entry"]))
        diminutive = False
        for sense in elem.findall("Sense"):
            sense_word[sense.attrib["id"]] = word
            sid = sense.attrib["synset"]
            synset_words.setdefault(sid, []).append(word)
            synset_origins.setdefault(
                sid, {**origin, "source_field": "Sense.synset"}
            )
            for rel in sense.findall("SenseRelation"):
                diminutive |= rel.attrib.get("relType") == "diminutive"
                if kind := plwn_sense_relation(rel):
                    sense_rels.append(
                        (
                            (word, rel.attrib["target"], kind),
                            {**origin, "source_field": "Sense.SenseRelation"},
                        )
                    )
        for row in (first, *group):
            if row["synset"]:
                synsets.setdefault(
                    text(row, "synset_id"),
                    (
                        int(row["synset_position"]),
                        row["synset"],
                        {
                            "source_file": row["source_file"],
                            "source_table": "synsets",
                            "source_row": row["synset_row"],
                            "source_field": "record",
                        },
                    ),
                )
        yield (
            Entry(
                word,
                word,
                PLWN_POS.get(text(first, "part_of_speech"), ""),
                qualifiers="zdrobn." if diminutive else "",
            ),
            first,
        )
    yield from plwn_relations(
        sense_word, sense_rels, synset_words, synsets, synset_origins
    )


def plwn_relations(
    sense_word: dict[str, str],
    sense_rels: list[tuple[tuple[str, str, str], Row]],
    synset_words: dict[str, list[str]],
    synsets: dict[str, tuple[int, str, Row]],
    synset_origins: dict[str, Row],
) -> Iterator[Normalized]:
    """Yield the sense and synset relations of plWordNet."""
    for relation, origin in sense_rels:
        for entry in plwn_links(sense_word, [relation], {}, []):
            yield entry, origin
    for sid, words in synset_words.items():
        for entry in plwn_links({}, [], {sid: words}, []):
            yield entry, synset_origins[sid]
    for sid, (_, payload, origin) in sorted(
        synsets.items(), key=lambda item: item[1][0]
    ):
        hypernyms = [
            (sid, rel.attrib["target"])
            for rel in element(json.loads(payload)).findall("SynsetRelation")
            if rel.attrib.get("relType") in PLWN_HYPERNYM
        ]
        for entry in plwn_hypernym_links(synset_words, hypernyms):
            yield entry, origin
