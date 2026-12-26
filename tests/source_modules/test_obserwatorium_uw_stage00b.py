"""Stage 00b cleanup tests of the obserwatorium_uw source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DICTIONARY_COLUMNS_KEY,
)
from polmorfex.pipeline.singleton_lists import (
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATED_ROWS_KEY,
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    MISSING_REQUIRED_REASON,
    MULTI_ELEMENT_REASON,
    REQUIRED_COLUMNS_KEY,
    SPARSE_COLUMN_REASON,
    SPARSE_COLUMNS_KEY,
    UNWRAPPED_LABELLED_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers import (
    DEFINED,
    TWO,
    load_yaml_mapping,
    without_html,
    write_raw_jsonl,
)
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_uw_defers_sparse_and_missing_required(
    tmp_path: Path,
) -> None:
    """Defer UW rows with sparse fields or missing required cols."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    reason_label = "Informacja o przyczynie umieszczenia jednostki w słowniku"
    records = [
        {
            "headword": "kot",
            "fields": [{"label": "Odsyłacze", "text": "x", "html": "x"}],
            "senses": [
                {"fields": [{"label": "Definicja", "text": "d", "html": "d"}]}
            ],
            "tags": [{"label": "Derywat prosty"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "pies",
            "fields": [
                {"label": "Warianty", "text": "p", "html": "<p>p</p>"},
                {"label": reason_label, "text": "r", "html": "<p>r</p>"},
                {
                    "label": "Informacja gramatyczna",
                    "text": "g",
                    "html": "<p>g</p>",
                },
                {
                    "label": "Informacja o wartościowaniu",
                    "text": "v",
                    "html": "<p>v</p>",
                },
            ],
            "senses": [{"tags": [{"label": "pot."}]}],
            "tags": [{"label": "Derywat prosty"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "",
            "fields": [{"label": "Odsyłacze", "text": "x", "html": "x"}],
            "senses": [],
            "tags": [],
            "dataset": "obserwatorium_uw",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("obserwatorium_uw",),
        )
    )
    assert (result.records, result.deferred) == (1, TWO)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    for dropped in (
        "fields.Warianty.text",
        "fields.Warianty.html",
        f"fields.{reason_label}.text",
        f"fields.{reason_label}.html",
        "fields.Informacja gramatyczna.text",
        "fields.Informacja gramatyczna.html",
        "fields.Informacja o wartościowaniu.html",
        "senses.tags.label",
    ):
        assert dropped not in table["columns"]
        assert dropped in table[SPARSE_COLUMNS_KEY]
    assert "senses.tags" not in table["list_columns"]
    assert "tags" not in table["list_columns"]["senses"]
    assert table[REQUIRED_COLUMNS_KEY] == ["headword", "tags.label"]
    assert {"headword", "tags.label"} <= set(table["columns"])
    d_lines = (
        (out / "deferred" / "obserwatorium_uw" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_hdr = d_lines[0].split("\t")
    d_rows = [
        dict(zip(d_hdr, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    assert d_rows[0][DEFER_REASON_COLUMN] == SPARSE_COLUMN_REASON
    assert d_rows[1][DEFER_REASON_COLUMN] == MISSING_REQUIRED_REASON
    assert d_rows[1][DEFER_COLUMNS_COLUMN] == "headword,tags.label"
    read_back = list(
        RawSource(
            out,
            "obserwatorium_uw",
            summary["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert [json.loads(r.cells["headword"]) for r in read_back] == ["kot"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_uw_deduplicates_rows_and_drops_constant_dataset(
    tmp_path: Path,
) -> None:
    """Drop exact duplicate UW rows and constant dataset column."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    dup_rec: dict[str, Any] = {
        "headword": "uwu",
        "fields": [
            {
                "label": "Informacja o pochodzeniu jednostki",
                "text": "x",
                "html": "<p>x</p>",
            }
        ],
        "senses": DEFINED,
        "tags": [{"label": "Wykrzyknik"}],
        "dataset": "obserwatorium_uw",
    }
    records: list[dict[str, Any]] = [
        dup_rec,
        dict(dup_rec),
        {
            "headword": "szkiełkowiczka",
            "fields": [
                {
                    "label": "Informacja o pochodzeniu jednostki",
                    "text": "a",
                    "html": "<p>a</p>",
                }
            ],
            "senses": DEFINED,
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "szkiełkowiczka",
            "fields": [
                {
                    "label": "Informacja o pochodzeniu jednostki",
                    "text": "b",
                    "html": "<p>b</p>",
                }
            ],
            "senses": DEFINED,
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("obserwatorium_uw",),
        )
    )
    expected_rows = 3
    assert (result.records, result.deferred) == (expected_rows, 0)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    assert table[DEDUPLICATED_ROWS_KEY] == 1
    assert "dataset" not in table["columns"]
    assert table[CONSTANT_COLUMNS_KEY] == {"dataset": "obserwatorium_uw"}

    read_back = list(
        RawSource(
            out,
            "obserwatorium_uw",
            summary["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert [json.loads(r.cells["headword"]) for r in read_back] == [
        "uwu",
        "szkiełkowiczka",
        "szkiełkowiczka",
    ]
    assert all(r.cells["dataset"] == "obserwatorium_uw" for r in read_back)


@pytest.mark.usefixtures("unlisted")
def test_stage00b_uw_unwraps_senses_and_spreads_labelled_fields(
    tmp_path: Path,
) -> None:
    """Unwrap UW senses, spread labels, defer multi-sense and <10%."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    std_field = [
        {
            "label": "Informacja o pochodzeniu jednostki",
            "text": "x",
            "html": "<p>x</p>",
        }
    ]
    records: list[dict[str, Any]] = [
        {
            "headword": "uwu",
            "fields": std_field,
            "senses": DEFINED,
            "tags": [{"label": "Wykrzyknik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "kot",
            "fields": [
                {
                    "label": "Odsyłacze",
                    "text": "zob. uwu",
                    "html": "zob. <a>uwu</a>",
                }
            ],
            "senses": [
                {
                    "fields": [
                        {
                            "label": "Definicja",
                            "text": "zwierzę\ndomowe",
                            "html": "<p>zwierzę</p>",
                        },
                        {
                            "label": "Przykłady użycia",
                            "text": "Mam kota.",
                            "html": "<p>Mam kota.</p>",
                        },
                    ]
                }
            ],
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "dwuznaczne",
            "fields": std_field,
            "senses": [
                {
                    "fields": [
                        {"label": "Definicja", "text": "a", "html": "<p>a</p>"}
                    ]
                },
                {
                    "fields": [
                        {"label": "Definicja", "text": "b", "html": "<p>b</p>"}
                    ]
                },
            ],
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "rzadkie",
            "fields": std_field,
            "senses": [
                {
                    "fields": [
                        {
                            "label": "Definicja",
                            "text": "x",
                            "html": "<p>x</p>",
                        },
                        {"label": "Wymowa", "text": "w", "html": "<p>w</p>"},
                    ]
                }
            ],
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("obserwatorium_uw",),
        )
    )
    assert (result.records, result.deferred) == (TWO, TWO)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    assert table[UNWRAPPED_LABELLED_KEY] == {
        "senses.fields": [
            "Definicja",
            "Przykłady użycia",
            "Odsyłacze",
            "Warianty",
        ]
    }
    assert "senses.fields.label" not in table["columns"]
    assert "senses.fields.Definicja.text" in table["columns"]
    assert "senses.fields.Wymowa.text" not in table["columns"]
    assert "senses.fields.Wymowa.text" in table[SPARSE_COLUMNS_KEY]
    assert table["deferred_file"]["reasons"] == {
        MULTI_ELEMENT_REASON: 1,
        SPARSE_COLUMN_REASON: 1,
    }

    # The reader restores the 1-sense rows losslessly.
    read_back = list(
        RawSource(
            out,
            "obserwatorium_uw",
            summary["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert len(read_back) == TWO
    assert len(json.loads(read_back[0].cells["senses"])) == 1
    definition, examples = without_html(records[1]["senses"][0]["fields"])
    assert json.loads(read_back[1].cells["senses"]) == [
        {"fields": [definition, {**examples, "text": ["Mam kota."]}]}
    ]
    (reference,) = json.loads(read_back[1].cells["fields"])
    assert [item["target"] for item in reference["text"]] == ["uwu"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_uw_leaves_the_html_in_stage00a(
    tmp_path: Path,
) -> None:
    """Keep no UW ``.html`` column or table; references stay."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    records: list[dict[str, Any]] = [
        {
            "headword": "szkiełkowiczka",
            "fields": [
                {
                    "label": "Odsyłacze",
                    "text": "zob. szkło",
                    "html": '<p>zob. <a href="/h/szklo">szkło</a></p>',
                }
            ],
            "senses": [
                {
                    "fields": [
                        {
                            "label": "Definicja",
                            "text": "pierwsze znaczenie",
                            "html": "<p><em>pierwsze</em> znaczenie</p>",
                        }
                    ]
                }
            ],
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "szkiełkowiczka",
            "fields": [
                {
                    "label": "Informacja o pochodzeniu jednostki",
                    "text": "zob. ekran",
                    "html": '<p>zob. <a href="/h/ekran">ekran</a></p>',
                }
            ],
            "senses": [],
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "szkło",
            "fields": [
                {
                    "label": "Informacja o pochodzeniu jednostki",
                    "text": "x",
                    "html": "",
                }
            ],
            "senses": [
                {"fields": [{"label": "Definicja", "text": "d", "html": ""}]}
            ],
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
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
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    assert not any(c.endswith(".html") for c in table["columns"])
    assert "fields.Odsyłacze.text" not in table["columns"]
    assert "senses.fields.Definicja.text" in table["columns"]

    assert COMPANION_TABLES_KEY not in table
    directory = out / "obserwatorium_uw"
    assert not list(directory.glob("*html_fields*"))
    references = (directory / "references.tsv").read_text("utf-8")
    assert '"szkło"' in references
    assert not any(
        "<" in path.read_text("utf-8") for path in directory.glob("*.tsv")
    )


@pytest.mark.usefixtures("unlisted")
def test_stage00b_uw_normalizes_tags_label_dictionary(
    tmp_path: Path,
) -> None:
    """Encode UW ``tags.label`` elements via ``tags_labels.tsv``."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    std_field = [
        {
            "label": "Informacja o pochodzeniu jednostki",
            "text": "x",
            "html": "<p>x</p>",
        }
    ]
    records: list[dict[str, Any]] = [
        {
            "headword": "kot",
            "fields": std_field,
            "senses": DEFINED,
            "tags": [{"label": "Rzeczownik"}, {"label": "Derywat prosty"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "pies",
            "fields": std_field,
            "senses": DEFINED,
            "tags": [
                {"label": "Derywat prosty"},
                {"label": "Rzeczownik"},
                {"label": "Język potoczny"},
            ],
            "dataset": "obserwatorium_uw",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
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
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    dict_meta = table[DICTIONARY_COLUMNS_KEY]["tags.label"]
    expected_labels = 3
    assert dict_meta["path"] == "obserwatorium_uw/tags_labels.tsv"
    assert dict_meta["rows"] == expected_labels
    assert dict_meta["key_column"] == "label_id"
    assert dict_meta["value_column"] == "label"
    assert dict_meta["element_wise"] is True
    assert dict_meta["sorted"] is True
    assert "tags.label" in table["json_columns"]

    lines = (
        (out / "obserwatorium_uw" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert [r["tags.label"] for r in rows] == ["[1,2]", "[1,2,3]"]

    dict_lines = (
        (out / "obserwatorium_uw" / "tags_labels.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert dict_lines == [
        "label_id\tlabel",
        '1\t"Rzeczownik"',
        '2\t"Derywat prosty"',
        '3\t"Język potoczny"',
    ]

    # The reader restores sorted label lists.
    read_back = list(
        RawSource(
            out,
            "obserwatorium_uw",
            summary["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    expected_tags = [
        [{"label": "Rzeczownik"}, {"label": "Derywat prosty"}],
        [
            {"label": "Rzeczownik"},
            {"label": "Derywat prosty"},
            {"label": "Język potoczny"},
        ],
    ]
    for rec, expected in zip(read_back, expected_tags, strict=True):
        assert json.loads(rec.cells["tags"]) == expected


@pytest.mark.usefixtures("unlisted")
def test_stage00b_uw_redirects_and_noise_cleanup(tmp_path: Path) -> None:
    """Split UW redirects, share tags dictionary, and strip noise."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    records: list[dict[str, Any]] = [
        {
            "headword": "odsyłacz",
            "fields": [
                {
                    "label": "Odsyłacze",
                    "text": "zob. hasło\u200b",
                    "html": "<p>zob.\r\nhasło\xad</p>",
                }
            ],
            "senses": [],
            "tags": [{"label": "Odsyłacz"}, {"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "prolifer",
            "fields": [
                {
                    "label": "Hasło opublikowane",
                    "text": "2026",
                    "html": "",
                }
            ],
            "senses": DEFINED,
            "tags": [{"label": "Rzeczownik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "hasło",
            "fields": [
                {
                    "label": "Hasło opublikowane",
                    "text": "2026",
                    "html": "",
                }
            ],
            "senses": [
                {
                    "fields": [
                        {
                            "label": "Definicja",
                            "text": "znaczenie\ufeff",
                            "html": "<p>znaczenie\rkoniec</p>",
                        }
                    ],
                    "tags": [],
                }
            ],
            "tags": [{"label": "Rzeczownik"}, {"label": "Odsyłacz"}],
            "dataset": "obserwatorium_uw",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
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
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    tables = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]
    assert tables["records"]["rows"] == TWO
    assert tables["redirects"]["rows"] == 1
    assert tables["redirects"]["columns"] == [
        "headword",
        "homonym",
        "target",
        "target_homonym",
        "tags.label",
    ]
    raw = RawSource(
        out, "obserwatorium_uw", summary["tables"]["obserwatorium_uw"]
    )
    rec_back = list(raw.records("records"))
    red_back = list(raw.records("redirects"))
    assert [json.loads(r.cells["headword"]) for r in rec_back] == [
        "prolifer",
        "hasło",
    ]
    assert rec_back[0].cells["fields"] == ""
    assert json.loads(rec_back[1].cells["senses"])[0]["fields"][0] == {
        "label": "Definicja",
        "text": "znaczenie",
    }
    target = {"target": "hasło", "target_homonym": ""}
    assert json.loads(red_back[0].cells["fields"]) == [
        {"label": "Odsyłacze", "text": [target]}
    ]
    assert "senses" not in red_back[0].cells
    assert json.loads(red_back[0].cells["tags"]) == [
        {"label": "Odsyłacz"},
        {"label": "Rzeczownik"},
    ]
    assert json.loads(rec_back[1].cells["tags"]) == [
        {"label": "Odsyłacz"},
        {"label": "Rzeczownik"},
    ]
