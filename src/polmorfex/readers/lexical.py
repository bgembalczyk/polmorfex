"""Reader classes and parsers for ``data/sources/lexical/`` sources."""

import gzip
import html
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from abc import abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Self, override

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import (
    TAB_TAG_COL,
    Entry,
    InflectionMeta,
    Parser,
    Reader,
    Record,
    RichRecord,
    SlangDictionaryReader,
    cells,
    declared_files,
    find_tab_data_offset,
    iter_tab_rows,
    joined,
    json_values,
    lines,
    plain_as_rich,
    single_word,
    split_byte_ranges,
    tab_meta,
    tag_pos_meta,
    text_lines,
    variants,
)
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.sources import SourceManifest


# --------------------------------------------------------------- Kaikki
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
                formations.add(MORPH_SEPARATOR.join(part for part, _ in kinds))
            affixes.update(
                f"{part.strip('-')}:{kind}" for part, kind in kinds if kind
            )
    return joined(formations), joined(affixes), joined(origins)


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


def kaikki_entries(
    data: dict[str, Any], form_source: str | None, lists: tuple[str, ...]
) -> Iterator[tuple[Entry, str]]:
    """Convert a Kaikki object into entries with their native fields."""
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
    yield (
        Entry(
            headword,
            lemma,
            pos,
            qualifiers=qualifiers(tags),
            affix=affix,
            formation=formation,
            origin=origin,
            links=kaikki_links(data, headword, lists),
        ),
        "word",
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
        yield (
            Entry(
                word,
                headword if inflected else "",
                pos if inflected else "",
                qualifiers=qualifiers(labels + form.get("raw_tags", [])),
            ),
            "forms",
        )
    for name in KAIKKI_WORD_LISTS:
        for item in data.get(name, []):
            if word := single_word(item.get("word", "")):
                yield Entry(word), name


def kaikki_entry(
    data: dict[str, Any], form_source: str | None, lists: tuple[str, ...]
) -> Iterator[Entry]:
    """Convert one Kaikki JSON object into ``Entry`` records."""
    for entry, _ in kaikki_entries(data, form_source, lists):
        yield entry


class KaikkiReader(Reader):
    """Shared base for Kaikki Wiktionary JSONL editions."""

    form_source: ClassVar[str | None] = None
    lists: ClassVar[tuple[str, ...]] = ()

    @override
    def read(self) -> Iterator[Entry]:
        """Yield entries parsed from a Kaikki Wiktionary dump."""
        with gzip.open(self.paths[0], "rt", encoding="utf-8") as handle:
            for line in handle:
                yield from kaikki_entry(
                    json.loads(line), self.form_source, self.lists
                )


class KaikkiPlWiktionaryReader(KaikkiReader):
    """Reader for Polish Wiktionary (Kaikki extract)."""

    source_id = "kaikki_plwiktionary"
    files: ClassVar[tuple[str, ...]] = ("plwiktionary-pl.jsonl.gz",)
    form_source: ClassVar[str | None] = "declension"
    lists: ClassVar[tuple[str, ...]] = PL_LISTS


class KaikkiEnWiktionaryReader(KaikkiReader):
    """Reader for Polish entries in English Wiktionary (Kaikki)."""

    source_id = "kaikki_enwiktionary"
    files: ClassVar[tuple[str, ...]] = ("enwiktionary-pl.jsonl.gz",)
    lists: ClassVar[tuple[str, ...]] = (*PL_LISTS, "derived", "alt_of")


# ------------------------------------------------------------ plWordNet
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
    yield from plwn_hypernym_links(synset_words, hypernyms)


def plwn_hypernym_links(
    synset_words: dict[str, list[str]], hypernyms: list[tuple[str, str]]
) -> Iterator[Entry]:
    """Resolve synset hypernyms to links between their words."""
    for source, target in hypernyms:
        if others := synset_words.get(target):
            pairs = tuple(
                (word, other, "hypernym")
                for word in synset_words[source]
                for other in others
            )
            yield Entry("", links=pairs)


class PlWordNetReader(Reader):
    """Reader for plWordNet 5.0 (Słowosieć) WN-LMF XML."""

    source_id = "plwordnet"
    files: ClassVar[tuple[str, ...]] = (
        "plwordnet-5.0-wn-lmf-1.4.1-2026-10-28.xml.gz",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield single-word lemmas and relations from plWordNet."""
        sense_word: dict[str, str] = {}
        sense_rels: list[tuple[str, str, str]] = []
        synset_words: dict[str, list[str]] = {}
        hypernyms: list[tuple[str, str]] = []
        with gzip.open(self.paths[0], "rb") as handle:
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


# ------------------------------------------- Loanwords, affixes & slang
def loan_entries(value: str) -> Iterator[Entry]:
    """Normalize variants of English lexical loans."""
    for word in variants(value):
        yield Entry(word, word, origin="en")


def it_borrowing_entries(
    polonized: str, equivalent: str
) -> Iterator[tuple[Entry, str]]:
    """Normalize loanwords and equivalents with their source fields."""
    equivalents = list(variants(equivalent))
    for word in variants(polonized):
        links = tuple((word, other, "synonym") for other in equivalents)
        yield Entry(word, word, origin="en", links=links), "polonized"
    for word in equivalents:
        yield Entry(word), "polish_equivalent"


def wiktionary_affix_entries(
    name: str, examples: str, kind: str
) -> Iterator[Entry]:
    """Normalize the examples attached to one affix."""
    for word in examples.split(","):
        if word != "-" and single_word(word):
            yield Entry(single_word(word), affix=f"{name}:{kind}")


class ZabawaEnglishLoansReader(Reader):
    """Reader for M. Zabawa's English lexical loans table."""

    source_id = "zabawa_english_loans"
    files: ClassVar[tuple[str, ...]] = ("loans.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield English loanwords from ``loans.tsv``."""
        for row in cells(self.paths[0]):
            yield from loan_entries(row[0])


class ItEnglishBorrowingsReader(Reader):
    """Reader for English-to-Polish IT borrowings."""

    source_id = "it_english_borrowings"
    files: ClassVar[tuple[str, ...]] = ("borrowings.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield IT loanwords and Polish equivalents."""
        for _, polonized, equivalent in cells(self.paths[0]):
            for entry, _ in it_borrowing_entries(polonized, equivalent):
                yield entry


class WiktionaryAffixReader(Reader):
    """Shared base for Wiktionary prefix and suffix example tables."""

    affix_kind_name: ClassVar[str]

    @override
    def read(self) -> Iterator[Entry]:
        """Yield example words annotated with their affix."""
        rows = text_lines(self.paths[0])
        header = split_tsv_line(next(rows))
        examples = header.index("examples")
        for line in rows:
            row_cells = split_tsv_line(line)
            yield from wiktionary_affix_entries(
                row_cells[0],
                row_cells[examples],
                self.affix_kind_name,
            )


class WiktionaryPrefixesReader(WiktionaryAffixReader):
    """Reader for the Wiktionary Polish prefixes table."""

    source_id = "wiktionary_prefixes"
    files: ClassVar[tuple[str, ...]] = ("prefixes.tsv",)
    affix_kind_name = "prefix"


class WiktionarySuffixesReader(WiktionaryAffixReader):
    """Reader for the Wiktionary Polish suffixes table."""

    source_id = "wiktionary_suffixes"
    files: ClassVar[tuple[str, ...]] = ("suffixes.tsv",)
    affix_kind_name = "suffix"


class OjikmSlownikReader(SlangDictionaryReader):
    """Reader for the OJiKM youth slang dictionary."""

    source_id = "ojikm_slownik"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)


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


def uw_entries(entry: dict[str, Any]) -> Iterator[Entry]:
    """Normalize an observatory headword and its lexical relations."""
    word = single_word(entry["headword"])
    if not word:
        return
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


def dog_name_entries(
    name: str, gloss: str, kind: str, affix: str
) -> Iterator[Entry]:
    """Normalize a dog breed name and its potential derivation."""
    if word := single_word(name):
        suffix = f"{affix.removeprefix('-')}:suffix" if affix else ""
        base = single_word(gloss) if kind.startswith("sufiksacja") else ""
        links = ((word, base, "derivation"),) if base else ()
        yield Entry(word, word, qualifiers="slang", affix=suffix, links=links)


class ObserwatoriumUwReader(Reader):
    """Reader for the UW Observatory of Polish Neologisms."""

    source_id = "obserwatorium_uw"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield neologisms, origins and links from OJ UW JSONL."""
        for entry in json_values(self.paths[0]):
            yield from uw_entries(entry)


class KlauzeDogNamesReader(Reader):
    """Reader for M. Klauze's informal dog breed names."""

    source_id = "klauze_dog_names"
    files: ClassVar[tuple[str, ...]] = ("names.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield dog breed slang names with suffix derivations."""
        for name, gloss, kind, affix in cells(self.paths[0]):
            yield from dog_name_entries(name, gloss, kind, affix)


class BanPlVulgarismsReader(Reader):
    """Reader for the BAN-PL Polish vulgarisms list."""

    source_id = "ban_pl_vulgarisms"
    files: ClassVar[tuple[str, ...]] = ("polish_vulgarisms.txt",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield vulgar word forms."""
        for line in text_lines(self.paths[0]):
            yield Entry(line.strip(), qualifiers="wulg.")


# ----------------------------------------------------------------- CCPL
def ccl_token(token: ET.Element) -> Entry:
    """Convert one CCL ``<tok>`` element into an ``Entry``."""
    lex = token.find("lex[@disamb='1']")
    lex = token.find("lex") if lex is None else lex
    lemma = "" if lex is None else lex.findtext("base", "")
    tag = "" if lex is None else lex.findtext("ctag", "")
    return Entry(token.findtext("orth", ""), lemma, tag, token=True)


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


class CcplReader(Reader):
    """Reader for the Corpus of the Colloquial Polish Language."""

    source_id = "ccpl"
    # The newer release first.
    files: ClassVar[tuple[str, ...]] = ("CCPL_rev_2.zip", "ccpl-3.05.zip")

    @override
    def read(self) -> Iterator[Entry]:
        """Yield deduplicated CCL XML tokens from CCPL archives."""
        seen: set[str] = set()
        for path in self.paths:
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


# ----------------------------------------------------------- Polish WFN
WFN_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"
WFN_PARENT = 4  # column of the node a word derives from


class PolishWfnReader(Reader):
    """Reader for the Polish Word-Formation Network."""

    source_id = "polish_wfn"
    file_suffix = ".zip"

    @override
    def read(self) -> Iterator[Entry]:
        """Yield words and derivation parent links from Polish WFN."""
        path = self.paths[0]
        with zipfile.ZipFile(path) as archive, archive.open(WFN_MEMBER) as raw:
            rows = [
                split_tsv_line(line)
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
                ((row[1], words[parent_id], "derivation"),)
                if parent_id
                else ()
            )
            yield Entry(row[1], links=links)


# ---------------------------------------- Lemma & parallel core sources
UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}
COMMON_NAME = "nazwa_pospolita"
TEI_NS = "{http://www.tei-c.org/ns/1.0}"
XML_ID_ATTR = "{http://www.w3.org/XML/1998/namespace}id"
KORBA_MORPH_SUFFIX = "ann_morphosyntax.xml"


def parse_morphynet(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse derivations; both words of a row count as lemmas."""
    for line in lines_iter:
        parts = line.split("\t")
        yield "", [parts[0], parts[1]]


def parse_metamorphosis(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse UniSegments rows; lemmas are separated by ``|``."""
    for line in lines_iter:
        parts = line.split("\t")
        yield parts[0], parts[1].split("|")


def unisegments_pos(upos: str, count: int) -> list[str]:
    """Return the coarse POS of each of ``count`` lemmas of a form.

    UniSegments lists one UPOS per lemma (``VERB|AUX|AUX``). A single
    UPOS covers every lemma; any other number of them is ambiguous, so
    no lemma gets a POS.
    """
    tags = [UPOS.get(item, "") for item in upos.split("|")]
    if len(tags) == 1:
        return tags * count
    return tags if len(tags) == count else [""] * count


def parse_metamorphosis_rich(
    lines_iter: Iterable[str],
) -> Iterator[RichRecord]:
    """Parse UniSegments rows with non-brev flag and empty tag."""
    flag = int(InflectionMeta.HAS_NON_BREV)
    for form, lemmas in parse_metamorphosis(lines_iter):
        yield form, lemmas, flag, ""


def parse_tab(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse a Morfeusz dictionary, skipping comments and copyright."""
    for parts in iter_tab_rows(lines_iter):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_annotated(
    lines_iter: Iterable[str],
) -> Iterator[tuple[str, list[str], int]]:
    """Parse Morfeusz rows with POS and proper-name metadata flags."""
    for form, lemmas, meta, _ in parse_tab_rich(lines_iter):
        yield form, lemmas, meta


def parse_tab_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in iter_tab_rows(lines_iter):
        tag = parts[TAB_TAG_COL].strip() if len(parts) > TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], tab_meta(parts), tag


def parse_nkjp(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse NKJP1M JSON lines, one sentence per line."""
    for line in lines_iter:
        if not line:
            continue
        sentence = json.loads(line)
        for token, lemma in zip(
            sentence["tokens"], sentence["lemmas"], strict=True
        ):
            yield token, [lemma.split(":", 1)[0]]


def parse_nkjp_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse NKJP1M JSON lines with metadata flags and raw tag."""
    for line in lines_iter:
        if not line:
            continue
        sentence = json.loads(line)
        tags = sentence.get("tags") or sentence.get("poses")
        toks = sentence["tokens"]
        lemmas = sentence["lemmas"]
        if tags is None:
            for token, lemma in zip(toks, lemmas, strict=True):
                yield (
                    token,
                    [lemma.split(":", 1)[0]],
                    int(InflectionMeta.NONE),
                    "",
                )
        else:
            for token, lemma, tag in zip(toks, lemmas, tags, strict=True):
                yield (
                    token,
                    [lemma.split(":", 1)[0]],
                    int(tag_pos_meta(tag)),
                    tag,
                )


def collect_korba_msds(
    interps_elem: ET.Element,
) -> dict[str, tuple[str, str, str]]:
    """Map KORBA MSD symbol ids to ``(base, ctag, msd)`` tuples."""
    msds: dict[str, tuple[str, str, str]] = {}
    for lex in interps_elem:
        base = ""
        ctag = ""
        for field in lex:
            fname = field.attrib.get("name")
            if fname == "base":
                elem = field.find(f"{TEI_NS}string")
                if elem is not None and elem.text:
                    base = elem.text
            elif fname == "ctag":
                sym = field.find(f"{TEI_NS}symbol")
                if sym is not None:
                    ctag = sym.attrib.get("value", "")
            elif fname == "msd":
                for sym in field.iter(f"{TEI_NS}symbol"):
                    msd_id = sym.attrib.get(XML_ID_ATTR)
                    if msd_id:
                        msds[msd_id] = (
                            base,
                            ctag,
                            sym.attrib.get("value", ""),
                        )
    return msds


def parse_korba_disamb(disamb_elem: ET.Element) -> tuple[str | None, str]:
    """Read the disambiguated MSD id and interpretation string."""
    choice_id: str | None = None
    interp = ""
    report = disamb_elem.find(f"{TEI_NS}fs")
    if report is None:
        return None, ""
    for field in report:
        fname = field.attrib.get("name")
        if fname == "choice":
            fval = field.attrib.get("fVal", "")
            if fval.startswith("#"):
                choice_id = fval[1:]
        elif fname == "interpretation":
            elem = field.find(f"{TEI_NS}string")
            if elem is not None and elem.text:
                interp = elem.text
    return choice_id, interp


def korba_segment_record(seg: ET.Element) -> RichRecord | None:
    """Parse one KORBA TEI ``<seg>`` element into a ``RichRecord``."""
    fs = seg.find(f"{TEI_NS}fs")
    if fs is None:
        return None
    orth = ""
    msds: dict[str, tuple[str, str, str]] = {}
    choice_id: str | None = None
    interp = ""
    for field in fs:
        fname = field.attrib.get("name")
        if fname == "orth":
            elem = field.find(f"{TEI_NS}string")
            if elem is not None and elem.text:
                orth = elem.text
        elif fname == "interps":
            msds = collect_korba_msds(field)
        elif fname == "disamb":
            choice_id, interp = parse_korba_disamb(field)
    if choice_id and choice_id in msds:
        base, ctag, msd = msds[choice_id]
        tag = f"{ctag}:{msd}" if msd else ctag
    elif interp:
        parts = interp.split(":")
        base = parts[0]
        tag = ":".join(parts[1:])
    else:
        return None
    lemma = base.split(":", 1)[0]
    meta = int(tag_pos_meta(tag) | InflectionMeta.HAS_QUAL_ARCHAIC)
    return orth, [lemma], meta, tag


def parse_korba_xml(xml_bytes: bytes) -> Iterator[RichRecord]:
    """Parse one KORBA TEI ``ann_morphosyntax.xml`` document."""
    # Archive integrity is verified by SHA-256 before reading.
    root = ET.fromstring(xml_bytes)  # noqa: S314
    for seg in root.iter(f"{TEI_NS}seg"):
        record = korba_segment_record(seg)
        if record is not None:
            yield record


def parse_korba(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse one KORBA TEI XML stream into plain ``(form, lemmas)``."""
    payload = "\n".join(lines_iter).encode("utf-8")
    for form, lemmas, _, _ in parse_korba_xml(payload):
        yield form, lemmas


def parse_korba_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse one KORBA TEI XML stream with archaic metadata and tag."""
    payload = "\n".join(lines_iter).encode("utf-8")
    yield from parse_korba_xml(payload)


RICH_PARSERS: dict[Parser, Callable[[Iterable[str]], Iterator[RichRecord]]] = {
    parse_tab: parse_tab_rich,
    parse_nkjp: parse_nkjp_rich,
    parse_metamorphosis: parse_metamorphosis_rich,
    parse_korba: parse_korba_rich,
}


@dataclass(frozen=True, slots=True)
class SourceInput:
    """One file, byte range, or zip member slice for a worker."""

    source: SourceFlag
    parser: Parser
    path: Path
    span: tuple[int, int] | None = None
    members: tuple[str, ...] | None = None

    def parse_with[T](
        self,
        parser: Callable[[Iterable[str]], Iterator[T]],
    ) -> Iterator[T]:
        """Read the input through ``parser``."""
        try:
            yield from parser(lines(self.path, self.span))
        except (IndexError, KeyError, ValueError) as exc:
            where = f"{self.path} (bytes {self.span})"
            msg = f"Malformed input in {where}: {exc!r}"
            raise ValueError(msg) from exc

    def _iter_korba_zip(self) -> Iterator[RichRecord]:
        assert self.members is not None  # noqa: S101
        with zipfile.ZipFile(self.path) as archive:
            for member in self.members:
                try:
                    yield from parse_korba_xml(archive.read(member))
                except (ET.ParseError, KeyError, ValueError) as exc:
                    where = f"{self.path}:{member}"
                    msg = f"Malformed input in {where}: {exc!r}"
                    raise ValueError(msg) from exc

    def records(self) -> Iterator[Record]:
        """Read and parse the input."""
        if self.members is not None:
            for form, lemmas, _, _ in self._iter_korba_zip():
                yield form, lemmas
            return
        yield from self.parse_with(self.parser)

    def rich_records(self) -> Iterator[RichRecord]:
        """Read and parse with ``InflectionMeta`` flags and raw tag."""
        if self.members is not None:
            return self._iter_korba_zip()
        parser = RICH_PARSERS.get(self.parser)
        if parser is not None:
            return self.parse_with(parser)
        return self.parse_with(plain_as_rich(self.parser))


def split_input(
    source: SourceFlag,
    parser: Parser,
    packed: Path,
    chunks: int,
) -> list[SourceInput]:
    """Prefer an unpacked copy, which can be read in byte ranges."""
    plain = packed.with_suffix("")
    if plain.is_file():
        start = find_tab_data_offset(plain) if parser is parse_tab else 0
        return [
            SourceInput(source, parser, plain, span)
            for span in split_byte_ranges(plain, start, chunks)
        ]
    if packed.is_file():
        return [SourceInput(source, parser, packed)]
    msg = f"Neither {plain} nor {packed} exists"
    raise FileNotFoundError(msg)


def split_zip_members(
    source: SourceFlag,
    parser: Parser,
    archive_path: Path,
    chunks: int,
) -> list[SourceInput]:
    """Split KORBA morphosyntax XML members into round-robin chunks."""
    if not archive_path.is_file():
        msg = f"Archive {archive_path} does not exist"
        raise FileNotFoundError(msg)
    with zipfile.ZipFile(archive_path) as archive:
        members = sorted(
            name
            for name in archive.namelist()
            if name.endswith(KORBA_MORPH_SUFFIX)
        )
    if not members:
        msg = f"No {KORBA_MORPH_SUFFIX} files found in {archive_path}"
        raise ValueError(msg)
    bucket_count = max(1, min(chunks, len(members)))
    # Round-robin distributes large and small XML files evenly.
    buckets = [tuple(members[i::bucket_count]) for i in range(bucket_count)]
    return [
        SourceInput(source, parser, archive_path, members=bucket)
        for bucket in buckets
    ]


def find_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    sources: tuple[SourceFlag, ...],
) -> list[SourceInput]:
    """List the inputs of ``sources``, as named by their manifests."""
    plan: dict[SourceFlag, tuple[Parser, str, int]] = {
        SourceFlag.MORPHYNET: (parse_morphynet, ".tsv", 0),
        SourceFlag.UNISEGMENTS_METAMORPHOSIS: (
            parse_metamorphosis,
            ".useg",
            0,
        ),
        SourceFlag.SGJP: (parse_tab, ".tab.gz", max(1, workers // 2)),
        SourceFlag.POLIMORF: (parse_tab, ".tab.gz", max(1, workers // 2)),
        SourceFlag.NKJP1M: (parse_nkjp, ".jsonl.gz", max(1, workers // 4)),
        SourceFlag.KORBA: (parse_korba, ".zip", max(1, workers)),
    }
    inputs: list[SourceInput] = []
    for source in sources:
        parser, suffix, chunks = plan[source]
        manifest = find_manifest(sources_dir, source.source_id)
        for path in declared_files(manifest, downloads_dir, suffix):
            if suffix == ".zip":
                inputs += split_zip_members(source, parser, path, chunks)
            elif chunks:
                inputs += split_input(source, parser, path, chunks)
            else:
                inputs.append(SourceInput(source, parser, path))
    return inputs


class SourceInputReader(Reader):
    """Reader backed by a ``SourceInput`` slice for parallel sources."""

    source_flag: ClassVar[SourceFlag]
    chunk_divisor: ClassVar[int] = 0

    def __init__(self, source_input: SourceInput) -> None:
        """Bind the ``SourceInput`` slice to read."""
        super().__init__((source_input.path,))
        self.source_input = source_input

    @classmethod
    @abstractmethod
    def input_parser(cls) -> Parser:
        """Return the ``Parser`` used for this source."""

    @classmethod
    @override
    def from_manifest(
        cls,
        manifest: SourceManifest,
        downloads_dir: Path,
        workers: int = 1,
    ) -> list[Self]:
        """Split ``manifest`` inputs into ``SourceInput`` slices."""
        chunks = (
            max(1, workers // cls.chunk_divisor) if cls.chunk_divisor else 0
        )
        parser = cls.input_parser()
        slices: list[SourceInput] = []
        for path in declared_files(manifest, downloads_dir, cls.file_suffix):
            if cls.file_suffix == ".zip":
                slices += split_zip_members(
                    cls.source_flag, parser, path, chunks
                )
            elif chunks:
                slices += split_input(cls.source_flag, parser, path, chunks)
            else:
                slices.append(SourceInput(cls.source_flag, parser, path))
        return [cls(item) for item in slices]


class MorphyNetReader(SourceInputReader):
    """Reader for Polish derivational MorphyNet."""

    source_id = "morphynet"
    source_flag = SourceFlag.MORPHYNET
    file_suffix = ".tsv"

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_morphynet``."""
        return parse_morphynet

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read base and derived entries from MorphyNet TSV rows."""
        for line in lines_iter:
            base, word, base_pos, word_pos, affix, affix_type = line.split(
                "\t"
            )
            yield Entry(base, base, base_pos)
            yield Entry(
                word,
                word,
                word_pos,
                affix=f"{affix}:{affix_type}",
                links=((word, base, "derivation"),),
                base_pos=base_pos,
            )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield MorphyNet entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)


class UnisegmentsMetamorphosisReader(SourceInputReader):
    """Reader for UniSegments ``pol-Metamorphosis``."""

    source_id = "unisegments_metamorphosis"
    source_flag = SourceFlag.UNISEGMENTS_METAMORPHOSIS
    file_suffix = ".useg"

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_metamorphosis``."""
        return parse_metamorphosis

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read segmented entries from UniSegments pol-Metamorphosis."""
        for line in lines_iter:
            form, lemmas, upos, segmentation, *_ = line.split("\t")
            group = tuple(lemmas.split("|"))
            tags = unisegments_pos(upos, len(group))
            for i, lemma in enumerate(group):
                yield Entry(
                    form,
                    lemma,
                    tags[i],
                    segmentation=segmentation.replace(" ", ""),
                    inflection=(group, int(InflectionMeta.HAS_NON_BREV), "")
                    if i == 0
                    else None,
                )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield UniSegments entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)


class TabReader(SourceInputReader):
    """Shared base for Morfeusz ``.tab`` / ``.tab.gz`` dictionaries."""

    file_suffix = ".tab.gz"
    chunk_divisor = 2

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_tab``."""
        return parse_tab

    @staticmethod
    def parse_entry(parts: list[str]) -> Entry:
        """Normalize a single native Morfeusz data row."""
        form, lemma, tag, names, quals = (
            *(part.strip() for part in parts),
            "",
            "",
            "",
        )[:5]
        base, _, homonym = lemma.partition(":")
        return Entry(
            form,
            base,
            tag,
            "" if names == COMMON_NAME else names,
            quals.replace(",", "|"),
            inflection=((parts[1].split(":", 1)[0],), tab_meta(parts), tag),
            homonym=homonym,
        )

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read entries from a Morfeusz tab dictionary."""
        yield from map(TabReader.parse_entry, iter_tab_rows(lines_iter))

    @override
    def read(self) -> Iterator[Entry]:
        """Yield Morfeusz entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)


class SgjpReader(TabReader):
    """Reader for the SGJP inflectional dictionary."""

    source_id = "sgjp"
    source_flag = SourceFlag.SGJP


class PolimorfReader(TabReader):
    """Reader for the PoliMorf inflectional dictionary."""

    source_id = "polimorf"
    source_flag = SourceFlag.POLIMORF


class Nkjp1mReader(SourceInputReader):
    """Reader for the NKJP1M manually annotated corpus."""

    source_id = "nkjp1m"
    source_flag = SourceFlag.NKJP1M
    file_suffix = ".jsonl.gz"
    chunk_divisor = 4

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_nkjp``."""
        return parse_nkjp

    @staticmethod
    def parse_entry(
        form: str, lemma: str, tag: str, rich_tag: str | None
    ) -> Entry:
        """Normalize one token and its optional rich annotation."""
        base, _, homonym = lemma.partition(":")
        meta = tag_pos_meta(rich_tag) if rich_tag is not None else 0
        return Entry(
            form,
            base,
            tag,
            token=True,
            inflection=((base,), meta, tag if rich_tag is None else rich_tag),
            homonym=homonym,
        )

    @staticmethod
    def parse_entries(lines_iter: Iterable[str]) -> Iterator[Entry]:
        """Read token entries from NKJP1M JSON lines."""
        for line in lines_iter:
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
                yield Nkjp1mReader.parse_entry(
                    form,
                    lemma,
                    tag,
                    rich_tag if rich_tags is not None else None,
                )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield NKJP1M entries from ``self.source_input``."""
        return self.source_input.parse_with(self.parse_entries)


class KorbaReader(SourceInputReader):
    """Reader for the KORBA Baroque Polish TEI corpus."""

    source_id = "korba"
    source_flag = SourceFlag.KORBA
    file_suffix = ".zip"
    chunk_divisor = 1

    @classmethod
    @override
    def input_parser(cls) -> Parser:
        """Return ``parse_korba``."""
        return parse_korba

    @override
    def read(self) -> Iterator[Entry]:
        """Yield KORBA TEI entries from the assigned zip members."""
        with zipfile.ZipFile(self.source_input.path) as archive:
            for member in self.source_input.members or ():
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
