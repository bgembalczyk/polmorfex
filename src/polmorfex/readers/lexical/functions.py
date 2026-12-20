"""Helper functions shared by the lexical source readers."""

import html
import re
import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING, Any

from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.readers.base import (
    Entry,
    joined,
    single_word,
    variants,
)
from polmorfex.readers.lexical.constants import (
    CROSS_REFERENCE,
    KAIKKI_AFFIXED,
    KAIKKI_BORROWED,
    KAIKKI_INFLECTION,
    KAIKKI_LISTS,
    KAIKKI_NOT_FORMS,
    KAIKKI_POS,
    KAIKKI_QUALIFIERS,
    KAIKKI_SKIPPED,
    KAIKKI_WORD_LISTS,
    PLWN_DC_TYPE,
    PLWN_OTHER_FAMILY,
    PLWN_SENSE_RELATIONS,
    UW_LINKS,
    UW_ORIGINS,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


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
