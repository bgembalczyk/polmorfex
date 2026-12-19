"""Source adapters for the Stage 00c word normalizers."""

import json
from itertools import groupby
from typing import TYPE_CHECKING, Any
from xml.etree import ElementTree as ET

from polmorfex.pipeline.normalized_words.functions import (
    json_fields,
    records,
    tabular,
    text,
)
from polmorfex.readers import Entry
from polmorfex.readers.base import slang_headword, tokens
from polmorfex.readers.lexical import (
    TEI_NS,
    MorphyNetReader,
    Nkjp1mReader,
    TabReader,
    ccl_token,
    dog_name_entries,
    it_borrowing_entries,
    kaikki_entries,
    korba_segment_record,
    loan_entries,
    uw_entries,
    wiktionary_affix_entries,
)
from polmorfex.readers.texts import MTG_METADATA

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.types import Normalized, Row
    from polmorfex.readers.lexical import (
        KaikkiEnWiktionaryReader,
        KaikkiPlWiktionaryReader,
    )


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
