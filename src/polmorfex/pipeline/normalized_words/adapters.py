"""Source adapters for the Stage 00c word normalizers."""

import json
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
from polmorfex.readers.base.entry import (
    AffixInfo,
    Analysis,
    Context,
    Feature,
    Morph,
    Node,
    Part,
    Relation,
)
from polmorfex.readers.lexical import (
    TEI_NS,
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


UNISEGMENTS_COLUMNS = ("form", "lemma", "upos", "segmentation")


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
    """Parse an NKJP1M row into an entry with its analysis and place."""
    lemma = json.loads(row["lemmas"])
    tag = json.loads(row.get("tags") or "null")
    pos = json.loads(row.get("poses") or "null")
    coarse = json.loads(row.get("cposes") or "null")
    nps = json.loads(row.get("nps") or "null")
    entry = Nkjp1mReader.parse_entry(
        text(row, "word"),
        lemma,
        tag if isinstance(tag, str) else "",
        tag if isinstance(tag, str) else pos if isinstance(pos, str) else None,
    )
    analysis = Analysis(
        entry.lemma,
        entry.homonym,
        pos if isinstance(pos, str) else "",
        tag if isinstance(tag, str) else "",
        coarse if isinstance(coarse, str) else "",
    )
    yield entry._replace(
        analyses=(analysis,),
        context=Context(
            int(row["source_row"]),
            int(row["token_index"]),
            no_space_before=nps if isinstance(nps, bool) else None,
        ),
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


def listed(value: str) -> tuple[str, ...]:
    """Split a comma-separated cell; ``-`` and nothing are no values."""
    return tuple(
        item
        for item in (part.strip() for part in value.split(","))
        if item and item != "-"
    )


def affixes(rows: Iterable[Row], kind: str) -> Iterator[Normalized]:
    """Normalize the affixes of a Wiktionary list and their examples.

    An affix is a row of its own, even if it has no example; it has no
    form, as it is not a word.
    """
    for row in records(rows):
        name = text(row, kind)
        examples = listed(text(row, "examples"))
        info = AffixInfo(
            name,
            row.get("kind") or kind,
            listed(text(row, "variants")),
            "" if text(row, "meaning_en") == "-" else text(row, "meaning_en"),
            "" if text(row, "meaning_pl") == "-" else text(row, "meaning_pl"),
            listed(text(row, "source_languages")),
            ""
            if text(row, "etymology_pl") == "-"
            else text(row, "etymology_pl"),
            examples,
            listed(text(row, "sources")),
        )
        yield (
            Entry("", affix=f"{name}:{kind}", affix_info=info),
            {**row, "source_field": kind},
        )
        for entry in wiktionary_affix_entries(
            name, text(row, "examples"), kind
        ):
            yield (
                entry._replace(
                    relations=(
                        Relation(
                            entry.form,
                            name,
                            "affix",
                            source="examples",
                            direction="forward",
                        ),
                    )
                ),
                {**row, "source_field": "examples"},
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
    """Parse a Polish WFN row into an entry with its node and parent."""
    word, parent = text(row, "word"), text(row, "parent_word")
    link = row["parent_id"] != ""
    yield Entry(
        word,
        links=((word, parent, "derivation"),) if link else (),
        node=Node(row["node_id"], row["parent_id"]),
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
    """Yield a token entry for the paragraph HTML of a row."""
    if row["source_field"] == "html":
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


def ccpl_analyses(lex: list[dict[str, Any]]) -> tuple[Analysis, ...]:
    """Return the analyses of the ``lex`` elements, lemma with tag."""
    found = []
    for item in lex:
        values = {
            child["tag"]: child.get("text", "") for child in item["children"]
        }
        tag = values.get("ctag", "")
        found.append(
            Analysis(values.get("base", ""), pos=tag.split(":")[0], tag=tag)
        )
    return tuple(found)


def ccpl_parts(segments: list[dict[str, Any]]) -> tuple[Part, ...]:
    """Return the original segments of a merged token, with offsets."""
    parts = []
    start = 0
    for segment in segments:
        orth = segment["orth"] or ""
        analyses = tuple(
            Analysis(base, pos=ctag.split(":")[0], tag=ctag)
            for base, ctag in zip(
                segment["lex.base"], segment["lex.ctag"], strict=True
            )
        )
        parts.append(
            Part(
                orth,
                start,
                start + len(orth),
                no_space_after=segment["ns"],
                analyses=analyses,
            )
        )
        start += len(orth)
    return tuple(parts)


def ccpl(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the tokens of the CCPL sentences."""
    for row in rows:
        data = json.loads(row["token_record"])
        entry = ccl_token(element(data))
        ns = json.loads(row["ns"])
        yield (
            entry._replace(
                analyses=ccpl_analyses(
                    [c for c in data["children"] if c["tag"] == "lex"]
                ),
                parts=ccpl_parts(data.get("segments", [])),
                context=Context(no_space_after=ns),
            ),
            row,
        )


def unisegments(row: Row) -> Iterator[Entry]:
    """Normalize a segmented form with its grammar and spans."""
    form = text(row, "form")
    annotation = json.loads(text(row, "annotation_json") or "{}")
    groups = annotation.get("UD_feats", "").split("||")
    upos = text(row, "upos").split("|")
    entries = list(
        UnisegmentsMetamorphosisReader.parse_entries(
            ("\t".join(text(row, key) for key in UNISEGMENTS_COLUMNS),)
        )
    )
    morphs = tuple(
        morph_of(form, item["span"])
        for item in annotation.get("segmentation", [])
    )
    for number, entry in enumerate(entries):
        feats = groups[number] if len(groups) == len(entries) else ""
        yield entry._replace(
            analyses=(
                Analysis(
                    entry.lemma,
                    pos=upos[number] if len(upos) == len(entries) else upos[0],
                    features=tuple(
                        Feature(*pair.split("=", 1))
                        for pair in feats.split("|")
                        if "=" in pair
                    ),
                ),
            ),
            morphs=morphs,
        )


def morph_of(form: str, span: list[int]) -> Morph:
    """Return the morph of the characters ``span`` of ``form``."""
    contiguous = span == list(range(span[0], span[-1] + 1))
    return Morph(
        "".join(form[index] for index in span),
        span[0] if contiguous else None,
        span[-1] + 1 if contiguous else None,
        tuple(span),
    )
