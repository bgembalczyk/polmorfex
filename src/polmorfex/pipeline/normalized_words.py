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


def text(row: Row, name: str) -> str:
    """Return the cell ``name`` of ``row``, undoing JSON escapes."""
    value = row.get(name, "")
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def json_fields(row: Row) -> dict[str, Any]:
    """Return the cells of ``row`` that hold JSON, decoded."""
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


def records(rows: Iterable[Row]) -> Iterator[Row]:
    """Yield the first row of each source record."""
    for _, group in groupby(
        rows,
        key=lambda row: (
            row["source_file"],
            row["source_table"],
            row["source_row"],
        ),
    ):
        yield next(group)


def adapt(
    rows: Iterable[Row],
    adapter: RowAdapter,
    *,
    once: bool = True,
    field: str | None = None,
) -> Iterator[Normalized]:
    """Apply ``adapter`` to ``rows``, keeping each source row."""
    for row in records(rows) if once else rows:
        for entry in adapter(row):
            yield (
                entry,
                row if field is None else {**row, "source_field": field},
            )


def tabular(
    row: Row,
    columns: tuple[str, ...],
    parser: Callable[[Iterable[str]], Iterator[Entry]],
) -> Iterator[Entry]:
    """Parse the ``columns`` of ``row`` as one tab-separated line."""
    yield from parser(("\t".join(text(row, key) for key in columns),))


def morphynet(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the rows of the MorphyNet derivations."""
    for row in records(rows):
        entries = tabular(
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


def morfeusz(row: Row) -> Iterator[Entry]:
    """Parse a Morfeusz row into an entry."""
    yield TabReader.parse_entry(
        [
            text(row, key)
            for key in ("form", "lemma", "tag", "name_category", "qualifier")
        ]
    )


def nkjp(row: Row) -> Iterator[Entry]:
    """Parse an NKJP1M row into an entry."""
    lemma = json.loads(row["lemmas"])
    tag = json.loads(row.get("tags") or "null")
    pos = json.loads(row.get("poses") or "null")
    yield Nkjp1mReader.parse_entry(
        text(row, "word"),
        lemma,
        tag if isinstance(tag, str) else "",
        tag if isinstance(tag, str) else pos if isinstance(pos, str) else None,
    )


def kaikki(
    rows: Iterable[Row],
    reader: type[KaikkiPlWiktionaryReader | KaikkiEnWiktionaryReader],
) -> Iterator[Normalized]:
    """Normalize the rows of a Kaikki Wiktionary dump."""
    for row in records(rows):
        for entry, field in kaikki_entries(
            json_fields(row), reader.form_source, reader.lists
        ):
            yield entry, {**row, "source_field": field}


def affix(row: Row, kind: str) -> Iterator[Entry]:
    """Parse a Wiktionary affix row into entries."""
    yield from wiktionary_affix_entries(
        text(row, kind), text(row, "examples"), kind
    )


def zabawa(row: Row) -> Iterator[Entry]:
    """Parse a loanword row into entries."""
    yield from loan_entries(text(row, "loan"))


def borrowings(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the rows of the IT English borrowings."""
    for row in records(rows):
        for entry, field in it_borrowing_entries(
            text(row, "polonized"), text(row, "polish_equivalent")
        ):
            yield entry, {**row, "source_field": field}


def dog(row: Row) -> Iterator[Entry]:
    """Parse a dog-name row into entries."""
    yield from dog_name_entries(
        *(text(row, key) for key in ("derivative", "gloss", "type", "affix"))
    )


def uw(row: Row) -> Iterator[Entry]:
    """Parse an observatory headword row into entries."""
    data = json_fields(row)
    data["headword"] = text(row, "word")
    yield from uw_entries(data)


def slang(row: Row) -> Iterator[Entry]:
    """Parse a slang headword row into entries."""
    yield from slang_headword(text(row, "word"))


def vulgar(row: Row) -> Iterator[Entry]:
    """Parse a vulgarism row into an entry marked ``wulg.``."""
    yield Entry(text(row, "word").strip(), qualifiers="wulg.")


def wfn(row: Row) -> Iterator[Entry]:
    """Parse a Polish WFN row into an entry with its parent link."""
    word, parent = text(row, "word"), text(row, "parent_word")
    yield Entry(
        word, links=((word, parent, "derivation"),) if row["parent_id"] else ()
    )


def token(row: Row) -> Iterator[Entry]:
    """Parse the tokens of the word of ``row``."""
    yield from tokens(text(row, "word"))


def youth(row: Row) -> Iterator[Entry]:
    """Parse a youth-slang row according to its source field."""
    if row["source_field"] == "słowo slangowe":
        yield from slang(row)
    else:
        yield from token(row)


def mtg(row: Row) -> Iterator[Entry]:
    """Parse the tokens of an MTG dictionary entry."""
    yield from tokens(MTG_METADATA.sub(" ", text(row, "entry_text")))


def psych(row: Row) -> Iterator[Entry]:
    """Yield a token entry for the rendered content of a row."""
    if row["source_field"] == "content.rendered":
        yield Entry(text(row, "word"), token=True)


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


def ccpl(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the annotated documents of CCPL."""
    seen: set[str] = set()
    for (_, member), group in groupby(
        rows, key=lambda row: (row["source_file"], text(row, "member"))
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
                Entry(text(row, "word"), token=True)
                if row["parse_error"]
                else ccl_token(element(json.loads(row["token_record"])))
            )
            yield entry, row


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


ADAPTERS: dict[str, Adapter] = {
    "morphynet": morphynet,
    "sgjp": partial(adapt, adapter=morfeusz, once=False),
    "polimorf": partial(adapt, adapter=morfeusz, once=False),
    "unisegments_metamorphosis": partial(
        adapt,
        adapter=partial(
            tabular,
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
    "nkjp1m": partial(adapt, adapter=nkjp, once=False),
    "korba": partial(adapt, adapter=korba, once=False),
    "polish_wfn": partial(adapt, adapter=wfn),
    "wiktionary_prefixes": partial(
        adapt, adapter=partial(affix, kind="prefix"), field="examples"
    ),
    "wiktionary_suffixes": partial(
        adapt, adapter=partial(affix, kind="suffix"), field="examples"
    ),
    "kaikki_plwiktionary": partial(kaikki, reader=KaikkiPlWiktionaryReader),
    "kaikki_enwiktionary": partial(kaikki, reader=KaikkiEnWiktionaryReader),
    "plwordnet": plwn,
    "zabawa_english_loans": partial(adapt, adapter=zabawa),
    "it_english_borrowings": borrowings,
    "klauze_dog_names": partial(adapt, adapter=dog),
    "obserwatorium_uw": partial(adapt, adapter=uw),
    "ojikm_slownik": partial(adapt, adapter=slang),
    "slangu_pl": partial(adapt, adapter=slang),
    "ban_pl_vulgarisms": partial(adapt, adapter=vulgar),
    "8tags": partial(adapt, adapter=token, once=False),
    "ban_pl": partial(adapt, adapter=token, once=False),
    "ojikm_korpus": partial(adapt, adapter=token, once=False),
    "polish_youth_slang_classification": partial(
        adapt, adapter=youth, once=False
    ),
    "mtg_sociolect_wojcik": partial(adapt, adapter=mtg),
    "psychatog_mtg_slang": partial(adapt, adapter=psych, once=False),
    "ccpl": ccpl,
}


def normalize_words(source: str, path: Path) -> Iterator[Normalized]:
    """Yield entries and their record provenance from Stage 00b."""
    if source not in ADAPTERS:
        msg = f"No Stage 00c adapter for {source}"
        raise ValueError(msg)
    with path.open(encoding="utf-8") as handle:
        header = split_tsv_line(next(handle))
        rows = (
            dict(zip(header, split_tsv_line(line), strict=True))
            for line in handle
        )
        yield from ADAPTERS[source](rows)
