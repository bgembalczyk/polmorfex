"""Tests of the one-value-per-cell UW tables of Stages 00b and 00c."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.source_modules.obserwatorium_uw.cleanup import form_defect
from tests.helpers import (
    load_yaml_mapping,
    singleton_lists_write_manifest,
    write_raw_jsonl,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.readers import Entry

_URL = "https://obserwatoriumjezykowe.uw.edu.pl/hasla"


def _link(path: str, text: str) -> str:
    return f'<a href="{_URL}/{path}/">{text}</a>'


def _record(
    number: int,
    headword: str,
    fields: list[tuple[str, str, str]] | None = None,
    senses: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    def labelled(items: list[tuple[str, str, str]]) -> list[dict[str, str]]:
        return [
            {"label": label, "text": text, **({"html": html} if html else {})}
            for label, text, html in items
        ]

    # Only a redirect may lack a definition by default.
    if senses is None and [f[0] for f in fields or []][:1] != ["Odsyłacze"]:
        senses = [("Definicja", "d", "")]
    return {
        "id": number,
        "headword": headword,
        "url": f"{_URL}/slug{number}/",
        "fields": labelled(
            fields or [("Informacja o pochodzeniu jednostki", "x", "")]
        ),
        "senses": [{"fields": labelled(senses)}] if senses else [],
        "tags": [{"label": "Rzeczownik"}],
        "dataset": "obserwatorium_uw",
    }


def _export(
    tmp_path: Path, records: list[dict[str, Any]]
) -> tuple[dict[str, list[dict[str, str]]], dict[str, Entry]]:
    """Return the Stage 00b tables and the Stage 00c entries."""
    sources = tmp_path / "sources"
    singleton_lists_write_manifest(sources, "obserwatorium_uw")
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["id", "headword", "url", "fields", "senses", "tags"],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("obserwatorium_uw",),
        )
    )
    tables = {}
    for prefix, folder in (("", out), ("deferred/", out / "deferred")):
        for path in (folder / "obserwatorium_uw").glob("[!s]*.tsv"):
            header, *lines = path.read_text("utf-8").splitlines()
            names = split_tsv_line(header + "\n")
            tables[prefix + path.stem] = [
                dict(zip(names, split_tsv_line(line + "\n"), strict=True))
                for line in lines
            ]
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    extracted = tmp_path / "words"
    extracted.mkdir()
    words = RawSource(
        out, "obserwatorium_uw", summary["tables"]["obserwatorium_uw"]
    ).extract_words(extracted)
    entries = {}
    for entry, _ in Normalized.normalize_words(
        "obserwatorium_uw", Row.read(words)
    ):
        entries[entry.form or entry.analyses[0].form] = entry
    return tables, entries


def _references(
    tables: dict[str, list[dict[str, str]]],
) -> list[tuple[str, ...]]:
    return [
        (row["target"], row["target_homonym"], row["target_sense"])
        for row in tables["references"]
    ]


def _texts(tables: dict[str, list[dict[str, str]]]) -> list[str]:
    return [json.loads(row["text"]) for row in tables["examples"]]


@pytest.mark.usefixtures("unlisted")
def test_references_become_one_target_a_row(tmp_path: Path) -> None:
    """Comma, phrase, homonym, sense and typo targets stay whole."""
    html = (
        "por. "
        + _link("slug2", "ten uczuć, gdy")
        + ", "
        + _link("slug3", "urlop psi")
        + "; "
        + _link("slug4", "as II")
        + " w zn. 2., "
        + _link("5-2", "cyberhondryk")
        + ", "
        + _link("slug6", "kultura de")
        + _link("9-2", "j")
        + ", bank żywności"
    )
    tables, entries = _export(
        tmp_path,
        [
            _record(
                1,
                "kot",
                senses=[("Definicja", "d", ""), ("Odsyłacze", "x", html)],
            ),
            _record(2, "ten uczuć, gdy"),
            _record(3, "urlop psi"),
            _record(4, "as II"),
            _record(5, "cyberchondryk"),
            _record(6, "kultura dej"),
            _record(7, "bank żywności"),
        ],
    )
    assert _references(tables) == [
        ('"ten uczuć, gdy"', "", ""),
        ('"urlop psi"', "", ""),
        ('"as"', "II", "2"),
        ('"cyberchondryk"', "", ""),
        ('"kultura dej"', "", ""),
        ('"bank żywności"', "", ""),
    ]
    assert [r.other for r in entries["kot"].relations] == [
        "ten uczuć, gdy",
        "urlop psi",
        "as",
        "cyberchondryk",
        "kultura dej",
        "bank żywności",
    ]
    assert entries["kot"].senses[0].fields[0].value.startswith("por. ten")


@pytest.mark.usefixtures("unlisted")
def test_pointer_and_prose_cells_move(tmp_path: Path) -> None:
    """``zob. X`` is a reference; a sentence is information."""
    sentence = "Znaleziono poświadczenia dwóch form tego wyrazu."
    pointer = "Zob. " + _link("slug2", "leming") + "."
    tables, entries = _export(
        tmp_path,
        [
            _record(
                1,
                "kot",
                fields=[
                    ("Informacje pozajęzykowe", "Zob. leming.", pointer),
                    ("Odsyłacze", sentence, sentence),
                ],
            ),
            _record(2, "leming"),
        ],
    )
    assert _references(tables) == [('"leming"', "", "")]
    assert tables["references"][0]["level"] == "entry"
    fields = dict(entries["kot"].fields)
    assert fields["Informacje dodatkowe"] == sentence
    assert "Informacje pozajęzykowe" not in fields


@pytest.mark.usefixtures("unlisted")
def test_variants_keep_known_phrases_whole(tmp_path: Path) -> None:
    """Known phrases and parentheses with commas are one variant."""
    text = "sorry, mamy taki klimat; sheee(...s)sh (np. a, b)"
    tables, entries = _export(
        tmp_path,
        [
            _record(
                1,
                "kot",
                senses=[("Definicja", "d", ""), ("Warianty", text, "")],
            ),
            _record(2, "sorry, mamy taki klimat"),
        ],
    )
    assert [r["variant"] for r in tables["variants"]] == [
        '"sorry, mamy taki klimat"',
        '"sheee(...s)sh (np. a, b)"',
    ]
    assert [r.other for r in entries["kot"].relations] == [
        "sorry, mamy taki klimat",
        "sheeesh",
    ]


@pytest.mark.usefixtures("unlisted")
def test_redirects_are_never_split(tmp_path: Path) -> None:
    """A redirect has one target, with or without HTML."""
    name = "kozak w necie, pizda w świecie"
    tables, entries = _export(
        tmp_path,
        [
            _record(
                1,
                "kozak",
                fields=[
                    (
                        "Odsyłacze",
                        "zob.",
                        "zob. "
                        + _link("slug2", "kozak w necie pizda w świecie"),
                    )
                ],
            ),
            _record(2, name),
            _record(3, "pies", fields=[("Odsyłacze", "zob. kozak", "")]),
        ],
    )
    assert [r["target"] for r in tables["redirects"]] == [
        f'"{name}"',
        '"kozak"',
    ]
    assert [r.other for r in entries["kozak"].relations] == [name]


@pytest.mark.usefixtures("unlisted")
def test_examples_end_at_their_source(tmp_path: Path) -> None:
    """Sources cut examples, however they are spelled."""
    html = (
        "Mam <strong>ko</strong><strong>ta</strong>,\r<br/>i psa "
        '(<a href="http://a.pl/1">Źródło</a>).\r<br/>\r<br/>'
        "... Kot <b>Kota</b> "
        '<b> </b>(<a href="http://a.pl/2">Źródł0)</a>.\r<br/>„<b>kotem</b>!” '
        '<b>kotem</b> (<a href="https://a.pl/3">(Żródło)</a>)'
        '\r<br/>Dwa [<a href="http://a.pl/4">Źródło</a>].'
        "\r<br/>Trzy (źródło)\r<br/>Bez źródła."
    )
    tables, entries = _export(
        tmp_path,
        [
            _record(
                1,
                "kot",
                senses=[
                    ("Definicja", "Kot to.", "<strong>Kot</strong> to."),
                    ("Przykłady użycia", "x", html),
                ],
            )
        ],
    )
    texts = [
        "Mam kota,\ni psa",
        "... Kot Kota",
        "„kotem!” kotem",
        "Dwa",
        "Trzy",
        "Bez źródła.",
    ]
    assert entries["kot"].senses[0].examples == tuple(texts)
    assert [r["source_url"] for r in tables["examples"]] == [
        '"http://a.pl/1"',
        '"http://a.pl/2"',
        '"https://a.pl/3"',
        '"http://a.pl/4"',
        "",
        "",
    ]
    assert [
        (r["example_index"], r["form"]) for r in tables["attested_forms"]
    ] == [("", '"Kot"'), ("1", '"kota"'), ("2", '"Kota"'), ("3", '"kotem"')]


@pytest.mark.usefixtures("unlisted")
def test_unlinked_sources_and_marks(tmp_path: Path) -> None:
    """Plain sources cut examples; forms keep what closes them."""
    html = (
        "Raz (facebook.com; post prywatny)<br/>Dwa [zasłyszane]."
        "<br/>Trzy (o kocie)<br/>i psie (facebook) tu"
        '<br/>Cztery\xa0 <b>kultura "dej".</b> <b>(„Kultura”)</b> '
        '(<a href="http://a.pl">Źródło</a>, 0:14)<br/>Pia\u0328ć z\u0301le'
    )
    record = _record(
        1,
        "kultura dej",
        senses=[("Definicja", "d", ""), ("Przykłady użycia", "x", html)],
    )
    tables, entries = _export(tmp_path, [record])
    assert entries["kultura dej"].senses[0].examples == (
        "Raz (facebook.com; post prywatny)",
        "Dwa [zasłyszane].",
        (
            "Trzy (o kocie)\ni psie (facebook) tu\n"
            'Cztery kultura "dej". („Kultura”)'
        ),
        "Pi\u0105ć źle",
    )
    assert [r["form"] for r in tables["attested_forms"]] == [
        '"kultura \\"dej\\""',
    ]
    assert [r["value"] for r in tables["deferred/records_items"]] == [
        '"Kultura"'
    ]


@pytest.mark.usefixtures("unlisted")
def test_broken_addresses_and_removed_comments(tmp_path: Path) -> None:
    """A broken address or a removed comment is deferred alone."""
    html = (
        'Raz (<a href="http://no horom">Źródło</a>)<br/>'
        '[komentarz usunięty przez autora] (<a href="Źródło">Źródło</a>)'
        '<br/>O [komentarz usunięty] (<a href="http://a.pl/x?y">Źródło</a>)'
    )
    senses = [("Definicja", "d", ""), ("Przykłady użycia", "x", html)]
    record = _record(1, "kot", senses=senses)
    tables, entries = _export(tmp_path, [record])
    assert entries["kot"].senses[0].examples == (
        "Raz",
        "O [komentarz usunięty]",
    )
    assert [r["source_url"] for r in tables["examples"]] == [
        "",
        '"http://a.pl/x?y"',
    ]
    assert [
        (r["item"], r["defer_reason"], r["defer_columns"])
        for r in tables["deferred/records_items"]
    ] == [
        ("1", "malformed_url", "examples.source_url"),
        ("2", "removed_comment", "examples.text"),
        ("2", "removed_comment", "examples.source_url"),
    ]


@pytest.mark.usefixtures("unlisted")
def test_repeated_self_and_unknown_references(tmp_path: Path) -> None:
    """A target stays once; one leading nowhere is deferred."""
    senses = [
        ("Definicja", "d", ""),
        ("Odsyłacze", "por. leming, as, as II, kot I, kot II", ""),
    ]
    record = _record(
        1,
        "kot I",
        fields=[("Odsyłacze", "por. leming", "")],
        senses=senses,
    )
    others = [_record(2, "kot II"), _record(3, "leming")]
    tables, _ = _export(tmp_path, [record, *others, _record(4, "as I")])
    assert [
        (r["level"], r["target"], r["target_homonym"])
        for r in tables["references"]
    ] == [
        ("entry", '"leming"', ""),
        ("sense", '"as"', ""),
        ("sense", '"kot"', "II"),
    ]
    assert [
        (r["item"], r["value"], r["defer_reason"])
        for r in tables["deferred/records_items"]
    ] == [
        ("sense", '"as II"', "unknown_target"),
        ("sense", '"kot I"', "self_reference"),
    ]


@pytest.mark.usefixtures("unlisted")
def test_whole_rows_are_deferred(tmp_path: Path) -> None:
    """Duplicates, no definition and no target take a row away."""
    senses = [
        ("Definicja", "d", ""),
        ("Przykłady użycia", "Ta sama koza.", ""),
    ]
    records = [
        _record(1, "Myko", senses=senses),
        _record(2, "myko", senses=senses),
        _record(3, "Konfa"),
        _record(4, "konfa"),
        _record(5, "prolifer", senses=[]),
        _record(6, "anti", fields=[("Odsyłacze", "zob. nic", "")]),
        _record(7, "pies", fields=[("Odsyłacze", "zob. konfa", "")]),
    ]
    tables, _ = _export(tmp_path, records)
    assert [r["headword"] for r in tables["records"]] == [
        '"myko"',
        '"Konfa"',
        '"konfa"',
    ]
    assert [r["headword"] for r in tables["redirects"]] == ['"pies"']
    assert [
        (r["headword"], r["defer_reason"], r["defer_columns"])
        for r in tables["deferred/records"]
    ] == [
        ('"Myko"', "duplicate_record", "headword"),
        (
            '"prolifer"',
            "missing_required_column",
            "senses.fields.Definicja.text",
        ),
        ('"anti"', "unknown_target", "fields.Odsyłacze.text"),
    ]


@pytest.mark.parametrize(
    ("form", "headword", "reason"),
    [
        ("kot", "kot w worku", "form_fragment"),
        ("dziwiszować", "dziwiszować się", ""),
        ("barbershop", "barber shop", ""),
        ("scena6", "skrytoholik", "unrelated_form"),
        ("Fallout 3", "znajdźka", "unrelated_form"),
        ("bym", "wyjaśnić", "unrelated_form"),
        ("e", "badziewiarski", "unrelated_form"),
        ("asce", "aska", ""),
        ("weci", "wet", ""),
        ("ficów", "fik", ""),
        ("psurki", "psórka", ""),
        ("PRL-owa", "peerelowy", ""),
        ("aska to mój nowy ulubiony serial", "aska", "phrase_not_form"),
        ("daj mu, daj mu", "daj mu, daj mu", ""),
        ('kultura "dej', "kultura dej", "malformed_form"),
        ("kot,, kot", "kot", "malformed_form"),
        ("na „kocie”", "na kocie", ""),
    ],
)
def test_bold_text_that_is_no_form(
    form: str, headword: str, reason: str
) -> None:
    """Only what can be a form of the headword stays one."""
    assert form_defect(form, headword) == reason


@pytest.mark.parametrize("name", ["patourbanistyka", "spornoseksualizm"])
@pytest.mark.usefixtures("unlisted")
def test_mislabeled_variants_are_examples(tmp_path: Path, name: str) -> None:
    """Two headwords keep their examples under ``Warianty``."""
    html = 'Jeden (<a href="u1">Źródło</a>)<br/>Dwa (<a href="u2">Źródło</a>)'
    senses = [("Definicja", "d", ""), ("Warianty", "x", html)]
    record = _record(1, name, senses=senses)
    tables, entries = _export(tmp_path, [record])
    assert "variants" not in tables
    assert entries[name].senses[0].examples == ("Jeden", "Dwa")
    assert not entries[name].relations


def test_changed_mislabeled_source_is_refused(tmp_path: Path) -> None:
    """The rule fails once the source puts variants there again."""
    senses = [("Definicja", "d", ""), ("Warianty", "a, b", "")]
    record = _record(1, "patourbanistyka", senses=senses)
    with pytest.raises(ValueError, match="moved in the source"):
        _export(tmp_path, [record])


@pytest.mark.usefixtures("unlisted")
def test_homonyms_years_and_the_notice(tmp_path: Path) -> None:
    """Homonym numbers and years have columns; the notice goes."""
    notice = (
        "Hasło zostało opracowane ponownie w 2026 r. Wcześniejsza wersja "
        "hasła została utracona w 2025 r. wskutek awarii witryny OJ UW."
    )
    record = _record(
        1,
        "as II",
        fields=[("Informacje dodatkowe", notice, f"<em>{notice}</em>")],
    )
    record["tags"] += [
        {"label": "Zarejestrowane w 2021"},
        {"label": "Opracowane w 2022"},
    ]
    redirect = _record(
        2,
        "pies I",
        fields=[
            ("Odsyłacze", "zob. as II", ""),
            ("Informacje dodatkowe", f"{notice} Uwaga.", ""),
        ],
    )
    redirect["tags"] += [{"label": "Opracowane w 2022"}]
    tables, entries = _export(tmp_path, [record, redirect])
    (row,) = tables["records"]
    assert (row["headword"], row["homonym"]) == ('"as"', '"II"')
    assert (row["registered_year"], row["developed_year"]) == ("2021", "2022")
    assert [r["label"] for r in tables["tags_labels"]] == ['"Rzeczownik"']
    (moved,) = tables["redirects"]
    assert (moved["target"], moved["target_homonym"]) == ('"as"', "II")
    assert not {"note", "target_sense", "developed_year"} & moved.keys()
    assert [
        (r["value"], r["defer_reason"], r["defer_columns"])
        for r in tables["deferred/redirects_records_items"]
    ] == [
        ('"Uwaga."', "sparse_value", "redirects.note"),
        ("2022", "sparse_value", "redirects.developed_year"),
    ]
    entry = entries["as"]
    assert (entry.homonym, entry.labels) == ("II", ("Rzeczownik",))
    assert not entry.fields
    assert entries["pies"].homonym == "I"


def test_a_remark_under_variants_is_refused(tmp_path: Path) -> None:
    """A sentence is no variant, so the source has changed."""
    text = "Wariant jest niezgodny z polską normą."
    senses = [("Definicja", "d", ""), ("Warianty", text, "")]
    record = _record(1, "kot", senses=senses)
    with pytest.raises(ValueError, match="No variant"):
        _export(tmp_path, [record])


_YEARS = [{"label": "Zarejestrowane w 2021"}, {"label": "Opracowane w 2022"}]


def _listed(
    number: int,
    headword: str,
    fields: list[tuple[str, str, str]] | None = None,
    senses: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """Return a record which no listed condition takes by itself."""
    record = _record(number, headword, senses=senses)
    del record["fields"]
    if fields:
        record["fields"] = [
            {"label": label, "text": text, **({"html": html} if html else {})}
            for label, text, html in fields
        ]
    record["tags"] += _YEARS
    return record


def _reasons(rows: list[dict[str, str]]) -> list[tuple[str, str, str]]:
    return [
        (
            json.loads(row["headword"]),
            row["defer_reason"],
            row["defer_columns"],
        )
        for row in rows
    ]


def test_listed_records_and_redirects_are_deferred(tmp_path: Path) -> None:
    """The first listed reason takes a whole row, redirects too."""
    origin = "fields.Informacja o pochodzeniu jednostki.text"
    word_field = "fields.Informacja słowotwórcza.text"
    redirect = [("Odsyłacze", "zob. kot", "")]
    records = [
        _listed(1, "kot"),
        _listed(
            2,
            "pochodny",
            fields=[
                ("Informacja słowotwórcza", "b", ""),
                ("Informacja o pochodzeniu jednostki", "a", ""),
            ],
        ),
        _listed(3, "dwa", senses=[("Definicja", "a", "")]),
        _listed(4, "dwa", senses=[("Definicja", "b", "")]),
        _listed(5, "as II"),
        _listed(6, "rok") | {"tags": [{"label": "Rzeczownik"}]},
        # Its twin has a field, so both headwords still repeat.
        _listed(7, "para"),
        _listed(8, "para", fields=[("Informacje dodatkowe", "x", "")]),
        _listed(9, "pies", redirect, []),
        # A headword of a record does not count for a redirect.
        _listed(10, "kot", redirect, []),
        _listed(11, "lis", redirect, []),
        _listed(12, "lis", [("Odsyłacze", "zob. as II", "")], []),
        _listed(13, "ryś I", redirect, []),
        _listed(14, "łoś", [("Odsyłacze", "zob. as II", "")], []),
    ]
    tables, _ = _export(tmp_path, records)
    assert [r["headword"] for r in tables["records"]] == ['"kot"']
    assert [r["headword"] for r in tables["redirects"]] == [
        '"pies"',
        '"kot"',
    ]
    assert _reasons(tables["deferred/records"]) == [
        ("pochodny", "optional_field", f"{origin},{word_field}"),
        ("dwa", "repeated_headword", "headword"),
        ("dwa", "repeated_headword", "headword"),
        ("as II", "headword_with_homonym", "headword"),
        ("rok", "missing_year", "tags.label"),
        ("para", "repeated_headword", "headword"),
        ("para", "optional_field", "fields.Informacje dodatkowe.text"),
        ("lis", "repeated_headword", "headword"),
        ("lis", "repeated_headword", "headword"),
        ("ryś I", "headword_with_homonym", "headword"),
        ("łoś", "target_with_homonym", "fields.Odsyłacze.text"),
    ]
    assert "homonym" not in tables["records"][0]
    assert origin not in tables["records"][0]
    assert not {"homonym", "target_homonym"} & tables["redirects"][0].keys()


def test_listed_elements_are_deferred_and_columns_restored(
    tmp_path: Path,
) -> None:
    """Listed rows of the long tables move aside; the record stays."""
    refs = "as II, pies w zn. 2, lis"
    examples = (
        'Ten sam (<a href="https://a.pl/1">Źródło</a>)<br/>'
        'Ten sam (<a href="https://a.pl/2">Źródło</a>)<br/>'
        'Drugi (<a href="https://a.pl/3">Źródło</a>)<br/>'
        'Trzeci (<a href="https://a.pl/3">Źródło</a>)<br/>'
        "Bez adresu (Źródło)<br/>"
        'Czysty (<a href="https://a.pl/4">Źródło</a>)'
    )
    records = [
        _listed(
            1,
            "kot",
            senses=[
                ("Definicja", "d kot", "d <b>kot</b>"),
                ("Odsyłacze", refs, ""),
                ("Warianty", "kocur, mruczek", ""),
                ("Przykłady użycia", "x", examples),
            ],
        ),
        # Deferred whole, yet its variant still counts.
        _listed(
            2,
            "koc II",
            senses=[("Definicja", "d", ""), ("Warianty", "mruczek", "")],
        ),
        _listed(3, "as II"),
        _listed(4, "pies"),
        _listed(5, "lis"),
    ]
    tables, _ = _export(tmp_path, records)
    assert [r["target"] for r in tables["references"]] == ['"lis"']
    assert [r["variant"] for r in tables["variants"]] == ['"kocur"']
    assert _texts(tables) == ["Czysty"]
    # A bold form of the definition has no example.
    assert "attested_forms" not in tables
    assert not {"target_homonym", "target_sense"} & (
        tables["references"][0].keys()
    )
    assert [
        (r["value"], r["defer_reason"], r["defer_columns"])
        for r in tables["deferred/records_items"]
    ] == [
        ('"as II"', "target_with_homonym", "references.target"),
        ('"pies"', "target_with_sense", "references.target"),
        ("2", "target_with_sense", "references.target_sense"),
        ('"mruczek"', "repeated_variant", "variants.variant"),
        ('"Ten sam"', "repeated_text", "examples.text"),
        ('"https://a.pl/1"', "repeated_text", "examples.source_url"),
        ('"Ten sam"', "repeated_text", "examples.text"),
        ('"https://a.pl/2"', "repeated_text", "examples.source_url"),
        ('"Drugi"', "repeated_source_url", "examples.text"),
        ('"https://a.pl/3"', "repeated_source_url", "examples.source_url"),
        ('"Trzeci"', "repeated_source_url", "examples.text"),
        ('"https://a.pl/3"', "repeated_source_url", "examples.source_url"),
        ('"Bez adresu"', "missing_source_url", "examples.text"),
        ('"kot"', "form_from_definition", "attested_forms.form"),
    ]
    out = tmp_path / "00b"
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    source = RawSource(
        out, "obserwatorium_uw", summary["tables"]["obserwatorium_uw"]
    )
    cells = next(iter(source.records("records"))).cells
    (sense,) = json.loads(cells["senses"])
    fields = {f["label"]: f["text"] for f in sense["fields"]}
    assert fields["Odsyłacze"] == [
        {
            "level": "sense",
            "target": "lis",
            "target_homonym": "",
            "target_sense": "",
        }
    ]


def test_only_forms_of_examples_stay(tmp_path: Path) -> None:
    """A bold form of the definition moves aside; a broken one first."""
    example = '<b>kota</b> (<a href="https://a.pl/1">Źródło</a>)'
    records = [
        _listed(
            1,
            "kot",
            senses=[
                ("Definicja", "d", "d <b>kot</b> <b>kot,,a</b>"),
                ("Przykłady użycia", "x", example),
            ],
        )
    ]
    tables, _ = _export(tmp_path, records)
    assert [
        (r["example_index"], r["form"]) for r in tables["attested_forms"]
    ] == [("1", '"kota"')]
    assert [
        (r["item"], r["value"], r["defer_reason"])
        for r in tables["deferred/records_items"]
    ] == [
        ("", '"kot,,a"', "malformed_form"),
        ("", '"kot"', "form_from_definition"),
    ]
