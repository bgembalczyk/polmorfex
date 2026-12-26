"""The plWordNet adapter for the Stage 00c word normalizers."""

import json
from itertools import groupby
from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.functions import element
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.readers import Entry
from polmorfex.readers.base import single_word
from polmorfex.readers.base.entry import (
    Analysis,
    Node,
    Relation,
    Sense,
)
from polmorfex.source_modules.plwordnet.constants import (
    PLWN_DC_DESCRIPTION,
    PLWN_DC_TYPE,
    PLWN_HYPERNYM,
    PLWN_POS,
    PLWN_SKIP,
    PLWN_SYMMETRIC,
)
from polmorfex.source_modules.plwordnet.functions import (
    plwn_hypernym_links,
    plwn_links,
    plwn_sense_relation,
)
from polmorfex.source_modules.plwordnet.named_tuples import Collected
from polmorfex.source_modules.plwordnet.sense_params import SenseParams

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from xml.etree.ElementTree import Element

    from polmorfex.source_modules.plwordnet.types import SenseRelation


def relation_of(
    word: str,
    other: str,
    mapped: str,
    elem: Element,
    ids: tuple[str, str],
) -> Relation:
    """Return a relation of plWordNet with the type the source gives.

    ``source`` is the ``relType``, with the number of the type of the
    relations of type ``other`` (``other:plwn:19``).
    """
    kind = elem.attrib.get("relType", "")
    number = elem.attrib.get(PLWN_DC_TYPE, "")
    description = elem.attrib.get(PLWN_DC_DESCRIPTION, "")
    return Relation(
        word,
        other,
        mapped,
        source=f"{kind}:{number}" if number else kind,
        direction="symmetric" if kind in PLWN_SYMMETRIC else "forward",
        word_id=ids[0],
        other_id=ids[1],
        tags=(description,) if description else (),
    )


def collect_senses(params: SenseParams) -> tuple[list[Sense], bool]:
    """Collect the senses and relations of one ``LexicalEntry``.

    Fill the sense collectors given and return the senses of the
    entry together with whether any relation is diminutive.
    """
    word = params.word
    diminutive = False
    senses: list[Sense] = []
    for number, sense in enumerate(params.elem.findall("Sense"), start=1):
        sid = sense.attrib["id"]
        synset = sense.attrib["synset"]
        params.sense_text[sid] = params.written
        if word:
            params.sense_word[sid] = word
            params.synset_words.setdefault(synset, []).append(word)
        params.synset_origins.setdefault(
            synset, Row({**params.origin, "source_field": "Sense.synset"})
        )
        senses.append(
            Sense(
                id=sid,
                number=str(number),
                examples=tuple(
                    item.text or "" for item in sense.findall("Example")
                ),
                synset=synset,
            )
        )
        for rel in sense.findall("SenseRelation"):
            diminutive |= rel.attrib.get("relType") == "diminutive"
            params.sense_rels.append(
                (
                    sid,
                    rel.attrib["target"],
                    rel,
                    plwn_sense_relation(rel),
                    Row(
                        {
                            **params.origin,
                            "source_field": "Sense.SenseRelation",
                        }
                    ),
                )
            )
    return senses, diminutive


def register_synsets(
    rows: tuple[Row, ...],
    synsets: dict[str, tuple[int, str, Row]],
) -> None:
    """Register the synsets carried by the rows of one group."""
    for row in rows:
        if row["synset"]:
            synsets.setdefault(
                row.text("synset_id"),
                (
                    int(row["synset_position"]),
                    row["synset"],
                    Row(
                        {
                            "source_file": row["source_file"],
                            "source_table": "synsets",
                            "source_row": row["synset_row"],
                            "source_field": "record",
                        }
                    ),
                ),
            )


def entry_of(
    first: Row,
    word: str,
    written: str,
    senses: list[Sense],
    *,
    diminutive: bool,
) -> Normalized:
    """Build the normalized entry yielded for one lexical word."""
    pos = first.text("part_of_speech")
    return Normalized(
        Entry(
            word,
            word,
            PLWN_POS.get(pos, ""),
            qualifiers="zdrobn." if diminutive else "",
            analyses=(
                Analysis(
                    word or written, pos=pos, form="" if word else written
                ),
            ),
            senses=tuple(senses),
            node=Node(first.text("entry_id")),
        ),
        first,
    )


def plwn(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the rows of plWordNet into relation entries."""
    sense_word: dict[str, str] = {}
    sense_text: dict[str, str] = {}
    sense_rels: list[SenseRelation] = []
    synset_words: dict[str, list[str]] = {}
    synsets: dict[str, tuple[int, str, Row]] = {}
    synset_origins: dict[str, Row] = {}
    for _, group in groupby(
        rows, key=lambda row: (row["source_file"], row["source_row"])
    ):
        group_rows = tuple(group)
        first = group_rows[0]
        written = first.text("written_form").strip()
        word = single_word(written)
        if not written:
            continue
        if PLWN_SKIP.search(written):
            # Its synset stays, so the hierarchy does not break.
            register_synsets(group_rows, synsets)
            continue
        origin = Row(
            {
                key: first[key]
                for key in (
                    "source_file",
                    "source_table",
                    "source_row",
                    "source_field",
                )
            }
        )
        # Stage 00b does not keep the tag of the root element.
        elem = element({"tag": "LexicalEntry", **json.loads(first["entry"])})
        senses, diminutive = collect_senses(
            SenseParams(
                elem,
                word,
                written,
                origin,
                sense_word,
                sense_text,
                sense_rels,
                synset_words,
                synset_origins,
            )
        )
        register_synsets(group_rows, synsets)
        yield entry_of(first, word, written, senses, diminutive=diminutive)
    yield from plwn_relations(
        Collected(
            sense_word,
            sense_text,
            sense_rels,
            synset_words,
            synsets,
            synset_origins,
        )
    )


def plwn_relations(found: Collected) -> Iterator[Normalized]:
    """Yield the sense and synset relations of plWordNet."""
    for sid, target, rel, kind, origin in found.sense_rels:
        word = found.sense_word.get(sid, "")
        other = found.sense_word.get(target, "")
        link = ((word, other, kind),) if kind and word and other else ()
        relation = relation_of(
            found.sense_text[sid],
            found.sense_text.get(target, ""),
            kind,
            rel,
            (sid, target),
        )
        yield Normalized(Entry("", links=link, relations=(relation,)), origin)
    for sid, words in found.synset_words.items():
        for entry in plwn_links({}, [], {sid: words}, []):
            yield Normalized(entry, found.synset_origins[sid])
    for sid, (_, payload, origin) in sorted(
        found.synsets.items(), key=lambda item: item[1][0]
    ):
        synset = element({"tag": "Synset", **json.loads(payload)})
        hypernyms = []
        relations = []
        for rel in synset.findall("SynsetRelation"):
            target = rel.attrib["target"]
            is_hypernym = rel.attrib.get("relType") in PLWN_HYPERNYM
            if is_hypernym and sid in found.synset_words:
                hypernyms.append((sid, target))
            mapped = "hypernym" if is_hypernym else ""
            relations.append(relation_of("", "", mapped, rel, (sid, target)))
        for entry in plwn_hypernym_links(found.synset_words, hypernyms):
            yield Normalized(entry, origin)
        yield Normalized(
            Entry(
                "",
                senses=(
                    Sense(
                        id=sid,
                        glosses=tuple(
                            item.text or ""
                            for item in synset.findall("Definition")
                        ),
                        examples=tuple(
                            item.text or ""
                            for item in synset.findall("Example")
                        ),
                        synset=sid,
                    ),
                ),
                relations=tuple(relations),
                node=Node(sid),
            ),
            origin,
        )
