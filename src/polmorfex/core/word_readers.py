"""Readers yielding each source's words and what it says of them."""

import csv
import gzip
import html
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from functools import partial
from typing import TYPE_CHECKING, Any, NamedTuple

import pyarrow.parquet as pq

from polmorfex.core.readers import (
    InflectionMeta,
    SourceInput,
    declared_files,
    find_inputs,
    iter_tab_rows,
    parse_korba,
    parse_korba_xml,
    parse_metamorphosis,
    parse_morphynet,
    parse_nkjp,
    parse_tab,
    tab_meta,
    tag_pos_meta,
)
from polmorfex.core.source_flags import LEMMA_SOURCES, SourceFlag
from polmorfex.sources import find_manifest, resolve_file_path

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path


class Entry(NamedTuple):
    """One occurrence of a word; empty fields say nothing."""

    form: str
    lemma: str = ""
    pos: str = ""
    name_type: str = ""
    qualifiers: str = ""
    segmentation: str = ""
    affix: str = ""
    token: bool = False  # a running word of a corpus, counted
    formation: str = ""  # base and formants, joined by "+"
    origin: str = ""  # codes of the languages it was borrowed from
    # ``(word, other word, relation)``, which need not name ``form``
    links: tuple[tuple[str, str, str], ...] = ()
    # Original groups and annotations used by morphological analysis.
    inflection: tuple[tuple[str, ...], int, str] | None = None
    base_pos: str = ""


type Reader = Callable[[], Iterator[Entry]]

UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}
COMMON_NAME = "nazwa_pospolita"
WFN_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"
WFN_PARENT = 4  # column of the node a word derives from


def tab(lines: Iterable[str]) -> Iterator[Entry]:
    """Read entries from a Morfeusz tab dictionary."""
    for parts in iter_tab_rows(lines):
        form, lemma, tag, names, quals = (
            *(part.strip() for part in parts),
            "",
            "",
            "",
        )[:5]
        yield Entry(
            form,
            lemma.split(":", 1)[0],
            tag,
            "" if names == COMMON_NAME else names,
            quals.replace(",", "|"),
            inflection=((parts[1].split(":", 1)[0],), tab_meta(parts), tag),
        )


def nkjp(lines: Iterable[str]) -> Iterator[Entry]:
    """Read token entries from NKJP1M JSON lines."""
    for line in lines:
        if not line:
            continue
        sentence = json.loads(line)
        tags = sentence.get("tags") or [""] * len(sentence["tokens"])
        rich_tags = sentence.get("tags") or sentence.get("poses")
        for form, lemma, tag, rich_tag in zip(
            sentence["tokens"],
            sentence["lemmas"],
            tags,
            rich_tags if rich_tags is not None else tags,
            strict=True,
        ):
            base = lemma.split(":", 1)[0]
            meta = tag_pos_meta(rich_tag) if rich_tags is not None else 0
            yield Entry(
                form,
                base,
                tag,
                token=True,
                inflection=((base,), meta, rich_tag),
            )


def morphynet(lines: Iterable[str]) -> Iterator[Entry]:
    """Read base and derived entries from MorphyNet TSV rows."""
    for line in lines:
        base, word, base_pos, word_pos, affix, affix_type = line.split("\t")
        yield Entry(base, base, base_pos)
        yield Entry(
            word,
            word,
            word_pos,
            affix=f"{affix}:{affix_type}",
            links=((word, base, "derivation"),),
            base_pos=base_pos,
        )


def metamorphosis(lines: Iterable[str]) -> Iterator[Entry]:
    """Read segmented entries from UniSegments pol-Metamorphosis."""
    for line in lines:
        form, lemmas, upos, segmentation, *_ = line.split("\t")
        group = tuple(lemmas.split("|"))
        for i, lemma in enumerate(group):
            yield Entry(
                form,
                lemma,
                UPOS.get(upos, ""),
                segmentation=segmentation.replace(" ", ""),
                inflection=(group, int(InflectionMeta.HAS_NON_BREV), "")
                if i == 0
                else None,
            )


PARSERS: dict[
    Callable[..., object], Callable[[Iterable[str]], Iterator[Entry]]
] = {
    parse_tab: tab,
    parse_nkjp: nkjp,
    parse_morphynet: morphynet,
    parse_metamorphosis: metamorphosis,
}


def read_source(source: SourceInput) -> Iterator[Entry]:
    """Read ``Entry`` records from a ``SourceInput`` slice."""
    if source.parser is not parse_korba:
        return source.parse_with(PARSERS[source.parser])
    return korba(source.path, source.members or ())


def korba(path: Path, members: tuple[str, ...]) -> Iterator[Entry]:
    """Read KORBA TEI morphosyntax members from a zip archive."""
    with zipfile.ZipFile(path) as archive:
        for member in members:
            for form, lemmas, meta, tag in parse_korba_xml(
                archive.read(member)
            ):
                yield Entry(
                    form,
                    lemmas[0],
                    tag,
                    token=True,
                    inflection=(tuple(lemmas), meta, tag),
                )


def wfn(path: Path) -> Iterator[Entry]:
    """Read words and parent derivation links from Polish WFN."""
    with zipfile.ZipFile(path) as archive, archive.open(WFN_MEMBER) as raw:
        rows = [
            line.rstrip("\r\n").split("\t")
            for line in io.TextIOWrapper(raw, encoding="utf-8")
        ]
    # A row names its parent by the node number of the first column.
    words = {row[0]: row[1] for row in rows if len(row) > 1}
    for row in rows:
        if row == [""]:
            continue
        if len(row) != WFN_PARENT + 1:
            msg = f"Malformed row in {path}"
            raise ValueError(msg)
        parent_id = row[WFN_PARENT]
        links = (
            ((row[1], words[parent_id], "derivation"),) if parent_id else ()
        )
        yield Entry(row[1], links=links)


def vulgarisms(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read vulgar forms from a line-per-word list."""
    for line in text_lines(paths[0]):
        yield Entry(line.strip(), qualifiers="wulg.")


def ccpl(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read CCPL; a document found in both releases is counted once."""
    seen: set[str] = set()
    for path in paths:
        with zipfile.ZipFile(path) as archive:
            for member in archive.namelist():
                document = member.rsplit("/", 1)[-1]
                if (
                    not document.endswith(".ann.xml")
                    or document.startswith("._")
                    or document in seen
                ):
                    continue
                seen.add(document)
                yield from ccl_document(archive.read(member))


def ccl_document(xml: bytes) -> Iterator[Entry]:
    """Parse one CCL XML document, falling back to regex on errors."""
    try:
        # Archive integrity is verified by SHA-256.
        root = ET.fromstring(xml)  # noqa: S314
    except ET.ParseError:
        # A few hand-edited documents are broken: keep their words.
        for orth in re.findall(r"<orth>([^<]*)</orth>", xml.decode()):
            yield Entry(html.unescape(orth), token=True)
    else:
        yield from map(ccl_token, root.iter("tok"))


def ccl_token(token: ET.Element) -> Entry:
    """Convert one CCL ``<tok>`` element into an ``Entry``."""
    lex = token.find("lex[@disamb='1']")
    lex = token.find("lex") if lex is None else lex
    lemma = "" if lex is None else lex.findtext("base", "")
    tag = "" if lex is None else lex.findtext("ctag", "")
    return Entry(token.findtext("orth", ""), lemma, tag, token=True)


# Affixes and signs are not words.
KAIKKI_SKIPPED = frozenset(
    {"suffix", "prefix", "interfix", "punct", "symbol", "character"}
)
KAIKKI_POS = {
    "noun": "N",
    "name": "N",
    "adj": "J",
    "adv": "R",
    "verb": "V",
    "intj": "interj",
    "prep": "prep",
    "conj": "conj",
    "num": "num",
    "particle": "part",
}
# Wiktionary labels as the dictionary qualifiers of SGJP and PoliMorf.
KAIKKI_QUALIFIERS = {
    "colloquial": "pot.",
    "obsolete": "daw.",
    "archaic": "daw.",
    "dated": "przest.",
    "vulgar": "wulg.",
    "rare": "rzad.",
    "dialectal": "gwar.",
    "regional": "reg.",
    "historical": "hist.",
    "slang": "slang",
    "diminutive": "zdrobn.",
    "augmentative": "zgrub.",
    "derogatory": "pejor.",
    "pejorative": "pejor.",
    "literary": "książk.",
    "humorous": "żart.",
    "offensive": "obraź.",
    "neologism": "neol.",
}
# Rows of an inflection table that are not forms.
KAIKKI_NOT_FORMS = frozenset(
    {"table-tags", "inflection-template", "class", "romanization"}
)
KAIKKI_WORD_LISTS = ("derived", "related", "synonyms", "antonyms")
PL_LISTS = ("related", "synonyms", "antonyms", "hypernyms", "hyponyms")
# Word lists naming a relation, and whether the listed word is the
# first of the pair.
KAIKKI_LISTS = {
    "related": ("family", False),
    "synonyms": ("synonym", False),
    "antonyms": ("antonym", False),
    "hypernyms": ("hypernym", False),
    "hyponyms": ("hypernym", True),
    "derived": ("derivation", True),
    "alt_of": ("variant", False),
}
KAIKKI_INFLECTION = frozenset({"declension", "conjugation", "inflection"})
# Etymology templates naming the Polish base and formants of a word.
KAIKKI_AFFIXED = frozenset({"af", "affix", "surf"})
KAIKKI_BORROWED = frozenset({"bor", "bor+", "lbor", "ubor", "slbor"})


def single_word(text: str) -> str:
    """Return ``text`` if it is one word, else nothing."""
    parts = text.split()
    return parts[0] if len(parts) == 1 else ""


def qualifiers(tags: Iterable[str]) -> str:
    """Join the known labels; Polish abbreviations stay as they are."""
    found = {
        KAIKKI_QUALIFIERS.get(tag, tag if tag.endswith(".") else "")
        for tag in tags
    }
    return joined(found)


def affix_kind(part: str) -> str:
    """Classify a hyphen-marked affix as prefix, suffix or interfix."""
    if part.startswith("-"):
        return "interfix" if part.endswith("-") else "suffix"
    return "prefix" if part.endswith("-") else ""


def etymology(templates: list[dict[str, Any]]) -> tuple[str, str, str]:
    """Return the formations, affixes and source languages."""
    formations: set[str] = set()
    affixes: set[str] = set()
    origins: set[str] = set()
    for template in templates:
        name, args = template["name"], template.get("args", {})
        numbered = [args[k] for k in sorted(args, key=len) if k.isdigit()]
        if len(numbered) < 2 or numbered[0] != "pl":  # noqa: PLR2004
            continue
        rest = numbered[1:]
        if name in ("ety", "etymon"):
            name, rest = rest[0].removeprefix(":"), rest[1:]
        if name in KAIKKI_BORROWED:
            # ``{bor|pl|de|Fahrt}`` or ``{ety|pl|:bor|de:Fahrt}``.
            code = rest[0].partition(":")[0] if rest else ""
            origins.add(code)
        elif name in KAIKKI_AFFIXED:
            parts = [part.partition("<")[0] for part in rest]
            kinds = [(part, affix_kind(part)) for part in parts if part]
            if not any(kind for _, kind in kinds):
                continue
            # A lone affix names no base.
            if len(kinds) > 1:
                formations.add("+".join(part for part, _ in kinds))
            affixes.update(
                f"{part.strip('-')}:{kind}" for part, kind in kinds if kind
            )
    return joined(formations), joined(affixes), joined(origins)


def joined(values: set[str]) -> str:
    """Join non-empty values sorted and separated by ``|``."""
    return "|".join(sorted(values - {""}))


def kaikki(
    paths: tuple[Path, ...],
    form_source: str | None = None,
    lists: tuple[str, ...] = (),
) -> Iterator[Entry]:
    """Read a Wiktionary edition.

    ``form_source`` is the source of forms that name none; ``lists``
    are the word lists read as relations of the headword.
    """
    with gzip.open(paths[0], "rt", encoding="utf-8") as handle:
        for line in handle:
            yield from kaikki_entry(json.loads(line), form_source, lists)


def kaikki_links(
    data: dict[str, Any], headword: str, lists: tuple[str, ...]
) -> tuple[tuple[str, str, str], ...]:
    """Collect word-list relations for a Kaikki headword."""
    links = []
    # The English edition also lists words under each sense.
    for holder in (data, *data.get("senses", [])):
        for name in lists:
            relation, listed_first = KAIKKI_LISTS[name]
            for item in holder.get(name, []):
                if word := single_word(item.get("word", "")):
                    pair = (
                        (word, headword) if listed_first else (headword, word)
                    )
                    links.append((*pair, relation))
    return tuple(links)


def kaikki_entry(
    data: dict[str, Any], form_source: str | None, lists: tuple[str, ...]
) -> Iterator[Entry]:
    """Convert one Kaikki JSON object into ``Entry`` records."""
    headword = single_word(data["word"])
    if not headword or data.get("pos") in KAIKKI_SKIPPED:
        return
    pos = KAIKKI_POS.get(data.get("pos", ""), "")
    senses = data.get("senses", [])
    lemma = headword
    # An entry that only describes a form belongs to another lemma.
    if senses and all(sense.get("form_of") for sense in senses):
        lemma = single_word(senses[0]["form_of"][0].get("word", ""))
    tags = list(data.get("tags", [])) + list(data.get("raw_tags", []))
    for sense in senses:
        tags += sense.get("tags", []) + sense.get("raw_tags", [])
    formation, affix, origin = etymology(data.get("etymology_templates", []))
    yield Entry(
        headword,
        lemma,
        pos,
        qualifiers=qualifiers(tags),
        affix=affix,
        formation=formation,
        origin=origin,
        links=kaikki_links(data, headword, lists),
    )
    for form in data.get("forms", []):
        labels = form.get("tags", [])
        word = single_word(form.get("form", ""))
        if not word or KAIKKI_NOT_FORMS.intersection(labels):
            continue
        # The English edition also lists derivatives among the forms,
        # outside its inflection tables.
        inflected = form.get("source", form_source) in KAIKKI_INFLECTION
        inflected |= bool({"comparative", "superlative"}.intersection(labels))
        yield Entry(
            word,
            headword if inflected else "",
            pos if inflected else "",
            qualifiers=qualifiers(labels + form.get("raw_tags", [])),
        )
    for name in KAIKKI_WORD_LISTS:
        for item in data.get(name, []):
            if word := single_word(item.get("word", "")):
                yield Entry(word)


PLWN_DC_TYPE = "{https://globalwordnet.github.io/schemas/dc/}type"
PLWN_POS = {"n": "N", "v": "V", "a": "J", "r": "R"}
# Artificial all-caps roots of the plWordNet taxonomy, not Polish words.
PLWN_SKIP = frozenset({"CZASOWNIK", "GERUNDIUM"})
# Sense relations mapped to Stage 02 relation names; symmetric
# ``derivation`` and aspect pairs belong to ``family``.
PLWN_SENSE_RELATIONS = {
    "diminutive": "derivation",
    "augmentative": "derivation",
    "feminine": "derivation",
    "young": "derivation",
    "derivation": "family",
    "similar": "family",
    "simple_aspect_pi": "family",
    "secondary_aspect_pi": "family",
    "anto_gradable": "antonym",
    "anto_simple": "antonym",
    "anto_converse": "antonym",
}
PLWN_OTHER_FAMILY = frozenset({"plwn:3425", "plwn:3426", "plwn:3587"})
PLWN_HYPERNYM = frozenset({"hypernym", "instance_hypernym"})


def plwn_sense_relation(elem: ET.Element) -> str:
    """Map a plWordNet ``<SenseRelation>`` element to a relation."""
    rel_type = elem.attrib.get("relType", "")
    if relation := PLWN_SENSE_RELATIONS.get(rel_type):
        return relation
    if (
        rel_type == "other"
        and elem.attrib.get(PLWN_DC_TYPE) in PLWN_OTHER_FAMILY
    ):
        return "family"
    return ""


def plwn_links(
    sense_word: dict[str, str],
    sense_rels: list[tuple[str, str, str]],
    synset_words: dict[str, list[str]],
    hypernyms: list[tuple[str, str]],
) -> Iterator[Entry]:
    """Yield link-only ``Entry`` rows resolved from plWordNet tables."""
    for word, target, relation in sense_rels:
        if other := sense_word.get(target):
            yield Entry("", links=((word, other, relation),))
    for words in synset_words.values():
        unique = sorted(set(words))
        if len(unique) > 1:
            pairs = tuple(
                (first, second, "synonym")
                for idx, first in enumerate(unique)
                for second in unique[idx + 1 :]
            )
            yield Entry("", links=pairs)
    for source, target in hypernyms:
        if others := synset_words.get(target):
            pairs = tuple(
                (word, other, "hypernym")
                for word in synset_words[source]
                for other in others
            )
            yield Entry("", links=pairs)


def plwordnet(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read single-word lemmas and relations from WN-LMF XML."""
    sense_word: dict[str, str] = {}
    sense_rels: list[tuple[str, str, str]] = []
    synset_words: dict[str, list[str]] = {}
    hypernyms: list[tuple[str, str]] = []
    with gzip.open(paths[0], "rb") as handle:
        # Archive integrity is verified by SHA-256.
        for _, elem in ET.iterparse(handle, events=("end",)):  # noqa: S314
            if elem.tag == "LexicalEntry":
                lemma = elem.find("Lemma")
                word = (
                    single_word(lemma.attrib["writtenForm"])
                    if lemma is not None
                    else ""
                )
                if word and word not in PLWN_SKIP and lemma is not None:
                    pos = PLWN_POS.get(lemma.attrib["partOfSpeech"], "")
                    diminutive = False
                    for sense in elem.findall("Sense"):
                        sense_id = sense.attrib["id"]
                        sense_word[sense_id] = word
                        synset_words.setdefault(
                            sense.attrib["synset"], []
                        ).append(word)
                        for rel in sense.findall("SenseRelation"):
                            if rel.attrib.get("relType") == "diminutive":
                                diminutive = True
                            if kind := plwn_sense_relation(rel):
                                sense_rels.append(
                                    (word, rel.attrib["target"], kind)
                                )
                    yield Entry(
                        word,
                        word,
                        pos,
                        qualifiers="zdrobn." if diminutive else "",
                    )
                elem.clear()
            elif elem.tag == "Synset":
                synset_id = elem.attrib["id"]
                if synset_id in synset_words:
                    hypernyms.extend(
                        (synset_id, rel.attrib["target"])
                        for rel in elem.findall("SynsetRelation")
                        if rel.attrib.get("relType") in PLWN_HYPERNYM
                    )
                elem.clear()
    yield from plwn_links(sense_word, sense_rels, synset_words, hypernyms)


def cells(path: Path) -> Iterator[list[str]]:
    """Yield the rows of a TSV under its header."""
    lines = text_lines(path)
    next(lines)
    for line in lines:
        yield line.rstrip("\n").split("\t")


def variants(cell: str, separators: str = "/,") -> Iterator[str]:
    """Split a cell listing spellings; leave out remarks and phrases."""
    for variant in re.split(f"[{separators}]", re.sub(r"\(.*?\)", "", cell)):
        if word := single_word(variant.strip(" ?")):
            yield word


def zabawa(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read English loanword entries from Zabawa's TSV."""
    for row in cells(paths[0]):
        for word in variants(row[0]):
            yield Entry(word, word, origin="en")


def it_borrowings(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read IT loanwords and Polish equivalents with synonym links."""
    for _, polonized, equivalent in cells(paths[0]):
        equivalents = list(variants(equivalent))
        for word in variants(polonized):
            links = tuple((word, other, "synonym") for other in equivalents)
            yield Entry(word, word, origin="en", links=links)
        # The Polish equivalents are words too, but not borrowings.
        for word in equivalents:
            yield Entry(word)


def affix_examples(kind: str, paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the example words of a Wiktionary affix list."""
    lines = text_lines(paths[0])
    header = next(lines).rstrip("\n").split("\t")
    examples = header.index("examples")
    for line in lines:
        row_cells = line.rstrip("\n").split("\t")
        for word in row_cells[examples].split(","):
            if word != "-" and single_word(word):
                yield Entry(single_word(word), affix=f"{row_cells[0]}:{kind}")


def json_values(path: Path) -> Iterator[Any]:
    """Yield the JSON values of a file, on one line or many each."""
    text = path.read_text(encoding="utf-8").strip()
    decoder = json.JSONDecoder()
    position = 0
    while position < len(text):
        value, position = decoder.raw_decode(text, position)
        yield value
        while position < len(text) and text[position].isspace():
            position += 1


def slang_dictionary(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the headwords; definitions and examples describe them."""
    for entry in json_values(paths[0]):
        yield from slang_headword(entry["headword"])


def slang_headword(headword: str) -> Iterator[Entry]:
    """Split a slang headword into single-word entries."""
    for word in variants(headword, "/"):
        # ``w/e`` splits into letters; a hyphen starts a suffix.
        if len(word) > 1 and not word.startswith("-"):
            yield Entry(word, word, qualifiers="slang")


# ``Pochodzenie ...`` tags of the UW observatory.
UW_ORIGINS = {
    "angielskie": "en",
    "francuskie": "fr",
    "japońskie": "ja",
    "niemieckie": "de",
    "włoskie": "it",
    "rosyjskie": "ru",
    "łacińskie": "la",
}


# Fields of the observatory naming other words, and their relation.
UW_LINKS = {"Odsyłacze": "see_also", "Warianty": "variant"}
CROSS_REFERENCE = re.compile(r"\b(?:por|zob)\.(?: też)?")


def uw_links(
    entry: dict[str, Any], word: str
) -> Iterator[tuple[str, str, str]]:
    """Yield cross-reference and variant links from a UW entry."""
    senses = entry.get("senses", [])
    for holder in (entry, *senses):
        for field in holder.get("fields", []):
            if relation := UW_LINKS.get(field["label"]):
                text = CROSS_REFERENCE.sub(" ", field["text"])
                for other in variants(text, ",;"):
                    yield word, other, relation


def uw(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the one-word headwords of new words."""
    for entry in json_values(paths[0]):
        word = single_word(entry["headword"])
        if not word:
            continue
        origins = {
            UW_ORIGINS.get(tag["label"].removeprefix("Pochodzenie "), "")
            for tag in entry["tags"]
        }
        yield Entry(
            word,
            word,
            qualifiers="neol.",
            origin=joined(origins),
            links=tuple(uw_links(entry, word)),
        )


# Links, mentions and censored words are not running text.
NOT_TEXT = re.compile(r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*")
TOKEN = re.compile(r"\w+(?:[-'\u2019]\w+)*")


def tokens(text: str) -> Iterator[Entry]:
    """Split running text into counted words."""
    for token in TOKEN.findall(NOT_TEXT.sub(" ", text)):
        # An underscore is left by account names and hashtags.
        if "_" not in token:
            yield Entry(token, token=True)


def ojikm_corpus(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read running tokens from OJiKM corpus quotation contexts."""
    for unit in json_values(paths[0]):
        yield from tokens(unit["context"])


def dog_names(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read informal dog breed names with suffixes and derivations."""
    for name, gloss, kind, affix in cells(paths[0]):
        if word := single_word(name):
            suffix = f"{affix.removeprefix('-')}:suffix" if affix else ""
            # The gloss of a suffixed name is the word it was made from.
            base = single_word(gloss) if kind.startswith("sufiksacja") else ""
            links = ((word, base, "derivation"),) if base else ()
            yield Entry(
                word, word, qualifiers="slang", affix=suffix, links=links
            )


def wordpress_page(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read tokens from rendered WordPress HTML pages."""
    for page in json_values(paths[0]):
        body = page["content"]["rendered"]
        # Inline tags may split a word; the rest separate words.
        body = re.sub(r"</?(?:a|em|i|span|strong)\b[^>]*>", "", body)
        yield from tokens(html.unescape(re.sub(r"<[^>]+>", " ", body)))


# The first line of the dictionary: a headword and its definition.
MTG_ENTRY = re.compile(r"^\S+ (?:\(wym[^)]*\) )?\u2018", re.MULTILINE)
# Etymons ``<ang. ...>`` and pronunciations ``(wym. ...)``.
MTG_METADATA = re.compile(r"<[^<>]*>|\(wym\.[^()]*\)")


def mtg_thesis(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the dictionary part of the thesis, without its metadata."""
    text = paths[0].read_text(encoding="utf-8")
    entry = MTG_ENTRY.search(text)
    if entry is None:
        msg = f"No dictionary entry found in {paths[0]}"
        raise ValueError(msg)
    yield from tokens(MTG_METADATA.sub(" ", text[entry.start() :]))


def ban_pl(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the posts; upstream publishes the password in its README.

    It is meant to stop scrapers, so it is kept out of this repository:
    put it in ``password.txt`` next to the archive.
    """
    key = paths[0].with_name("password.txt")
    if not key.is_file():
        msg = f"BAN-PL needs its archive password in {key}"
        raise FileNotFoundError(msg)
    password = key.read_text(encoding="utf-8").strip().encode()
    with (
        zipfile.ZipFile(paths[0]) as archive,
        archive.open("BAN-PL.csv", pwd=password) as raw,
        io.TextIOWrapper(raw, encoding="utf-8", newline="") as handle,
    ):
        for row in csv.DictReader(handle):
            yield from tokens(row["Text"])


def sentences(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read tokens from JSONL files containing a ``sentence`` field."""
    for path in paths:
        for row in json_values(path):
            yield from tokens(row["sentence"])


def youth_slang(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the slang headword and the running text of each row."""
    for path in paths:
        table = pq.read_table(path, columns=["słowo slangowe", "tekst"])
        for row in table.to_pylist():
            yield from slang_headword(row["słowo slangowe"] or "")
            yield from tokens(row["tekst"] or "")


def text_lines(path: Path) -> Iterator[str]:
    """Yield UTF-8 lines from ``path``."""
    with path.open(encoding="utf-8") as handle:
        yield from handle


# Sources read only for the word list: the manifest files to read and
# their reader. A source without a manifest is left out.
OTHER_SOURCES: dict[
    str, tuple[tuple[str, ...], Callable[[tuple[Path, ...]], Iterator[Entry]]]
] = {
    "kaikki_plwiktionary": (
        ("plwiktionary-pl.jsonl.gz",),
        partial(
            kaikki,
            form_source="declension",
            lists=PL_LISTS,
        ),
    ),
    "kaikki_enwiktionary": (
        ("enwiktionary-pl.jsonl.gz",),
        partial(kaikki, lists=(*PL_LISTS, "derived", "alt_of")),
    ),
    "plwordnet": (
        ("plwordnet-5.0-wn-lmf-1.4.1-2026-10-28.xml.gz",),
        plwordnet,
    ),
    "zabawa_english_loans": (("loans.tsv",), zabawa),
    "it_english_borrowings": (("borrowings.tsv",), it_borrowings),
    "wiktionary_prefixes": (
        ("prefixes.tsv",),
        partial(affix_examples, "prefix"),
    ),
    "wiktionary_suffixes": (
        ("suffixes.tsv",),
        partial(affix_examples, "suffix"),
    ),
    "ojikm_slownik": (("entries.jsonl",), slang_dictionary),
    "slangu_pl": (("entries.jsonl",), slang_dictionary),
    "obserwatorium_uw": (("entries.jsonl",), uw),
    "ojikm_korpus": (("units.jsonl",), ojikm_corpus),
    "klauze_dog_names": (("names.tsv",), dog_names),
    "psychatog_mtg_slang": (("page.json",), wordpress_page),
    "mtg_sociolect_wojcik": (("slownik.txt",), mtg_thesis),
    "ban_pl": (("BAN-PL_2.zip",), ban_pl),
    "8tags": (
        ("train.jsonl", "validation.jsonl", "test.jsonl"),
        sentences,
    ),
    "polish_youth_slang_classification": (
        ("train.parquet", "validation.parquet", "test.parquet"),
        youth_slang,
    ),
    "ban_pl_vulgarisms": (("polish_vulgarisms.txt",), vulgarisms),
    # The newer release first.
    "ccpl": (("CCPL_rev_2.zip", "ccpl-3.05.zip"), ccpl),
}


def other_inputs(
    sources_dir: Path, downloads_dir: Path
) -> Iterator[tuple[str, Reader]]:
    """Yield ``(source_id, reader)`` pairs for ``OTHER_SOURCES``."""
    for source_id, (names, reader) in OTHER_SOURCES.items():
        if not any(sources_dir.glob(f"*/{source_id}/SOURCE.yaml")):
            continue
        manifest = find_manifest(sources_dir, source_id)
        paths = {
            item.path: resolve_file_path(manifest, item, downloads_dir)
            for item in manifest.files
        }
        yield source_id, partial(reader, tuple(paths[name] for name in names))


def word_inputs(
    sources_dir: Path, downloads_dir: Path, workers: int
) -> list[tuple[str, Reader]]:
    """List ``(source_id, reader)`` pairs, one per parallel job."""
    # The slow single files go first, so that they do not finish last.
    inputs = list(other_inputs(sources_dir, downloads_dir))
    inputs += [
        (source.source.source_id, partial(read_source, source))
        for source in find_inputs(
            sources_dir, downloads_dir, workers, LEMMA_SOURCES
        )
    ]
    wfn_id = SourceFlag.POLISH_WFN.source_id
    manifest = find_manifest(sources_dir, wfn_id)
    (path,) = declared_files(manifest, downloads_dir, ".zip")
    inputs.append((wfn_id, partial(wfn, path)))
    return inputs
