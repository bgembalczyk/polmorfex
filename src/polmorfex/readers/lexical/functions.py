"""Reader classes and parsers for ``data/sources/lexical/`` sources."""

import gzip
import html
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from abc import abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Self, override

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers.base import (
    Entry,
    InflectionMeta,
    Parser,
    Reader,
    SlangDictionaryReader,
    cells,
    declared_files,
    iter_tab_rows,
    joined,
    json_values,
    single_word,
    tab_meta,
    tag_pos_meta,
    text_lines,
    variants,
)
from polmorfex.readers.lexical.constants import (
    COMMON_NAME,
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
    PL_LISTS,
    PLWN_DC_TYPE,
    PLWN_HYPERNYM,
    PLWN_OTHER_FAMILY,
    PLWN_POS,
    PLWN_SENSE_RELATIONS,
    PLWN_SKIP,
    UW_LINKS,
    UW_ORIGINS,
    WFN_MEMBER,
    WFN_PARENT,
)
from polmorfex.readers.lexical.parsers import (
    parse_korba,
    parse_korba_xml,
    parse_metamorphosis,
    parse_morphynet,
    parse_nkjp,
    parse_tab,
    unisegments_pos,
)
from polmorfex.readers.lexical.source_input import (
    SourceInput,
    split_input,
    split_zip_members,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from polmorfex.sources import SourceManifest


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
