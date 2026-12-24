"""Tests of the one-value-per-cell UW tables of Stages 00b and 00c."""

from typing import TYPE_CHECKING, Any

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.normalized_words.registry import normalize_words
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource, extract_words
from tests.test_helpers import (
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
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("obserwatorium_uw",),
        )
    )
    tables = {}
    for path in (out / "obserwatorium_uw").glob("[!s]*.tsv"):
        header, *lines = path.read_text("utf-8").splitlines()
        names = split_tsv_line(header + "\n")
        tables[path.stem] = [
            dict(zip(names, split_tsv_line(line + "\n"), strict=True))
            for line in lines
        ]
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    extracted = tmp_path / "words"
    extracted.mkdir()
    words = extract_words(
        RawSource(
            out, "obserwatorium_uw", summary["tables"]["obserwatorium_uw"]
        ),
        extracted,
    )
    entries = {}
    for entry, _ in normalize_words("obserwatorium_uw", words):
        entries[entry.form or entry.analyses[0].form] = entry
    return tables, entries


def _references(
    tables: dict[str, list[dict[str, str]]],
) -> list[tuple[str, ...]]:
    return [
        (
            row["target"],
            row["target_homonym"],
            row["target_sense"],
            row["label"],
        )
        for row in tables["references"]
    ]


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
        ],
    )
    assert _references(tables) == [
        ('"ten uczuć, gdy"', "", "", ""),
        ('"urlop psi"', "", "", ""),
        ('"as"', "II", "2", ""),
        ('"cyberchondryk"', "", "", '"cyberhondryk"'),
        ('"kultura dej"', "", "", ""),
        ('"bank żywności"', "", "", ""),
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
    assert _references(tables) == [('"leming"', "", "", "")]
    assert tables["references"][0]["level"] == "entry"
    fields = dict(entries["kot"].fields)
    assert fields["Informacje dodatkowe"] == sentence
    assert "Informacje pozajęzykowe" not in fields


def test_variants_keep_notes_apart(tmp_path: Path) -> None:
    """A remark is no variant; known phrases with commas stay whole."""
    text = (
        "sorry, mamy taki klimat; sheee(...s)sh (np. a, b)\n"
        "Wariant jest niezgodny z polską normą."
    )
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
    assert [(r["variant"], r["note"]) for r in tables["variants"]] == [
        ('"sorry, mamy taki klimat"', ""),
        ('"sheee(...s)sh (np. a, b)"', ""),
        ("", '"Wariant jest niezgodny z polską normą."'),
    ]
    assert [r.other for r in entries["kot"].relations] == [
        "sorry, mamy taki klimat",
        "sheeesh",
    ]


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
