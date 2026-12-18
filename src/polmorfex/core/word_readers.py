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
    _iter_tab_rows,
    _tab_meta,
    _tag_pos_meta,
    declared_files,
    find_inputs,
    parse_korba,
    parse_korba_xml,
    parse_metamorphosis,
    parse_morphynet,
    parse_nkjp,
    parse_tab,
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

_UPOS = {
    "NOUN": "N",
    "PROPN": "N",
    "ADJ": "J",
    "ADV": "R",
    "VERB": "V",
    "AUX": "V",
}
_COMMON_NAME = "nazwa_pospolita"
_WFN_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"
_WFN_PARENT = 4  # column of the node a word derives from


def _tab(lines: Iterable[str]) -> Iterator[Entry]:
    for parts in _iter_tab_rows(lines):
        form, lemma, tag, names, qualifiers = (
            *(part.strip() for part in parts),
            "",
            "",
            "",
        )[:5]
        yield Entry(
            form,
            lemma.split(":", 1)[0],
            tag,
            "" if names == _COMMON_NAME else names,
            qualifiers.replace(",", "|"),
            inflection=((parts[1].split(":", 1)[0],), _tab_meta(parts), tag),
        )


def _nkjp(lines: Iterable[str]) -> Iterator[Entry]:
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
            meta = _tag_pos_meta(rich_tag) if rich_tags is not None else 0
            yield Entry(
                form,
                base,
                tag,
                token=True,
                inflection=((base,), meta, rich_tag),
            )


def _morphynet(lines: Iterable[str]) -> Iterator[Entry]:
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


def _metamorphosis(lines: Iterable[str]) -> Iterator[Entry]:
    for line in lines:
        form, lemmas, upos, segmentation, *_ = line.split("\t")
        group = tuple(lemmas.split("|"))
        for i, lemma in enumerate(group):
            yield Entry(
                form,
                lemma,
                _UPOS.get(upos, ""),
                segmentation=segmentation.replace(" ", ""),
                inflection=(group, int(InflectionMeta.HAS_NON_BREV), "")
                if i == 0
                else None,
            )


_PARSERS: dict[
    Callable[..., object], Callable[[Iterable[str]], Iterator[Entry]]
] = {
    parse_tab: _tab,
    parse_nkjp: _nkjp,
    parse_morphynet: _morphynet,
    parse_metamorphosis: _metamorphosis,
}


def _read_source(source: SourceInput) -> Iterator[Entry]:
    if source.parser is not parse_korba:
        return source.parse_with(_PARSERS[source.parser])
    return _korba(source.path, source.members or ())


def _korba(path: Path, members: tuple[str, ...]) -> Iterator[Entry]:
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


def _wfn(path: Path) -> Iterator[Entry]:
    with zipfile.ZipFile(path) as archive, archive.open(_WFN_MEMBER) as raw:
        rows = [
            line.rstrip("\r\n").split("\t")
            for line in io.TextIOWrapper(raw, encoding="utf-8")
        ]
    # A row names its parent by the node number of the first column.
    words = {row[0]: row[1] for row in rows if len(row) > 1}
    for row in rows:
        if row == [""]:
            continue
        if len(row) != _WFN_PARENT + 1:
            msg = f"Malformed row in {path}"
            raise ValueError(msg)
        parent_id = row[_WFN_PARENT]
        links = (
            ((row[1], words[parent_id], "derivation"),) if parent_id else ()
        )
        yield Entry(row[1], links=links)


def _vulgarisms(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for line in _text_lines(paths[0]):
        yield Entry(line.strip(), qualifiers="wulg.")


def _ccpl(paths: tuple[Path, ...]) -> Iterator[Entry]:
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
                yield from _ccl_document(archive.read(member))


def _ccl_document(xml: bytes) -> Iterator[Entry]:
    try:
        # Archive integrity is verified by SHA-256.
        root = ET.fromstring(xml)  # noqa: S314
    except ET.ParseError:
        # A few hand-edited documents are broken: keep their words.
        for orth in re.findall(r"<orth>([^<]*)</orth>", xml.decode()):
            yield Entry(html.unescape(orth), token=True)
    else:
        yield from map(_ccl_token, root.iter("tok"))


def _ccl_token(token: ET.Element) -> Entry:
    lex = token.find("lex[@disamb='1']")
    lex = token.find("lex") if lex is None else lex
    lemma = "" if lex is None else lex.findtext("base", "")
    tag = "" if lex is None else lex.findtext("ctag", "")
    return Entry(token.findtext("orth", ""), lemma, tag, token=True)


# Affixes and signs are not words.
_KAIKKI_SKIPPED = frozenset(
    {"suffix", "prefix", "interfix", "punct", "symbol", "character"}
)
_KAIKKI_POS = {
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
_KAIKKI_QUALIFIERS = {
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
_KAIKKI_NOT_FORMS = frozenset(
    {"table-tags", "inflection-template", "class", "romanization"}
)
_KAIKKI_WORD_LISTS = ("derived", "related", "synonyms", "antonyms")
_PL_LISTS = ("related", "synonyms", "antonyms", "hypernyms", "hyponyms")
# Word lists naming a relation, and whether the listed word is the
# first of the pair.
_KAIKKI_LISTS = {
    "related": ("family", False),
    "synonyms": ("synonym", False),
    "antonyms": ("antonym", False),
    "hypernyms": ("hypernym", False),
    "hyponyms": ("hypernym", True),
    "derived": ("derivation", True),
    "alt_of": ("variant", False),
}
_KAIKKI_INFLECTION = frozenset({"declension", "conjugation", "inflection"})
# Etymology templates naming the Polish base and formants of a word.
_KAIKKI_AFFIXED = frozenset({"af", "affix", "surf"})
_KAIKKI_BORROWED = frozenset({"bor", "bor+", "lbor", "ubor", "slbor"})


def _single_word(text: str) -> str:
    """Return ``text`` if it is one word, else nothing."""
    parts = text.split()
    return parts[0] if len(parts) == 1 else ""


def _qualifiers(tags: Iterable[str]) -> str:
    """Join the known labels; Polish abbreviations stay as they are."""
    found = {
        _KAIKKI_QUALIFIERS.get(tag, tag if tag.endswith(".") else "")
        for tag in tags
    }
    return _joined(found)


def _affix_kind(part: str) -> str:
    if part.startswith("-"):
        return "interfix" if part.endswith("-") else "suffix"
    return "prefix" if part.endswith("-") else ""


def _etymology(templates: list[dict[str, Any]]) -> tuple[str, str, str]:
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
        if name in _KAIKKI_BORROWED:
            # ``{bor|pl|de|Fahrt}`` or ``{ety|pl|:bor|de:Fahrt}``.
            code = rest[0].partition(":")[0] if rest else ""
            origins.add(code)
        elif name in _KAIKKI_AFFIXED:
            parts = [part.partition("<")[0] for part in rest]
            kinds = [(part, _affix_kind(part)) for part in parts if part]
            if not any(kind for _, kind in kinds):
                continue
            # A lone affix names no base.
            if len(kinds) > 1:
                formations.add("+".join(part for part, _ in kinds))
            affixes.update(
                f"{part.strip('-')}:{kind}" for part, kind in kinds if kind
            )
    return _joined(formations), _joined(affixes), _joined(origins)


def _joined(values: set[str]) -> str:
    return "|".join(sorted(values - {""}))


def _kaikki(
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
            yield from _kaikki_entry(json.loads(line), form_source, lists)


def _kaikki_links(
    data: dict[str, Any], headword: str, lists: tuple[str, ...]
) -> tuple[tuple[str, str, str], ...]:
    links = []
    # The English edition also lists words under each sense.
    for holder in (data, *data.get("senses", [])):
        for name in lists:
            relation, listed_first = _KAIKKI_LISTS[name]
            for item in holder.get(name, []):
                if word := _single_word(item.get("word", "")):
                    pair = (
                        (word, headword) if listed_first else (headword, word)
                    )
                    links.append((*pair, relation))
    return tuple(links)


def _kaikki_entry(
    data: dict[str, Any], form_source: str | None, lists: tuple[str, ...]
) -> Iterator[Entry]:
    headword = _single_word(data["word"])
    if not headword or data.get("pos") in _KAIKKI_SKIPPED:
        return
    pos = _KAIKKI_POS.get(data.get("pos", ""), "")
    senses = data.get("senses", [])
    lemma = headword
    # An entry that only describes a form belongs to another lemma.
    if senses and all(sense.get("form_of") for sense in senses):
        lemma = _single_word(senses[0]["form_of"][0].get("word", ""))
    tags = list(data.get("tags", [])) + list(data.get("raw_tags", []))
    for sense in senses:
        tags += sense.get("tags", []) + sense.get("raw_tags", [])
    formation, affix, origin = _etymology(data.get("etymology_templates", []))
    yield Entry(
        headword,
        lemma,
        pos,
        qualifiers=_qualifiers(tags),
        affix=affix,
        formation=formation,
        origin=origin,
        links=_kaikki_links(data, headword, lists),
    )
    for form in data.get("forms", []):
        labels = form.get("tags", [])
        word = _single_word(form.get("form", ""))
        if not word or _KAIKKI_NOT_FORMS.intersection(labels):
            continue
        # The English edition also lists derivatives among the forms,
        # outside its inflection tables.
        inflected = form.get("source", form_source) in _KAIKKI_INFLECTION
        inflected |= bool({"comparative", "superlative"}.intersection(labels))
        yield Entry(
            word,
            headword if inflected else "",
            pos if inflected else "",
            qualifiers=_qualifiers(labels + form.get("raw_tags", [])),
        )
    for name in _KAIKKI_WORD_LISTS:
        for item in data.get(name, []):
            if word := _single_word(item.get("word", "")):
                yield Entry(word)


_PLWN_DC_TYPE = "{https://globalwordnet.github.io/schemas/dc/}type"
_PLWN_POS = {"n": "N", "v": "V", "a": "J", "r": "R"}
# Artificial all-caps roots of the plWordNet taxonomy, not Polish words.
_PLWN_SKIP = frozenset({"CZASOWNIK", "GERUNDIUM"})
# Sense relations mapped to Stage 02 relation names; symmetric
# ``derivation`` and aspect pairs belong to ``family``.
_PLWN_SENSE_RELATIONS = {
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
_PLWN_OTHER_FAMILY = frozenset({"plwn:3425", "plwn:3426", "plwn:3587"})
_PLWN_HYPERNYM = frozenset({"hypernym", "instance_hypernym"})


def _plwn_sense_relation(elem: ET.Element) -> str:
    rel_type = elem.attrib.get("relType", "")
    if relation := _PLWN_SENSE_RELATIONS.get(rel_type):
        return relation
    if (
        rel_type == "other"
        and elem.attrib.get(_PLWN_DC_TYPE) in _PLWN_OTHER_FAMILY
    ):
        return "family"
    return ""


def _plwn_links(
    sense_word: dict[str, str],
    sense_rels: list[tuple[str, str, str]],
    synset_words: dict[str, list[str]],
    hypernyms: list[tuple[str, str]],
) -> Iterator[Entry]:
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


def _plwordnet(paths: tuple[Path, ...]) -> Iterator[Entry]:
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
                    _single_word(lemma.attrib["writtenForm"])
                    if lemma is not None
                    else ""
                )
                if word and word not in _PLWN_SKIP and lemma is not None:
                    pos = _PLWN_POS.get(lemma.attrib["partOfSpeech"], "")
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
                            if kind := _plwn_sense_relation(rel):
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
                        if rel.attrib.get("relType") in _PLWN_HYPERNYM
                    )
                elem.clear()
    yield from _plwn_links(sense_word, sense_rels, synset_words, hypernyms)


def _cells(path: Path) -> Iterator[list[str]]:
    """Yield the rows of a TSV under its header."""
    lines = _text_lines(path)
    next(lines)
    for line in lines:
        yield line.rstrip("\n").split("\t")


def _variants(cell: str, separators: str = "/,") -> Iterator[str]:
    """Split a cell listing spellings; leave out remarks and phrases."""
    for variant in re.split(f"[{separators}]", re.sub(r"\(.*?\)", "", cell)):
        if word := _single_word(variant.strip(" ?")):
            yield word


def _zabawa(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for row in _cells(paths[0]):
        for word in _variants(row[0]):
            yield Entry(word, word, origin="en")


def _it_borrowings(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for _, polonized, equivalent in _cells(paths[0]):
        equivalents = list(_variants(equivalent))
        for word in _variants(polonized):
            links = tuple((word, other, "synonym") for other in equivalents)
            yield Entry(word, word, origin="en", links=links)
        # The Polish equivalents are words too, but not borrowings.
        for word in equivalents:
            yield Entry(word)


def _affix_examples(kind: str, paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the example words of a Wiktionary affix list."""
    lines = _text_lines(paths[0])
    header = next(lines).rstrip("\n").split("\t")
    examples = header.index("examples")
    for line in lines:
        cells = line.rstrip("\n").split("\t")
        for word in cells[examples].split(","):
            if word != "-" and _single_word(word):
                yield Entry(_single_word(word), affix=f"{cells[0]}:{kind}")


def _json_values(path: Path) -> Iterator[Any]:
    """Yield the JSON values of a file, on one line or many each."""
    text = path.read_text(encoding="utf-8").strip()
    decoder = json.JSONDecoder()
    position = 0
    while position < len(text):
        value, position = decoder.raw_decode(text, position)
        yield value
        while position < len(text) and text[position].isspace():
            position += 1


def _slang_dictionary(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the headwords; definitions and examples describe them."""
    for entry in _json_values(paths[0]):
        yield from _slang_headword(entry["headword"])


def _slang_headword(headword: str) -> Iterator[Entry]:
    for word in _variants(headword, "/"):
        # ``w/e`` splits into letters; a hyphen starts a suffix.
        if len(word) > 1 and not word.startswith("-"):
            yield Entry(word, word, qualifiers="slang")


# ``Pochodzenie ...`` tags of the UW observatory.
_UW_ORIGINS = {
    "angielskie": "en",
    "francuskie": "fr",
    "japońskie": "ja",
    "niemieckie": "de",
    "włoskie": "it",
    "rosyjskie": "ru",
    "łacińskie": "la",
}


# Fields of the observatory naming other words, and their relation.
_UW_LINKS = {"Odsyłacze": "see_also", "Warianty": "variant"}
_CROSS_REFERENCE = re.compile(r"\b(?:por|zob)\.(?: też)?")


def _uw_links(
    entry: dict[str, Any], word: str
) -> Iterator[tuple[str, str, str]]:
    senses = entry.get("senses", [])
    for holder in (entry, *senses):
        for field in holder.get("fields", []):
            if relation := _UW_LINKS.get(field["label"]):
                text = _CROSS_REFERENCE.sub(" ", field["text"])
                for other in _variants(text, ",;"):
                    yield word, other, relation


def _uw(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the one-word headwords of new words."""
    for entry in _json_values(paths[0]):
        word = _single_word(entry["headword"])
        if not word:
            continue
        origins = {
            _UW_ORIGINS.get(tag["label"].removeprefix("Pochodzenie "), "")
            for tag in entry["tags"]
        }
        yield Entry(
            word,
            word,
            qualifiers="neol.",
            origin=_joined(origins),
            links=tuple(_uw_links(entry, word)),
        )


# Links, mentions and censored words are not running text.
_NOT_TEXT = re.compile(r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*")
_TOKEN = re.compile(r"\w+(?:[-'\u2019]\w+)*")


def _tokens(text: str) -> Iterator[Entry]:
    """Split running text into counted words."""
    for token in _TOKEN.findall(_NOT_TEXT.sub(" ", text)):
        # An underscore is left by account names and hashtags.
        if "_" not in token:
            yield Entry(token, token=True)


def _ojikm_corpus(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for unit in _json_values(paths[0]):
        yield from _tokens(unit["context"])


def _dog_names(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for name, gloss, kind, affix in _cells(paths[0]):
        if word := _single_word(name):
            suffix = f"{affix.removeprefix('-')}:suffix" if affix else ""
            # The gloss of a suffixed name is the word it was made from.
            base = _single_word(gloss) if kind.startswith("sufiksacja") else ""
            links = ((word, base, "derivation"),) if base else ()
            yield Entry(
                word, word, qualifiers="slang", affix=suffix, links=links
            )


def _wordpress_page(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for page in _json_values(paths[0]):
        body = page["content"]["rendered"]
        # Inline tags may split a word; the rest separate words.
        body = re.sub(r"</?(?:a|em|i|span|strong)\b[^>]*>", "", body)
        yield from _tokens(html.unescape(re.sub(r"<[^>]+>", " ", body)))


# The first line of the dictionary: a headword and its definition.
_MTG_ENTRY = re.compile(r"^\S+ (?:\(wym[^)]*\) )?\u2018", re.MULTILINE)
# Etymons ``<ang. ...>`` and pronunciations ``(wym. ...)``.
_MTG_METADATA = re.compile(r"<[^<>]*>|\(wym\.[^()]*\)")


def _mtg_thesis(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the dictionary part of the thesis, without its metadata."""
    text = paths[0].read_text(encoding="utf-8")
    entry = _MTG_ENTRY.search(text)
    if entry is None:
        msg = f"No dictionary entry found in {paths[0]}"
        raise ValueError(msg)
    yield from _tokens(_MTG_METADATA.sub(" ", text[entry.start() :]))


def _ban_pl(paths: tuple[Path, ...]) -> Iterator[Entry]:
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
            yield from _tokens(row["Text"])


def _sentences(paths: tuple[Path, ...]) -> Iterator[Entry]:
    for path in paths:
        for row in _json_values(path):
            yield from _tokens(row["sentence"])


def _youth_slang(paths: tuple[Path, ...]) -> Iterator[Entry]:
    """Read the slang headword and the running text of each row."""
    for path in paths:
        table = pq.read_table(path, columns=["słowo slangowe", "tekst"])
        for row in table.to_pylist():
            yield from _slang_headword(row["słowo slangowe"] or "")
            yield from _tokens(row["tekst"] or "")


def _text_lines(path: Path) -> Iterator[str]:
    with path.open(encoding="utf-8") as handle:
        yield from handle


# Sources read only for the word list: the manifest files to read and
# their reader. A source without a manifest is left out.
_OTHER_SOURCES: dict[
    str, tuple[tuple[str, ...], Callable[[tuple[Path, ...]], Iterator[Entry]]]
] = {
    "kaikki_plwiktionary": (
        ("plwiktionary-pl.jsonl.gz",),
        partial(
            _kaikki,
            form_source="declension",
            lists=_PL_LISTS,
        ),
    ),
    "kaikki_enwiktionary": (
        ("enwiktionary-pl.jsonl.gz",),
        partial(_kaikki, lists=(*_PL_LISTS, "derived", "alt_of")),
    ),
    "plwordnet": (
        ("plwordnet-5.0-wn-lmf-1.4.1-2026-10-28.xml.gz",),
        _plwordnet,
    ),
    "zabawa_english_loans": (("loans.tsv",), _zabawa),
    "it_english_borrowings": (("borrowings.tsv",), _it_borrowings),
    "wiktionary_prefixes": (
        ("prefixes.tsv",),
        partial(_affix_examples, "prefix"),
    ),
    "wiktionary_suffixes": (
        ("suffixes.tsv",),
        partial(_affix_examples, "suffix"),
    ),
    "ojikm_slownik": (("entries.jsonl",), _slang_dictionary),
    "slangu_pl": (("entries.jsonl",), _slang_dictionary),
    "obserwatorium_uw": (("entries.jsonl",), _uw),
    "ojikm_korpus": (("units.jsonl",), _ojikm_corpus),
    "klauze_dog_names": (("names.tsv",), _dog_names),
    "psychatog_mtg_slang": (("page.json",), _wordpress_page),
    "mtg_sociolect_wojcik": (("slownik.txt",), _mtg_thesis),
    "ban_pl": (("BAN-PL_2.zip",), _ban_pl),
    "8tags": (
        ("train.jsonl", "validation.jsonl", "test.jsonl"),
        _sentences,
    ),
    "polish_youth_slang_classification": (
        ("train.parquet", "validation.parquet", "test.parquet"),
        _youth_slang,
    ),
    "ban_pl_vulgarisms": (("polish_vulgarisms.txt",), _vulgarisms),
    # The newer release first.
    "ccpl": (("CCPL_rev_2.zip", "ccpl-3.05.zip"), _ccpl),
}


def _other_inputs(
    sources_dir: Path, downloads_dir: Path
) -> Iterator[tuple[str, Reader]]:
    for source_id, (names, reader) in _OTHER_SOURCES.items():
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
    inputs = list(_other_inputs(sources_dir, downloads_dir))
    inputs += [
        (source.source.source_id, partial(_read_source, source))
        for source in find_inputs(
            sources_dir, downloads_dir, workers, LEMMA_SOURCES
        )
    ]
    wfn = SourceFlag.POLISH_WFN.source_id
    manifest = find_manifest(sources_dir, wfn)
    (path,) = declared_files(manifest, downloads_dir, ".zip")
    inputs.append((wfn, partial(_wfn, path)))
    return inputs
