"""Normalize native Stage 00b word records."""

import json
from functools import partial
from itertools import groupby
from typing import TYPE_CHECKING, Any
from xml.etree import ElementTree as ET

from polmorfex.core.functions import split_tsv_line
from polmorfex.readers import Entry
from polmorfex.readers.base import (
    single_word,
    slang_headword,
    tokens,
)
from polmorfex.readers.lexical import (
    PLWN_HYPERNYM,
    PLWN_POS,
    PLWN_SKIP,
    TEI_NS,
    KaikkiEnWiktionaryReader,
    KaikkiPlWiktionaryReader,
    MorphyNetReader,
    Nkjp1mReader,
    TabReader,
    UnisegmentsMetamorphosisReader,
    ccl_token,
    dog_name_entries,
    it_borrowing_entries,
    kaikki_entries,
    korba_segment_record,
    loan_entries,
    plwn_hypernym_links,
    plwn_links,
    plwn_sense_relation,
    uw_entries,
    wiktionary_affix_entries,
)
from polmorfex.readers.texts import MTG_METADATA

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

type Row = dict[str, str]
type Normalized = tuple[Entry, Row]
type Adapter = Callable[[Iterable[Row]], Iterator[Normalized]]
type RowAdapter = Callable[[Row], Iterator[Entry]]


def _text(row: Row, name: str) -> str:
    value = row.get(name, "")
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def _json_fields(row: Row) -> dict[str, Any]:
    return {
        ("word" if key == "raw_word" else key): json.loads(value)
        for key, value in row.items()
        if key
        not in {
            "word",
            "source_file",
            "source_table",
            "source_row",
            "source_field",
            "dataset",
            "headword",
            "sense_position",
            "item",
        }
        and value
    }


def _records(rows: Iterable[Row]) -> Iterator[Row]:
    for _, group in groupby(
        rows,
        key=lambda row: (
            row["source_file"],
            row["source_table"],
            row["source_row"],
        ),
    ):
        yield next(group)


def _adapt(
    rows: Iterable[Row],
    adapter: RowAdapter,
    *,
    once: bool = True,
    field: str | None = None,
) -> Iterator[Normalized]:
    for row in _records(rows) if once else rows:
        for entry in adapter(row):
            yield (
                entry,
                row if field is None else {**row, "source_field": field},
            )


def _tabular(
    row: Row,
    columns: tuple[str, ...],
    parser: Callable[[Iterable[str]], Iterator[Entry]],
) -> Iterator[Entry]:
    yield from parser(("\t".join(_text(row, key) for key in columns),))


def _morphynet(rows: Iterable[Row]) -> Iterator[Normalized]:
    for row in _records(rows):
        entries = _tabular(
            row,
            (
                "source_word",
                "target_word",
                "source_pos",
                "target_pos",
                "morpheme",
                "affix_type",
            ),
            MorphyNetReader.parse_entries,
        )
        for entry, field in zip(
            entries, ("source_word", "target_word"), strict=True
        ):
            yield entry, {**row, "source_field": field}


def _morfeusz(row: Row) -> Iterator[Entry]:
    yield TabReader.parse_entry(
        [
            _text(row, key)
            for key in ("form", "lemma", "tag", "name_category", "qualifier")
        ]
    )


def _nkjp(row: Row) -> Iterator[Entry]:
    lemma = json.loads(row["lemmas"])
    tag = json.loads(row.get("tags") or "null")
    pos = json.loads(row.get("poses") or "null")
    yield Nkjp1mReader.parse_entry(
        _text(row, "word"),
        lemma,
        tag if isinstance(tag, str) else "",
        tag if isinstance(tag, str) else pos if isinstance(pos, str) else None,
    )


def _kaikki(
    rows: Iterable[Row],
    reader: type[KaikkiPlWiktionaryReader | KaikkiEnWiktionaryReader],
) -> Iterator[Normalized]:
    for row in _records(rows):
        for entry, field in kaikki_entries(
            _json_fields(row), reader.form_source, reader.lists
        ):
            yield entry, {**row, "source_field": field}


def _affix(row: Row, kind: str) -> Iterator[Entry]:
    yield from wiktionary_affix_entries(
        _text(row, kind), _text(row, "examples"), kind
    )


def _zabawa(row: Row) -> Iterator[Entry]:
    yield from loan_entries(_text(row, "loan"))


def _borrowings(rows: Iterable[Row]) -> Iterator[Normalized]:
    for row in _records(rows):
        for entry, field in it_borrowing_entries(
            _text(row, "polonized"), _text(row, "polish_equivalent")
        ):
            yield entry, {**row, "source_field": field}


def _dog(row: Row) -> Iterator[Entry]:
    yield from dog_name_entries(
        *(_text(row, key) for key in ("derivative", "gloss", "type", "affix"))
    )


def _uw(row: Row) -> Iterator[Entry]:
    data = _json_fields(row)
    data["headword"] = _text(row, "word")
    yield from uw_entries(data)


def _slang(row: Row) -> Iterator[Entry]:
    yield from slang_headword(_text(row, "word"))


def _vulgar(row: Row) -> Iterator[Entry]:
    yield Entry(_text(row, "word").strip(), qualifiers="wulg.")


def _wfn(row: Row) -> Iterator[Entry]:
    word, parent = _text(row, "word"), _text(row, "parent_word")
    yield Entry(
        word, links=((word, parent, "derivation"),) if row["parent_id"] else ()
    )


def _token(row: Row) -> Iterator[Entry]:
    yield from tokens(_text(row, "word"))


def _youth(row: Row) -> Iterator[Entry]:
    if row["source_field"] == "słowo slangowe":
        yield from _slang(row)
    else:
        yield from _token(row)


def _mtg(row: Row) -> Iterator[Entry]:
    yield from tokens(MTG_METADATA.sub(" ", _text(row, "entry_text")))


def _psych(row: Row) -> Iterator[Entry]:
    if row["source_field"] == "content.rendered":
        yield Entry(_text(row, "word"), token=True)


def _element(data: dict[str, Any]) -> ET.Element:
    elem = ET.Element(data["tag"], data.get("attributes", {}))
    elem.text = data.get("text")
    elem.tail = data.get("tail")
    for child in data.get("children", []):
        elem.append(_element(child))
    return elem


def _korba(row: Row) -> Iterator[Entry]:
    if row["source_field"] != "orth":
        return
    seg = ET.Element(f"{TEI_NS}seg")
    fs = ET.SubElement(seg, f"{TEI_NS}fs")
    orth = ET.SubElement(fs, f"{TEI_NS}f", {"name": "orth"})
    ET.SubElement(orth, f"{TEI_NS}string").text = _text(row, "orth")
    for field in ("interps", "disamb"):
        if row[field]:
            fs.append(_element(json.loads(row[field])))
    if record := korba_segment_record(seg):
        form, lemmas, meta, tag = record
        yield Entry(
            form,
            lemmas[0],
            tag,
            token=True,
            inflection=(tuple(lemmas), meta, tag),
        )


def _ccpl(rows: Iterable[Row]) -> Iterator[Normalized]:
    seen: set[str] = set()
    for (_, member), group in groupby(
        rows, key=lambda row: (row["source_file"], _text(row, "member"))
    ):
        name = member.rsplit("/", 1)[-1]
        if (
            not name.endswith(".ann.xml")
            or name.startswith("._")
            or name in seen
        ):
            continue
        seen.add(name)
        for row in group:
            if row["source_field"] == "document":
                continue
            entry = (
                Entry(_text(row, "word"), token=True)
                if row["parse_error"]
                else ccl_token(_element(json.loads(row["token_record"])))
            )
            yield entry, row


def _plwn(rows: Iterable[Row]) -> Iterator[Normalized]:
    sense_word: dict[str, str] = {}
    sense_rels: list[tuple[tuple[str, str, str], Row]] = []
    synset_words: dict[str, list[str]] = {}
    synsets: dict[str, tuple[int, str, Row]] = {}
    synset_origins: dict[str, Row] = {}
    for _, group in groupby(
        rows, key=lambda row: (row["source_file"], row["source_row"])
    ):
        first = next(group)
        word = single_word(_text(first, "written_form"))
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
        elem = _element(json.loads(first["entry"]))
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
                    _text(row, "synset_id"),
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
                PLWN_POS.get(_text(first, "part_of_speech"), ""),
                qualifiers="zdrobn." if diminutive else "",
            ),
            first,
        )
    yield from _plwn_relations(
        sense_word, sense_rels, synset_words, synsets, synset_origins
    )


def _plwn_relations(
    sense_word: dict[str, str],
    sense_rels: list[tuple[tuple[str, str, str], Row]],
    synset_words: dict[str, list[str]],
    synsets: dict[str, tuple[int, str, Row]],
    synset_origins: dict[str, Row],
) -> Iterator[Normalized]:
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
            for rel in _element(json.loads(payload)).findall("SynsetRelation")
            if rel.attrib.get("relType") in PLWN_HYPERNYM
        ]
        for entry in plwn_hypernym_links(synset_words, hypernyms):
            yield entry, origin


_ADAPTERS: dict[str, Adapter] = {
    "morphynet": _morphynet,
    "sgjp": partial(_adapt, adapter=_morfeusz, once=False),
    "polimorf": partial(_adapt, adapter=_morfeusz, once=False),
    "unisegments_metamorphosis": partial(
        _adapt,
        adapter=partial(
            _tabular,
            columns=(
                "form",
                "lemma",
                "upos",
                "segmentation",
                "annotation_json",
            ),
            parser=UnisegmentsMetamorphosisReader.parse_entries,
        ),
    ),
    "nkjp1m": partial(_adapt, adapter=_nkjp, once=False),
    "korba": partial(_adapt, adapter=_korba, once=False),
    "polish_wfn": partial(_adapt, adapter=_wfn),
    "wiktionary_prefixes": partial(
        _adapt, adapter=partial(_affix, kind="prefix"), field="examples"
    ),
    "wiktionary_suffixes": partial(
        _adapt, adapter=partial(_affix, kind="suffix"), field="examples"
    ),
    "kaikki_plwiktionary": partial(_kaikki, reader=KaikkiPlWiktionaryReader),
    "kaikki_enwiktionary": partial(_kaikki, reader=KaikkiEnWiktionaryReader),
    "plwordnet": _plwn,
    "zabawa_english_loans": partial(_adapt, adapter=_zabawa),
    "it_english_borrowings": _borrowings,
    "klauze_dog_names": partial(_adapt, adapter=_dog),
    "obserwatorium_uw": partial(_adapt, adapter=_uw),
    "ojikm_slownik": partial(_adapt, adapter=_slang),
    "slangu_pl": partial(_adapt, adapter=_slang),
    "ban_pl_vulgarisms": partial(_adapt, adapter=_vulgar),
    "8tags": partial(_adapt, adapter=_token, once=False),
    "ban_pl": partial(_adapt, adapter=_token, once=False),
    "ojikm_korpus": partial(_adapt, adapter=_token, once=False),
    "polish_youth_slang_classification": partial(
        _adapt, adapter=_youth, once=False
    ),
    "mtg_sociolect_wojcik": partial(_adapt, adapter=_mtg),
    "psychatog_mtg_slang": partial(_adapt, adapter=_psych, once=False),
    "ccpl": _ccpl,
}


def normalize_words(source: str, path: Path) -> Iterator[Normalized]:
    """Yield entries and their record provenance from Stage 00b."""
    if source not in _ADAPTERS:
        msg = f"No Stage 00c adapter for {source}"
        raise ValueError(msg)
    with path.open(encoding="utf-8") as handle:
        header = split_tsv_line(next(handle))
        rows = (
            dict(zip(header, split_tsv_line(line), strict=True))
            for line in handle
        )
        yield from _ADAPTERS[source](rows)
