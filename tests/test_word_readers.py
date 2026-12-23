"""Tests for the readers of sources used only by the word list."""

import gzip
import json
import shutil
import zipfile
from collections import Counter, defaultdict
from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.core.io import load_yaml
from polmorfex.pipeline.normalized_words import normalize_words
from polmorfex.pipeline.parsed_parquet import write_parquet
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.relations.functions import (
    entry_relations,
    record_batch_relations,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource, extract_words
from polmorfex.pipeline.words.functions import record_batch
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import Analysis, Feature
from polmorfex.source_modules.obserwatorium_uw.adapter import uw
from polmorfex.source_modules.polish_wfn.reader import PolishWfnReader
from tests.test_helpers import get_reader, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.types import Counts, Detail, Facts, Key
    from polmorfex.readers.base import Reader


def assert_staged(reader: Reader, tmp_path: Path) -> list[Entry]:
    """Check that the staged reader gives the same entries."""
    expected = list(reader.read())
    sources = tmp_path / "staged_sources"
    directory = sources / "lexical" / reader.source_id
    directory.mkdir(parents=True)
    files = [path.name for path in reader.paths]
    for path in reader.paths:
        shutil.copyfile(path, directory / path.name)
    password = tmp_path / "password.txt"
    if password.exists():
        shutil.copyfile(password, directory / password.name)
    write_manifest(directory, files, "git")
    raw = tmp_path / "raw"
    native = tmp_path / "native"
    export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=raw,
            workers=1,
            source_ids=frozenset({reader.source_id}),
        )
    )
    export_source_words(
        SourceWordsOptions(sources_dir=sources, raw_dir=raw, output_dir=native)
    )
    summary = load_yaml((native / "SUMMARY.yaml").read_text("utf-8"))
    extracted = tmp_path / "extracted"
    extracted.mkdir()
    words = extract_words(
        RawSource(
            native, reader.source_id, summary["tables"][reader.source_id]
        ),
        extracted,
    )
    actual = list(normalize_words(reader.source_id, words))
    # The legacy readers know only the flat fields, and no row that is
    # neither a word nor a link (an affix, a synset, a sense relation).
    flat = Entry._fields.index("homonym") + 1
    kept = [entry for entry in expected if entry.form or entry.links]
    assert [
        entry[:flat] for entry, _ in actual if entry.form or entry.links
    ] == [entry[:flat] for entry in kept]
    assert all(row["source_table"] for _, row in actual)
    rich = (Entry._field_defaults[name] for name in Entry._fields[flat:])
    tail = tuple(rich)
    return [Entry._make((*entry[:flat], *tail)) for entry in kept]


def read(source_id: str, tmp_path: Path, *contents: str) -> list[Entry]:
    """Read the entries of ``source_id`` from the given ``contents``."""
    reader_cls = get_reader(source_id)
    paths = []
    for name, content in zip(reader_cls.files, contents, strict=True):
        paths.append(tmp_path / name)
        paths[-1].write_text(content, encoding="utf-8")
    return assert_staged(reader_cls(tuple(paths)), tmp_path)


def test_vulgarisms_are_marked(tmp_path: Path) -> None:
    """Every line of the list is a vulgar form."""
    entries = read("ban_pl_vulgarisms", tmp_path, "chuj\nchuja\n")
    assert entries == [
        Entry("chuj", qualifiers="wulg."),
        Entry("chuja", qualifiers="wulg."),
    ]


def test_ccpl_reads_both_releases_but_not_resource_forks(
    tmp_path: Path,
) -> None:
    """A document of both releases counts twice; macOS forks never."""
    reader = get_reader("ccpl")
    xml = (
        "<chunkList><tok><orth>leci</orth>"
        '<lex disamb="1"><base>lecie\u0107</base><ctag>fin</ctag></lex>'
        "</tok></chunkList>"
    )
    paths = (tmp_path / "new.zip", tmp_path / "old.zip")
    for path in paths:
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(f"{path.stem}/1.ann.xml", xml)
            archive.writestr(f"__MACOSX/{path.stem}/._1.ann.xml", "junk")
    leci = Entry("leci", "lecie\u0107", "fin", token=True)
    assert assert_staged(reader(paths), tmp_path) == [leci, leci]


def test_ccpl_empty_document_gives_no_words(tmp_path: Path) -> None:
    """A document without tokens adds nothing; the other one does."""
    reader = get_reader("ccpl")
    paths = (tmp_path / "new.zip", tmp_path / "old.zip")
    with zipfile.ZipFile(paths[0], "w") as archive:
        archive.writestr("new/1.ann.xml", "<chunkList/>")
    with zipfile.ZipFile(paths[1], "w") as archive:
        archive.writestr(
            "old/1.ann.xml",
            "<chunkList><tok><orth>kot</orth>"
            '<lex disamb="1"><base>kot</base>'
            "<ctag>subst:sg:nom:m2</ctag></lex></tok></chunkList>",
        )
    assert assert_staged(reader(paths), tmp_path) == [
        Entry("kot", "kot", "subst:sg:nom:m2", token=True)
    ]


def test_ccpl_keeps_the_words_of_a_broken_document(tmp_path: Path) -> None:
    """Broken XML without ``<lex>`` defers in 00b."""
    reader = get_reader("ccpl")
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("a/1.ann.xml", "<tok><orth>jest</orth><base>M/base>")
    assert list(reader((path,)).read()) == [Entry("jest", token=True)]


def test_kaikki_skips_what_is_not_a_word(tmp_path: Path) -> None:
    """Table rows, multiword forms, affixes and foreign links drop."""
    entries = [
        {
            "word": "kot",
            "pos": "noun",
            "senses": [{"tags": ["colloquial", "masculine"]}],
            "forms": [
                {"form": "kota"},
                {"form": "kotek", "tags": ["diminutive"]},
                {"form": "no-table-tags", "tags": ["table-tags"]},
                {"form": "bardziej kot"},
            ],
            "related": [{"word": "koci"}, {"word": "kot w butach"}],
            "translations": [{"word": "cat"}],
        },
        {"word": "-ek", "pos": "suffix"},
    ]
    path = tmp_path / "k.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.writelines(f"{json.dumps(entry)}\n" for entry in entries)
    reader = get_reader("kaikki_plwiktionary")
    assert assert_staged(reader((path,)), tmp_path) == [
        Entry(
            "kot",
            "kot",
            "N",
            qualifiers="pot.",
            links=(("kot", "koci", "family"),),
        ),
        Entry("kota", "kot", "N"),
        Entry("kotek", "kot", "N", qualifiers="zdrobn."),
        Entry("koci"),
    ]


def test_english_kaikki_keeps_derivatives_apart(tmp_path: Path) -> None:
    """A diminutive is no inflection; etymology gives the formants.

    Rows with ``etymology_templates.args.4`` are deferred in Stage 00b,
    so this tests the direct reader.
    """
    entry = {
        "word": "słownik",
        "pos": "noun",
        "etymology_templates": [
            {
                "name": "ety",
                "args": {
                    "1": "pl",
                    "2": ":af",
                    "3": "słowo",
                    "4": "-nik<i:1>",
                },
            },
            {"name": "bor", "args": {"1": "pl", "2": "de", "3": "Wort"}},
            {"name": "af", "args": {"1": "sla-pro", "2": "a", "3": "-b"}},
        ],
        "forms": [
            {"form": "słownika", "source": "declension"},
            {"form": "słowniczek", "tags": ["diminutive"]},
        ],
    }
    path = tmp_path / "k.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.write(f"{json.dumps(entry)}\n")
    reader = get_reader("kaikki_enwiktionary")
    flat = Entry._fields.index("homonym") + 1
    assert [entry[:flat] for entry in reader((path,)).read()] == [
        entry[:flat]
        for entry in (
            Entry(
                "słownik",
                "słownik",
                "N",
                affix="nik:suffix",
                formation="słowo+-nik",
                origin="de",
            ),
            Entry("słownika", "słownik", "N"),
            Entry("słowniczek", qualifiers="zdrobn."),
        )
    ]


def test_english_kaikki_links_derivatives_and_variants(
    tmp_path: Path,
) -> None:
    """Word lists of entry and senses name derivation and variants.

    Rows with ``derived``, ``related`` or ``senses.alt_of`` are
    deferred in Stage 00b, so this tests the direct reader.
    """
    entry = {
        "word": "kot",
        "pos": "noun",
        "senses": [{"alt_of": [{"word": "kotek"}]}],
        "derived": [{"word": "kotka"}],
    }
    path = tmp_path / "k.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.write(f"{json.dumps(entry)}\n")
    reader = get_reader("kaikki_enwiktionary")
    entries = list(reader((path,)).read())
    assert [
        (entry.form, entry.lemma, entry.pos, entry.links) for entry in entries
    ] == [
        (
            "kot",
            "kot",
            "N",
            (
                ("kotka", "kot", "derivation"),
                ("kot", "kotek", "variant"),
            ),
        ),
        ("kotka", "", "", ()),
    ]


def test_wfn_links_a_word_to_its_parent(tmp_path: Path) -> None:
    """The fifth column names the node a word derives from."""
    path = tmp_path / "wfn.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "polish-wfn-0.5/polish-wfn.tsv",
            "1\tsłowo\tsłowo\t\t\n2\tsłownik\tsłownik\t\t1\n",
        )
    assert assert_staged(PolishWfnReader((path,)), tmp_path) == [
        Entry("słowo"),
        Entry("słownik", links=(("słownik", "słowo", "derivation"),)),
    ]


def test_loan_variants_are_words_of_their_own(tmp_path: Path) -> None:
    """Phrases, models and token counts are not words."""
    entries = read(
        "zabawa_english_loans",
        tmp_path,
        "loan\tenglish_model\ttokens\n"
        "addon/add-on\taddon\t5\n"
        "auto-surf/auto surf\tautosurf\t3\n",
    )
    assert entries == [
        Entry(word, word, origin="en")
        for word in ("addon", "add-on", "auto-surf")
    ]


def test_it_borrowings_skip_the_english_terms(tmp_path: Path) -> None:
    """Only polonized spellings are marked as borrowed."""
    entries = read(
        "it_english_borrowings",
        tmp_path,
        "english\tpolonized\tpolish_equivalent\n"
        "background\tbegrand, bekgrand?\tt\u0142o/dalszy plan\n",
    )
    assert entries == [
        Entry(
            "begrand",
            "begrand",
            origin="en",
            links=(("begrand", "t\u0142o", "synonym"),),
        ),
        Entry(
            "bekgrand",
            "bekgrand",
            origin="en",
            links=(("bekgrand", "t\u0142o", "synonym"),),
        ),
        Entry("t\u0142o"),
    ]


def test_affix_examples_are_words_and_affixes_are_not(tmp_path: Path) -> None:
    """The listed affix only annotates its example words."""
    entries = read(
        "wiktionary_prefixes",
        tmp_path,
        "prefix\texamples\na\taspo\u0142eczny,atypowy\naktyno\t-\n",
    )
    assert entries == [
        Entry("aspo\u0142eczny", affix="a:prefix"),
        Entry("atypowy", affix="a:prefix"),
    ]


def test_suffix_examples_name_their_suffix(tmp_path: Path) -> None:
    """Rows without examples give nothing."""
    entries = read(
        "wiktionary_suffixes",
        tmp_path,
        "suffix\tkind\texamples\nka\tsuffix\tkotka\nach\tsuffix_form\t-\n",
    )
    assert entries == [Entry("kotka", affix="ka:suffix")]


def test_slang_headwords_split_into_spellings(tmp_path: Path) -> None:
    """Definitions, suffixes and phrases are not words."""
    entries = read(
        "ojikm_slownik",
        tmp_path,
        '{\n "headword": "bejtowa\\u0107/ bejt",\n "definition": "x y"\n}\n'
        '{"headword": "-ara"}\n{"headword": "w/e"}\n'
        '{"headword": "da\\u0107 (komu\\u015b) kolna\\u0105\\u0107"}\n',
    )
    assert entries == [
        Entry(word, word, qualifiers="slang")
        for word in ("bejtowa\u0107", "bejt")
    ]


def test_slangu_reads_headwords_only(tmp_path: Path) -> None:
    """Tags and meaning labels are metadata."""
    entries = read(
        "slangu_pl",
        tmp_path,
        '{"headword": "Baka", "tags": ["Japonia"], "meaning_labels": ["X"]}',
    )
    assert entries == [Entry("Baka", "Baka", qualifiers="slang")]


def test_uw_takes_the_origin_from_tags(tmp_path: Path) -> None:
    """Single-word entries retain their origin in the word list view."""
    entries = read(
        "obserwatorium_uw",
        tmp_path,
        '{"headword": "preper", "tags": [{"label": "Pochodzenie angielskie"}'
        ', {"label": "Derywat prosty"}]}\n'
        '{"headword": "nowy rok, nowy ja", "tags": []}\n',
    )
    assert entries == [
        Entry("preper", "preper", qualifiers="neol.", origin="en")
    ]


def test_uw_links_cross_references_and_variants(tmp_path: Path) -> None:
    """Fields of the entry and of its senses name other words."""
    entries = read(
        "obserwatorium_uw",
        tmp_path,
        '{"headword": "netoholizm", "tags": [{"label": "Jednostka ciągła"}],'
        ' "fields": [{"label": "Odsyłacze", "text":'
        ' "por. netoholik, netoholiczka (w zn. 1)"}], "senses": [{"fields":'
        ' [{"label": "Warianty", "text": "net-oholizm, Net Oholizm"}]}]}\n',
    )
    assert entries == [
        Entry(
            "netoholizm",
            "netoholizm",
            qualifiers="neol.",
            links=(
                ("netoholizm", "netoholik", "see_also"),
                ("netoholizm", "netoholiczka", "see_also"),
                ("netoholizm", "net-oholizm", "variant"),
            ),
        )
    ]


def test_running_text_drops_links_mentions_and_censored_words(
    tmp_path: Path,
) -> None:
    """Emoji and punctuation go too."""
    entries = read(
        "ojikm_korpus",
        tmp_path,
        '{"context": "@ns_bike Ale klei! 😉http://a.fun'
        ' pie*dol, CS:GO e-sport"}',
    )
    assert entries == [
        Entry(word, token=True)
        for word in ("Ale", "klei", "CS", "GO", "e-sport")
    ]


def test_dog_names_carry_their_suffix(tmp_path: Path) -> None:
    """The breed named in the gloss is not a word of the list."""
    entries = read(
        "klauze_dog_names",
        tmp_path,
        "derivative\tgloss\ttype\taffix\nchowek\tchow-chow\tx\t-ek\n"
        "bigielek\tbeagle\tsufiksacja\t-ek\n",
    )
    assert entries == [
        Entry("chowek", "chowek", qualifiers="slang", affix="ek:suffix"),
        Entry(
            "bigielek",
            "bigielek",
            qualifiers="slang",
            affix="ek:suffix",
            links=(("bigielek", "beagle", "derivation"),),
        ),
    ]


def test_wordpress_page_is_read_without_markup(tmp_path: Path) -> None:
    """Inline tags keep a word whole."""
    entries = read(
        "psychatog_mtg_slang",
        tmp_path,
        '{"content": {"rendered":'
        ' "<p>Ag<strong>gro</strong></p><p>deck</p>"}}',
    )
    assert entries == [Entry("Aggro", token=True), Entry("deck", token=True)]


def test_mtg_thesis_skips_front_matter_etymons_and_pronunciation(
    tmp_path: Path,
) -> None:
    """Only the dictionary itself is text."""
    entries = read(
        "mtg_sociolect_wojcik",
        tmp_path,
        "Praca licencjacka\n"
        "art (wym. /\u0251\u02d0t/art) \u2018ilustracja\u2019\n"
        "<ang. art\n\u2018sztuka\u2019>\n",
    )
    assert [entry.form for entry in entries] == ["art", "ilustracja"]


def test_ban_pl_reads_the_text_column(tmp_path: Path) -> None:
    """Labels and reasons are metadata."""
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("BAN-PL.csv", "id,Text,Class\n1,dwa s\u0142owa,1\n")
    (tmp_path / "password.txt").write_text("x\n", encoding="utf-8")
    reader = get_reader("ban_pl")
    assert [
        entry.form for entry in assert_staged(reader((path,)), tmp_path)
    ] == [
        "dwa",
        "s\u0142owa",
    ]


def test_8tags_reads_every_split(tmp_path: Path) -> None:
    """Only the sentences are text."""
    entries = read(
        "8tags",
        tmp_path,
        '{"sentence": "raz", "label": "x"}',
        '{"sentence": "dwa"}',
        '{"sentence": "trzy"}',
    )
    assert [entry.form for entry in entries] == ["raz", "dwa", "trzy"]


def test_youth_slang_reads_headwords_and_text(tmp_path: Path) -> None:
    """Meanings, sources and sentiment are metadata."""
    path = tmp_path / "a.parquet"
    row = {"słowo slangowe": "sus/ SUS", "tekst": "To sus", "źródło": "x"}
    pq.write_table(pa.Table.from_pylist([row]), path)
    reader = get_reader("polish_youth_slang_classification")
    assert assert_staged(reader((path,)), tmp_path) == [
        Entry("sus", "sus", qualifiers="slang"),
        Entry("SUS", "SUS", qualifiers="slang"),
        Entry("To", token=True),
        Entry("sus", token=True),
    ]


def test_plwordnet_reads_lemmas_qualifiers_and_relations(
    tmp_path: Path,
) -> None:
    """Read lemmas, diminutives and relations from WN-LMF XML."""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<LexicalResource xmlns:dc="https://globalwordnet.github.io/schemas/dc/">'
        '<Lexicon id="plwn" language="pl" version="5.0">'
        '<LexicalEntry id="plwn-ent-1">'
        '<Lemma writtenForm="kot" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-1" synset="plwn-syn-1">'
        '<SenseRelation target="plwn-unt-4" relType="derivation"/>'
        '<SenseRelation target="plwn-unt-5" relType="anto_gradable"/>'
        "</Sense>"
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-2">'
        '<Lemma writtenForm="kocur" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-2" synset="plwn-syn-1"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-3">'
        '<Lemma writtenForm="kotek" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-3" synset="plwn-syn-2">'
        '<SenseRelation target="plwn-unt-1" relType="diminutive"/>'
        "</Sense>"
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-4">'
        '<Lemma writtenForm="koci" partOfSpeech="a"/>'
        '<Sense id="plwn-unt-4" synset="plwn-syn-3"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-5">'
        '<Lemma writtenForm="pies" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-5" synset="plwn-syn-4"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-6">'
        '<Lemma writtenForm="ssak" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-6" synset="plwn-syn-5"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-7">'
        '<Lemma writtenForm="CZASOWNIK" partOfSpeech="v"/>'
        '<Sense id="plwn-unt-7" synset="plwn-syn-6"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-8">'
        '<Lemma writtenForm="kot\u00a0domowy" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-8" synset="plwn-syn-1"/>'
        "</LexicalEntry>"
        '<Synset id="plwn-syn-1" ili="" partOfSpeech="n">'
        '<SynsetRelation target="plwn-syn-5" relType="hypernym"/>'
        "</Synset>"
        '<Synset id="plwn-syn-5" ili="" partOfSpeech="n"/>'
        "</Lexicon></LexicalResource>"
    )
    path = tmp_path / "plwordnet.xml.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.write(xml)
    reader = get_reader("plwordnet")
    entries = assert_staged(reader((path,)), tmp_path)
    words = [entry for entry in entries if entry.form]
    links = [link for entry in entries for link in entry.links]
    assert words == [
        Entry("kot", "kot", "N"),
        Entry("kocur", "kocur", "N"),
        Entry("kotek", "kotek", "N", qualifiers="zdrobn."),
        Entry("koci", "koci", "J"),
        Entry("pies", "pies", "N"),
        Entry("ssak", "ssak", "N"),
    ]
    assert links == [
        ("kot", "koci", "family"),
        ("kot", "pies", "antonym"),
        ("kotek", "kot", "derivation"),
        ("kocur", "kot", "synonym"),
        ("kot", "ssak", "hypernym"),
        ("kocur", "ssak", "hypernym"),
    ]


def test_uw_phrase_entries() -> None:
    """Phrase headwords retain lexical information without word keys."""
    phrases = ("hip hopolo", "weganizować się", "elektroniczna taca")
    rows = [
        {"word": phrase, "tags": "[]", "senses": "[]"} for phrase in phrases
    ]
    entries = [entry for row in rows for entry in uw(row)]
    assert len(entries) == len(phrases)
    for entry, phrase in zip(entries, phrases, strict=True):
        assert entry.form == entry.lemma == ""
        assert entry.analyses == (Analysis(form=phrase),)
        assert not entry.senses
        assert not list(entry_relations(entry))


def test_uw_phrase_rich_fields(tmp_path: Path) -> None:
    """Derivational notes and sense links survive normalization."""
    (entry,) = uw(
        {
            "word": "weganizować się",
            "tags": json.dumps([{"label": "Derywat prosty"}]),
            "fields": json.dumps(
                [
                    {
                        "label": "Informacja słowotwórcza",
                        "text": "od weganizm",
                    },
                    {
                        "label": "Informacja o pochodzeniu jednostki",
                        "text": "polski",
                    },
                ]
            ),
            "senses": json.dumps(
                [
                    {
                        "fields": [
                            {
                                "label": "Definicja",
                                "text": "przechodzić na weganizm",
                            },
                            {"label": "Odsyłacze", "text": "weganizm"},
                            {"label": "Warianty", "text": "weganizować"},
                        ]
                    }
                ]
            ),
        }
    )
    assert entry.fields == (Feature("Informacja słowotwórcza", "od weganizm"),)
    assert entry.labels == ("Derywat prosty",)
    assert entry.etymology is not None
    assert entry.etymology.text == "polski"
    assert entry.senses[0].glosses == ("przechodzić na weganizm",)
    assert [(r.word, r.other, r.relation) for r in entry.relations] == [
        ("weganizować się", "weganizm", "see_also"),
        ("weganizować się", "weganizować", "variant"),
    ]
    assert not list(entry_relations(entry))
    # Exercise the Arrow projections used by Stages 01 and 02.
    path = tmp_path / "entries.parquet"
    origin = {
        "source_file": "records.tsv",
        "source_table": "records",
        "source_row": "1",
        "source_field": "headword",
    }
    written = write_parquet(path, "obserwatorium_uw", [(entry, origin)])
    assert written.rows == 1
    facts: Facts = defaultdict(set)
    counts: Counts = Counter()
    keys: set[Key] = set()
    details: set[Detail] = set()
    for batch in pq.ParquetFile(path).iter_batches():
        record_batch(batch, "obserwatorium_uw", facts, counts)
        record_batch_relations(batch, keys, details)
    assert not facts
    assert not counts
    assert not keys
