"""Tests of the Kaikki PL cleanup rules of Stage 00b."""

import json
from typing import TYPE_CHECKING, Any, cast

import pytest

from polmorfex.core.io import json_text
from polmorfex.pipeline.form_cleanup import (
    FormsSenseIndexRule,
    extract_forms_sense_index_exception,
)
from polmorfex.pipeline.pl_cleanup import (
    clean_pl_forms_row,
    join_link_target,
    split_link_target,
    split_malformed_etymology,
    split_malformed_forms,
    split_malformed_gloss,
    split_pl_links,
)
from polmorfex.pipeline.pl_compaction import (
    decode_endings,
    encode_endings,
    encode_forms,
    split_gloss_label,
)
from polmorfex.pipeline.related_cleanup import (
    extract_related_rows,
    phrase_defer_reason,
    related_defer_reason,
    word_defer_reason,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.test_helpers import (
    TWO,
    load_yaml_mapping,
    singleton_lists_write_manifest,
    write_raw_jsonl,
)

if TYPE_CHECKING:
    from pathlib import Path


def _cell(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _forms_row(
    word: str, forms: list[str], senses: list[str] | None = None
) -> dict[str, str]:
    return {
        "word": _cell(word),
        "senses.sense_index": _cell("1.1"),
        "forms.form": _cell(forms),
        "forms.sense_index": _cell(senses or ["1.1"] * len(forms)),
    }


def _round_trip(
    tmp_path: Path, records: list[dict[str, Any]]
) -> tuple[Path, dict[str, Any], list[dict[str, str]]]:
    """Run Stage 00b on ``records`` and read the rows back."""
    sources = tmp_path / "sources"
    singleton_lists_write_manifest(sources, "kaikki_plwiktionary")
    records = [{**r, "dataset": "kaikki_plwiktionary"} for r in records]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=list(
            dict.fromkeys(k for r in records for k in r if k != "dataset")
        ),
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    tables = summary["tables"]["kaikki_plwiktionary"]
    source = RawSource(out, "kaikki_plwiktionary", tables)
    return (
        out,
        tables["pl.jsonl.gz"]["records"],
        [rec.cells for rec in source.records("records")],
    )


@pytest.mark.parametrize(
    "form",
    [
        "patrzcie / patrzajcie się",
        "rzad. wycieczesz",
        "reżyserzy, reżyserowie",
        "(tylko po „ku”) Chorzowu Staremu",
        "+ Ani",
        "nie",
    ],
)
def test_malformed_form_is_deferred(form: str) -> None:
    """A visibly broken form leaves the record alone."""
    updated, deferred = split_malformed_forms(_forms_row("x", [form, "xa"]))
    assert [item.reason for item in deferred] == ["malformed_form"]
    assert json.loads(updated["forms.form"]) == ["xa"]
    assert json.loads(updated["forms.sense_index"]) == ["1.1"]


@pytest.mark.parametrize(
    ("word", "form"),
    [
        ("km/h", "km/h"),
        ("czadzie", "cza\u00addzie"),
        ("mzw", "mzw"),
    ],
)
def test_form_like_its_headword_is_kept(word: str, form: str) -> None:
    """Characters of the headword and soft hyphens are not errors."""
    assert split_malformed_forms(_forms_row(word, [form]))[1] == []


def test_form_of_other_sense_is_deferred() -> None:
    """Forms of another sense leave, covering ranges stay."""
    row = _forms_row("zbójnicki", ["a", "b"], ["1.1", "1.2"])
    updated, deferred = split_malformed_forms(row)
    assert [item.reason for item in deferred] == ["form_of_other_sense"]
    assert json.loads(updated["forms.form"]) == ["a"]
    both = _forms_row("żołądź", ["a", "b"], ["1.1, 2.1", "1.1, 3.1"])
    assert split_malformed_forms(both)[1] == []


@pytest.mark.parametrize(
    ("gloss", "deferred"),
    [("ptak;", True), ("ptak^(1)", True), ("ptak (mały)", False)],
)
def test_malformed_gloss(gloss: str, *, deferred: bool) -> None:
    """A truncated or cited gloss leaves the cell empty."""
    updated, items = split_malformed_gloss({"senses.glosses": _cell(gloss)})
    assert bool(items) is deferred
    assert updated["senses.glosses"] == ("" if deferred else _cell(gloss))


@pytest.mark.parametrize(
    ("word", "reason"),
    [
        ("kto…", "ellipsis"),
        ("...", "ellipsis"),
        ("(1 kot", "truncated"),
        ("kot,", "truncated"),
        ("kot +", "truncated"),
        ("zob. kot", "cross_reference"),
        ("kot^(2)", "citation"),
        ("500+", ""),
        ("LGBT+", ""),
    ],
)
def test_related_defer_reason(word: str, reason: str) -> None:
    """Broken related words are told apart from correct ones."""
    assert related_defer_reason(word) == reason


def test_link_without_language_is_deferred() -> None:
    """Only links whose target names an anchor stay."""
    good = ["Dogge", "Dogge#Dogge (język niemiecki)"]
    cell, items = split_pl_links(
        _cell([["niem.", "Słownik języka niemieckiego"], good])
    )
    assert json.loads(cell) == [good]
    assert [item.reason for item in items] == ["link_without_language"]


@pytest.mark.parametrize(
    ("value", "matched"),
    [
        ("1", True),
        ("1-2", True),
        ("1.1, 2.1", True),
        ("1.1-", True),
        (["1.1, 2.1", "1.1, 3.1"], True),
        ("2", False),
        ("1.2", False),
        ("?", False),
    ],
)
def test_covering_sense_range_is_no_exception(
    value: object, *, matched: bool
) -> None:
    """Only ranges missing the row sense stay as exceptions."""
    row = {
        "forms.form": _cell(["a", "b"]),
        "forms.sense_index": _cell(value),
        "senses.sense_index": _cell("1.1"),
    }
    exc, found = extract_forms_sense_index_exception(
        row, FormsSenseIndexRule()
    )
    assert found is matched
    assert (exc is None) is matched


@pytest.mark.parametrize(
    ("target", "page", "lang"),
    [
        ("kot#kot (język polski)", "kot", ""),
        ("Dogge#Dogge (język niemiecki)", "Dogge", "język niemiecki"),
        (
            "hytte#hytte (język norweski (bokmål))",
            "hytte",
            "język norweski (bokmål)",
        ),
    ],
)
def test_link_target_round_trip(target: str, page: str, lang: str) -> None:
    """Every anchor is split and rebuilt without repairs."""
    assert split_link_target(target) == (page, lang)
    assert join_link_target(page, lang) == target


@pytest.mark.usefixtures("unlisted")
def test_related_split_round_trip(tmp_path: Path) -> None:
    """Phrases and relation labels are restored; repeats stay whole."""
    related = [
        {"word": "kot w butach", "sense_index": "1.1"},
        {"word": "forma żeńska kotka", "tags": ["noun"]},
        {"word": "koci", "sense_index": "1.1", "tags": ["adjective"]},
        {"word": "koci", "sense_index": "1.1"},
    ]
    record = {
        "word": "kot",
        "pos": "noun",
        "pos_title": "rzeczownik",
        "related": related,
    }
    records = [
        {**record, "senses": [{"glosses": ["a"], "sense_index": "1.1"}]},
        {**record, "senses": [{"glosses": ["b"], "sense_index": "2.1"}]},
    ]
    out, table, read_back = _round_trip(tmp_path, records)
    meta = table["related_table"]
    assert meta["removed_poorer_duplicates"] == TWO
    assert meta["phrases_file"]["rows"] == TWO
    assert meta["rows"] == TWO * TWO
    assert not (out / "kaikki_plwiktionary" / "related_repeats.tsv").exists()
    for restored in read_back:
        assert json.loads(restored["related"]) == related[:3]


@pytest.mark.parametrize(
    ("headword", "forms", "literal"),
    [
        ("miły", ["bardziej miły", "milszy"], ["milszy"]),
        (
            "dziargać się",
            [
                "dziargał się",
                "będę się dziargał",
                "dziargał się był",
                "niech się dziarga",
                "dziarga się",
            ],
            ["dziargał się", "dziarga się"],
        ),
        ("radzić", ["niech sobie radzę"], ["niech sobie radzę"]),
        # A compound is never the base of another one.
        (
            "x",
            ["niech będę x", "będę x"],
            ["niech będę x"],
        ),
    ],
)
def test_forms_recipe_round_trip(
    headword: str, forms: list[str], literal: list[str]
) -> None:
    """Compound forms leave the literal ones and give a recipe."""
    stored, recipe = encode_forms(headword, forms)
    assert stored == literal
    assert bool(recipe) == (stored != forms)


@pytest.mark.usefixtures("unlisted")
def test_endings_with_sense_index_exception(tmp_path: Path) -> None:
    """A record can have both a pattern and a sense exception."""
    forms = [
        {"form": "czytał", "tags": ["past"], "sense_index": "2"},
        {"form": "czytała", "tags": ["future"], "sense_index": "2"},
    ]
    record = {
        "word": "czytać",
        "pos": "verb",
        "pos_title": "czasownik",
        "forms": forms,
        "senses": [{"glosses": ["a"], "sense_index": "1.1"}],
    }
    out, table, read_back = _round_trip(tmp_path, [record])
    patterns = out / "kaikki_plwiktionary" / "forms_endings.tsv"
    assert patterns.read_text("utf-8").endswith('1\t1\t["ł","ła"]\n')
    exceptions = table["derived_forms_sense_index"]["exceptions_file"]
    assert exceptions["rows"] == 1
    assert json.loads(read_back[0]["forms"]) == forms
    assert "forms.recipe" not in read_back[0]


@pytest.mark.parametrize(
    ("gloss", "label"),
    [
        ("rzecz. odczas. od czytać", "rzecz. odczas. od"),
        ("zdrobn. od: kot domowy", "zdrobn. od:"),
        ("od bać się", "od"),
        ("od strony lasu", ""),
        ("zob. czytać", "zob."),
        ("gw. (Górny Śląsk) kot", "gw. (Górny Śląsk)"),
        ("reg. kot", "reg."),
        ("ptak", ""),
    ],
)
def test_split_gloss_label(gloss: str, label: str) -> None:
    """A known opening of a gloss is split off."""
    found, rest = split_gloss_label(gloss)
    assert found == label
    assert gloss == (f"{found} {rest}" if found else rest)


@pytest.mark.parametrize(
    ("phrase", "reason"),
    [
        ("drogowa", "phrase_without_headword"),
        ("germanofobski", ""),
        ("germ czar", ""),
        ("bez infrastruktura", ""),
        ("dobry inżynier", ""),
        ("germano a / b / c", "slash_list"),
        ("gw. germano", "embedded_label"),
        ("germano = niemiecki", "explanation"),
        ("Germano to bardzo dobre i długie zdanie o niczym.", "sentence"),
        ("Germano krótkie zdanie.", ""),
    ],
)
def test_phrase_defer_reason(phrase: str, reason: str) -> None:
    """A phrase must name the headword or a related word of it."""
    forms = ["germano-", "infrastruktura"]
    assert phrase_defer_reason(phrase, forms, {"inżynier"}) == reason


@pytest.mark.parametrize(
    ("word", "tags", "reason"),
    [
        ("Polacy lm mos", None, "grammar_note"),
        ("mos", None, "grammar_note"),
        ("Samos", None, ""),
        ("Uzbekistan . Uzbek", None, "joined_words"),
        ("reg. śl. Achim", None, "joined_words"),
        ("lincz (lynch)", None, ""),
        ("lub kot", None, "embedded_label"),
        ("forma żeńska: kotka", None, "embedded_label"),
        ("kot=pies", None, "explanation"),
        ("kot]", None, "markup"),
        ("forma męska Karelka", ["feminine"], "relation_tag_conflict"),
        ("forma męska Karel", ["feminine", "masculine"], ""),
        ("forma żeńska kotka", ["feminine"], ""),
        ("kici, kici", None, ""),
        ("bać (się)", None, ""),
    ],
)
def test_word_defer_reason(
    word: str, tags: list[str] | None, reason: str
) -> None:
    """A related word with a note, markup or wrong tags is broken."""
    assert word_defer_reason(word, tags)[0] == reason


def test_soft_hyphen_is_stripped_from_forms() -> None:
    """An invisible soft hyphen is not part of a form."""
    row, stats = clean_pl_forms_row(
        {"forms.form": json_text(["dwu\xadpokojowy", "kot"])}
    )
    assert json.loads(row["forms.form"]) == ["dwupokojowy", "kot"]
    assert stats.zero_width_stripped == 1


@pytest.mark.parametrize(
    ("form", "headword", "broken"),
    [
        ("tylko po „ku” Bolechowu", "Bolechów", True),
        ("Kaletów albo Kalet", "Kalety", True),
        ("anodowanie!", "anodowanie", True),
        ("numizmat <", "numizmat", True),
        ("Ahoj!", "ahoj!", False),
        ("albo", "albo", False),
        ("lublin", "Lublin", False),
    ],
)
def test_note_in_form_is_broken(
    form: str, headword: str, *, broken: bool
) -> None:
    """A note in a form is broken unless the headword holds it."""
    row = {"forms.form": json_text([form]), "word": json_text(headword)}
    assert bool(split_malformed_forms(row)[1]) is broken


@pytest.mark.parametrize(
    ("gloss", "broken"),
    [
        ("() kot", True),
        ("zob. ( ) kot", True),
        (", gw. (Poznań) sufit", True),
        ("- tańczyć", True),
        ("lp , kot", True),
        ("-izm", False),
        ("(o kocie) mruczeć", False),
    ],
)
def test_broken_gloss_start(gloss: str, *, broken: bool) -> None:
    """A gloss starting with a leftover is deferred whole."""
    row, items = split_malformed_gloss({"senses.glosses": json_text(gloss)})
    assert bool(items) is broken
    assert row["senses.glosses"] == ("" if broken else json_text(gloss))


@pytest.mark.parametrize(
    ("target", "page", "lang"),
    [
        ("canis#la", "canis", "język łaciński"),
        ("kot#pl", "kot", ""),
        ("anima ## anima (język łaciński)", "anima", "język łaciński"),
        ("Brede#Brede(język_niemiecki)", "Brede", "język niemiecki"),
        ("mówić# mówić (język polski)", "mówić", ""),
        ("ζωή#gr", "ζωή", None),
        ("kot#xx", "kot", None),
        ("Buddha# Buddha", "Buddha", None),
    ],
)
def test_unusual_anchor(target: str, page: str, lang: str | None) -> None:
    """An unusual anchor gives a language, if it names a single one."""
    assert split_link_target(target) == (page, lang)


@pytest.mark.parametrize(
    ("target", "reason"),
    [
        ("kot#kot (język polski)", "self_reference"),
        ("pies#pies (język polski)", ""),
        ("kot#kot (język łaciński)", ""),
        ("τῆλε#τῆλε (język polski)", "language_mismatch"),
        ("τῆλε#τῆλε (język starogrecki)", ""),
        ("metnuti#hbs", "ambiguous_language"),
        ("metnuti", "link_without_language"),
    ],
)
def test_link_reason(target: str, reason: str) -> None:
    """A link must name one language and another page."""
    cell = json_text([["x", target]])
    deferred = split_pl_links(cell, "kot")[1]
    assert [item.reason for item in deferred] == ([reason] if reason else [])


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("łac.", "abbreviation_only"),
        ("łac. canis", ""),
        ("zobacz też: Indeks: Polski", "cross_reference"),
        ("Od Indeksu ksiąg zakazanych", ""),
        ("< (1.2)", "malformed_etymology"),
        (":", "malformed_etymology"),
        (", (2.1) franc.", "malformed_etymology"),
        ("pol. geologia <", "malformed_etymology"),
        ("stolica () kraju", "malformed_etymology"),
        ("gr. ōv|um", "malformed_etymology"),
        ("pol. a < łac. b", ""),
    ],
)
def test_broken_etymology(text: str, reason: str) -> None:
    """An abbreviation, a reference or a broken text is deferred."""
    cell, items = split_malformed_etymology(json_text(text))
    assert [item.reason for item in items] == ([reason] if reason else [])
    assert cell == ("" if reason else json_text(text))


@pytest.mark.usefixtures("unlisted")
def test_derived_etymology_text_round_trip(tmp_path: Path) -> None:
    """A text made of Polish links is left out and restored."""
    links = [
        ["a-", "a-#a- (język polski)"],
        ["kot", "kot#kot (język polski)"],
    ]
    cases = {
        "akot": ("pol. a- + kot", links),
        "bkot": ("łac.", links),
        "ckot": ("od: a- + kot", links),
        "dkot": ("", []),
    }
    records = [
        {
            "word": word,
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [{"glosses": ["x"], "sense_index": "1.1"}],
            "forms": [{"form": f"{word}a", "tags": ["genitive"]}],
        }
        | ({"etymology_texts": [text]} if text else {})
        | ({"etymology_links": found} if found else {})
        for word, (text, found) in cases.items()
    ]
    out, table, restored = _round_trip(tmp_path, records)
    stored = out / "kaikki_plwiktionary" / "etymology.tsv"
    assert stored.read_text("utf-8").splitlines() == [
        "record_row\ttext",
        '3\t"od: a- + kot"',
    ]
    derived = table["etymology_tables"]["derived_text"]
    assert derived["no_text_rows"] == [2]
    cells = [record.get("etymology_texts", "") for record in restored]
    assert [json.loads(cell)[0] if cell else "" for cell in cells] == [
        "pol. a- + kot",
        "",
        "od: a- + kot",
        "",
    ]


@pytest.mark.usefixtures("unlisted")
def test_forms_endings_round_trip(tmp_path: Path) -> None:
    """Forms and part of speech come back from their dictionaries."""
    words = {
        "kot": ["kota", "kotu", "kot"],
        "płot": ["płota", "płotu", "płot"],
        "iść": ["idę", "szedł"],
        "miły": ["milszy", "milsi"],
        "bać się": ["boję się", "bał się"],
    }
    records = [
        {
            "word": word,
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [{"glosses": ["x"], "sense_index": "1.1"}],
            "forms": [{"form": form, "tags": ["genitive"]} for form in forms],
        }
        for word, forms in words.items()
    ]
    out, table, restored = _round_trip(tmp_path, records)
    assert "forms.form" in table["dictionary_columns"]
    patterns = out / "kaikki_plwiktionary" / "forms_endings.tsv"
    lines = patterns.read_text("utf-8").splitlines()
    assert lines[:2] == ["pattern_id\tcut\tendings", '1\t0\t["a","u",""]']
    # "kot" and "płot" share one pattern.
    assert len(lines) == len(words)
    dictionary = table["dictionary_columns"]["forms.form"]
    assert dictionary["value_columns"] == ["cut", "endings"]
    for original, cells in zip(records, restored, strict=True):
        forms = [f["form"] for f in cast("list[Any]", original["forms"])]
        assert [f["form"] for f in json.loads(cells["forms"])] == forms
        assert json.loads(cells["pos_title"]) == "rzeczownik"
        assert json.loads(cells["pos"]) == "noun"


@pytest.mark.parametrize(
    ("headword", "forms", "pattern"),
    [
        ("kot", ["kota", "kot"], [0, ["a", ""]]),
        ("iść", ["idę", "szedł"], [3, ["idę", "szedł"]]),
        ("pies", ["psa"], [3, ["sa"]]),
        ("kot", [], [0, []]),
    ],
)
def test_endings_pattern(
    headword: str, forms: list[str], pattern: list[object]
) -> None:
    """Forms are stored as endings of the headword."""
    assert encode_endings(headword, forms) == pattern
    assert decode_endings(headword, pattern) == forms


@pytest.mark.parametrize(
    ("display", "target", "reason"),
    [
        ("kot", "kot#kot (język polski)", ""),
        ("Kot", "kot#kot (język polski)", "link_with_target_page"),
        ("Cat", "cat#cat (język angielski)", "link_with_target_page"),
        ("cat", "cat#cat (język angielski)", "link_with_other_language"),
        # An earlier reason wins.
        ("x", "kot#gr", "ambiguous_language"),
    ],
)
def test_listed_link_conditions(
    display: str, target: str, reason: str
) -> None:
    """Only Polish links to the displayed page stay."""
    cell = json_text([[display, target]])
    deferred = split_pl_links(cell, "pies", listed=True)[1]
    assert [item.reason for item in deferred] == ([reason] if reason else [])


def test_listed_related_conditions() -> None:
    """Related words with a relation or a sense number move aside."""
    words = [
        "forma żeńska kotka",
        "koci",
        "kotek",
        "kocur",
        "kot w butach",
        "czarny kot",
        "kot dachowy",
    ]
    senses = [None, "1.1", "2.1", None, "1.1", "2.1", "1.1"]
    tags = [["noun"], ["adjective"], ["noun"], ["noun"], None, None, None]
    row = {
        "word": _cell("kot"),
        "senses.sense_index": _cell("1.1"),
        "related.word": _cell(words),
        "related.sense_index": _cell(senses),
        "related.tags": _cell(tags),
    }
    split = extract_related_rows(row, {"kot dachowy"})
    assert [(item.values[0], item.reason) for item in split.deferred] == [
        ("forma żeńska kotka", "word_with_relation"),
        # ``=`` in the table is a value too.
        ("koci", "word_with_sense_index"),
        ("kotek", "word_with_sense_index"),
        ("czarny kot", "phrase_of_other_sense"),
        ("kot dachowy", "repeated_phrase"),
    ]
    assert split.deferred[1].values[1] == "1.1"
    assert [item.word for item in split.related] == ["kocur"]
    assert [item.word for item in split.phrases] == ["kot w butach"]


def _listed_record(word: str, **fields: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return a record which meets no condition, with ``fields``."""
    sense: dict[str, Any] = {"glosses": ["a"], "sense_index": "1.1"}
    return {
        "word": word,
        "pos": "noun",
        "pos_title": "rzeczownik",
        "senses": [sense | fields.pop("sense", {})],
        "forms": [{"form": f"{word}a", "tags": ["genitive"]}],
        "tags": ["masculine"],
    } | fields


def _phrases(*words: str) -> list[dict[str, str]]:
    """Return untagged phrases of the first sense."""
    return [{"word": word, "sense_index": "1.1"} for word in words]


def test_listed_rows_are_deferred(tmp_path: Path) -> None:
    """Whole records and elements of the lists move aside."""
    english = ["cat", "cat#cat (język angielski)"]
    records = [
        _listed_record("a", sense={"sense_index": "2.1"}),
        _listed_record("b", sense={"topics": ["x"]}),
        _listed_record("c", sense={"tags": ["x"]}),
        # The recipe and the label are found before shortening.
        _listed_record("miły", forms=[{"form": "bardziej miły"}]),
        _listed_record("d", sense={"glosses": ["zob. pies"]}),
        _listed_record(
            "kot",
            sense={
                "categories": [
                    {"name": name, "kind": "other", "source": "w"}
                    for name in ("A", "B")
                ]
            },
            forms=[{"form": "kota", "tags": ["genitive"]}],
            # "=" phrases are deferred already, so they do not count.
            related=_phrases("kot i pies", "kot = x", "czarny kot"),
            etymology_texts=["pol. a + cat"],
            etymology_links=[["a", "a#a (język polski)"], english],
        ),
        _listed_record(
            "pies",
            related=_phrases("kot i pies", "pies = x", "kot = x pies"),
            etymology_texts=["pol. a"],
            etymology_links=[["a", "a#a (język polski)"], english],
        ),
    ]
    out, table, read_back = _round_trip(tmp_path, records)
    deferred = out / "deferred" / "kaikki_plwiktionary"
    assert table["deferred_file"]["reasons"] == {
        "forms_with_recipe": 1,
        "gloss_with_label": 1,
        "later_sense": 1,
        "sense_with_tags": 1,
        "sense_with_topics": 1,
    }

    def reasons(name: str) -> list[tuple[str, str]]:
        lines = (deferred / f"{name}.tsv").read_text("utf-8").splitlines()
        return [
            (line.split("\t")[0], line.split("\t")[-2]) for line in lines[1:]
        ]

    assert reasons("records_categories") == [
        ("1", "multiple_categories"),
        ("1", "multiple_categories"),
    ]
    assert reasons("related") == [
        ("1", "explanation"),
        ("1", "repeated_phrase"),
        ("2", "explanation"),
        ("2", "explanation"),
        ("2", "repeated_phrase"),
    ]
    assert reasons("etymology_links") == [
        ("1", "link_with_other_language"),
        ("2", "link_with_other_language"),
    ]
    active = out / "kaikki_plwiktionary"
    # The text no longer made of the links is stored.
    assert (active / "etymology.tsv").read_text("utf-8").splitlines() == [
        "record_row\ttext",
        '1\t"pol. a + cat"',
    ]
    for name in ("forms_recipes", "gloss_labels", "records_categories"):
        assert not (active / f"{name}.tsv").exists()
    assert [json.loads(row["word"]) for row in read_back] == ["kot", "pies"]
    assert [json.loads(row["etymology_texts"]) for row in read_back] == [
        ["pol. a + cat"],
        ["pol. a"],
    ]
    assert [
        [item["word"] for item in json.loads(row["related"] or "[]")]
        for row in read_back
    ] == [["czarny kot"], []]


def test_dropped_columns_are_restored(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """The left out columns of the Polish tables come back."""
    records = [
        _listed_record(
            "kot",
            forms=[{"form": "kota", "tags": ["plural"]}],
            related=_phrases("czarny kot"),
            etymology_texts=["pol. a"],
            etymology_links=[["a", "a#a (język polski)"]],
        )
    ]
    out, _, shortened = _round_trip(tmp_path / "listed", records)
    header = out / "kaikki_plwiktionary" / "records.tsv"
    assert "gloss_label" not in header.read_text("utf-8").split("\n")[0]
    request.getfixturevalue("unlisted")
    assert _round_trip(tmp_path / "full", records)[2] == shortened


def test_repeated_etymology_texts_are_deferred(tmp_path: Path) -> None:
    """A repeated text moves aside; links keep an empty row."""
    link = [["kot", "kot#kot (język polski)"]]
    # The text and the links of each word.
    cases = {
        "ala": ("od: ala", []),
        "bela": ("od: ala", link),
        "cela": ("od: cela", []),
        # Its twin is in a deferred record, so this text stays.
        "dola": ("od: dola", []),
        "ela": ("od: dola", []),
        # The text of the links is not stored, so it is not counted.
        "fala": ("pol. kot", link),
        "gala": ("pol. kot", link),
    }
    records = [
        {
            "word": word,
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {"glosses": ["x"], "sense_index": "1.1"}
                | ({"tags": ["literary"]} if word == "ela" else {})
            ],
            "forms": [{"form": f"{word}a", "tags": ["genitive"]}],
            "tags": ["masculine"],
            "etymology_texts": [text],
        }
        | ({"etymology_links": links} if links else {})
        for word, (text, links) in cases.items()
    ]
    out, table, restored = _round_trip(tmp_path, records)
    stored = out / "kaikki_plwiktionary" / "etymology.tsv"
    assert stored.read_text("utf-8").splitlines() == [
        "record_row\ttext",
        '3\t"od: cela"',
        '4\t"od: dola"',
    ]
    deferred = out / "deferred" / "kaikki_plwiktionary" / "etymology.tsv"
    assert [
        line.split("\t")[:3]
        for line in deferred.read_text("utf-8").splitlines()[1:]
    ] == [
        ["1", '"od: ala"', "repeated_text"],
        ["2", '"od: ala"', "repeated_text"],
    ]
    assert table["pl_deferred"]["etymology"]["reasons"] == {"repeated_text": 2}
    cells = [record.get("etymology_texts", "") for record in restored]
    assert [json.loads(cell)[0] if cell else "" for cell in cells] == [
        "",
        "",
        "od: cela",
        "od: dola",
        "pol. kot",
        "pol. kot",
    ]


def test_records_and_words_which_lack_something(tmp_path: Path) -> None:
    """Records without a part and words without tags move aside."""

    def record(word: str, **fields: Any) -> dict[str, Any]:  # noqa: ANN401
        return _listed_record(word, **fields)

    def untagged(word: str, **fields: Any) -> dict[str, Any]:  # noqa: ANN401
        found = record(word, **fields)
        del found["tags"]
        return found

    def forms(*texts: str) -> list[dict[str, Any]]:
        return [{"form": text, "tags": ["genitive"]} for text in texts]

    word = [{"word": "kocur", "tags": ["noun"]}, {"word": "koci"}]
    records = [
        untagged("ala", sense={"glosses": ["x;"]}, forms=[]),
        record("ola", sense={"glosses": []}),
        # Its only form is broken, so no form is left.
        untagged("ula", forms=forms("nie")),
        untagged("ela"),
        # One list of endings with two cuts.
        record("xa", forms=forms("xu")),
        record("kot", forms=forms("kotu")),
        # One list of endings with one cut.
        record("dom", forms=forms("domy")),
        record("sok", forms=forms("soky")),
        # The twins of its text and phrase leave with their record.
        record(
            "bor",
            etymology_texts=["od: b"],
            related=[*_phrases("bor i las"), *word],
        ),
        untagged(
            "las",
            etymology_texts=["od: b"],
            related=_phrases("bor i las"),
        ),
        record(
            "kos",
            etymology_links=[["a", "a#a (język polski)"]],
            forms=forms("kosa"),
        ),
    ]
    out, table, restored = _round_trip(tmp_path, records)
    deferred = out / "deferred" / "kaikki_plwiktionary"
    lines = (deferred / "records.tsv").read_text("utf-8").splitlines()
    names = lines[0].split("\t")
    rows = [dict(zip(names, line.split("\t"), strict=True)) for line in lines]
    assert [
        (json.loads(r["word"]), r["defer_reason"], r["defer_columns"])
        for r in rows[1:]
    ] == [
        ("ala", "malformed_gloss", "senses.glosses"),
        ("ola", "missing_gloss", "senses.glosses"),
        ("ula", "missing_forms", "forms.form,forms.tags"),
        ("ela", "missing_tags", "tags"),
        ("xa", "repeated_form_endings", "forms.form"),
        ("kot", "repeated_form_endings", "forms.form"),
        ("las", "missing_tags", "tags"),
    ]
    assert not (deferred / "glosses.tsv").exists()
    assert not (deferred / "forms.tsv").exists()
    assert table["pl_deferred"]["related"]["reasons"] == {
        "repeated_phrase": 1,
        "word_without_tags": 1,
    }
    assert table["pl_deferred"]["etymology"]["reasons"] == {"repeated_text": 1}
    assert [json.loads(r["word"]) for r in restored] == [
        "dom",
        "sok",
        "bor",
        "kos",
    ]
    assert [w["word"] for w in json.loads(restored[2]["related"])] == ["kocur"]
    # A text made of its links would not be in the source.
    assert restored[2]["etymology_texts"] == ""
    assert restored[3]["etymology_texts"] == ""
    assert restored[3]["etymology_links"]
