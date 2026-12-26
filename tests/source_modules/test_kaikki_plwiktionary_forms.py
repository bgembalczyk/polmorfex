"""Stage 00b forms cleanup tests of the kaikki_plwiktionary source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DEDUPLICATED_LISTS_KEY,
    DERIVED_FORMS_SENSE_INDEX_KEY,
    DICTIONARY_COLUMNS_KEY,
)
from polmorfex.pipeline.singleton_lists import (
    AMBIGUOUS_MAPPED_REASON,
    CONSTANT_COLUMNS_KEY,
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    FILTERED_VALUES_KEY,
    MAPPED_COLUMNS_KEY,
    MISSING_REQUIRED_REASON,
    MULTI_ELEMENT_REASON,
    NON_CONSTANT_REASON,
    REQUIRED_COLUMNS_KEY,
    SHAPE_CONSTANT_COLUMNS_KEY,
    SPARSE_COLUMN_REASON,
    SPARSE_COLUMNS_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers import TWO, load_yaml_mapping, write_raw_jsonl
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_sparse_deferral_for_kaikki_pl(tmp_path: Path) -> None:
    """Defer sparse, missing-required and non-constant PL rows."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    pl_raw = tmp_path / "raw_pl"
    pl_out = tmp_path / "out_pl"
    std_cat = {
        "name": "Polski (indeks)",
        "kind": "other",
        "source": "w",
        "orig": "polski (indeks)",
        "parents": [],
    }
    write_raw_jsonl(
        pl_raw,
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        [
            {
                "word": "kot",
                "pos_title": "rzeczownik",
                "categories": [std_cat],
                "forms": [{"form": "kota"}],
                "senses": [{"glosses": ["zwierzę"]}],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "pies",
                "pos_title": "rzeczownik",
                "categories": [std_cat],
                "forms": [{"form": "psa", "raw_tags": ["pot."]}],
                "raw_tags": ["dokonana"],
                "senses": [
                    {
                        "glosses": ["zwierzę"],
                        "form_of": [{"word": "pies"}],
                        "raw_tags": ["stpol."],
                    }
                ],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "lis",
                "categories": [std_cat],
                "forms": [{"form": "lisa"}],
                "senses": [{"glosses": ["zwierzę"]}],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "wilk",
                "pos_title": "przysłowie polskie",
                "categories": [
                    {
                        "name": "Polskie przysłowia",
                        "kind": "other",
                        "source": "w",
                    },
                    std_cat,
                ],
                "forms": [{"form": "wilka"}],
                "senses": [{"glosses": ["zwierzę"]}],
                "dataset": "kaikki_plwiktionary",
            },
        ],
        json_columns=[
            "word",
            "pos_title",
            "categories",
            "forms",
            "raw_tags",
            "senses",
        ],
    )
    pl_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=pl_raw,
            sources_dir=sources,
            output_dir=pl_out,
            sources=("kaikki_plwiktionary",),
        )
    )
    expected_deferred = 3
    assert pl_res.records == 1
    assert pl_res.deferred == expected_deferred
    pl_sum = load_yaml_mapping((pl_out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = pl_sum["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    for dropped in (
        "categories.parents",
        "forms.raw_tags",
        "raw_tags",
        "senses.raw_tags",
        "senses.form_of.word",
        "senses.categories.parents",
        "senses.categories.orig",
    ):
        assert dropped not in pl_tbl["columns"]
        assert dropped in pl_tbl[SPARSE_COLUMNS_KEY]
    for const_col in (
        "categories.name",
        "categories.kind",
        "categories.source",
        "categories.orig",
    ):
        assert const_col not in pl_tbl["columns"]
        assert const_col in pl_tbl[CONSTANT_COLUMNS_KEY]
    assert "senses.form_of" not in pl_tbl["list_columns"]
    assert "form_of" not in pl_tbl["list_columns"]["senses"]
    assert pl_tbl[REQUIRED_COLUMNS_KEY] == ["pos_title"]
    assert "pos_title" in pl_tbl["columns"]
    pl_def = (
        (pl_out / "deferred" / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    pl_dhdr = pl_def[0].split("\t")
    pl_drows = [
        dict(zip(pl_dhdr, ln.split("\t"), strict=True)) for ln in pl_def[1:]
    ]
    assert [row["word"] for row in pl_drows] == ['"pies"', '"lis"', '"wilk"']
    assert pl_drows[0][DEFER_REASON_COLUMN] == SPARSE_COLUMN_REASON
    assert pl_drows[0][DEFER_COLUMNS_COLUMN] == (
        "forms.raw_tags,raw_tags,senses.raw_tags,senses.form_of.word"
    )
    assert pl_drows[1][DEFER_REASON_COLUMN] == MISSING_REQUIRED_REASON
    assert pl_drows[1][DEFER_COLUMNS_COLUMN] == "pos_title"
    assert pl_drows[2][DEFER_REASON_COLUMN] == NON_CONSTANT_REASON
    assert pl_drows[2][DEFER_COLUMNS_COLUMN] == (
        "categories.name,categories.kind,categories.source,categories.orig"
    )
    pl_back = list(
        RawSource(
            pl_out,
            "kaikki_plwiktionary",
            pl_sum["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert len(pl_back) == 1
    assert json.loads(pl_back[0].cells["word"]) == "kot"
    assert json.loads(pl_back[0].cells["categories"]) == [
        {
            "name": "Polski (indeks)",
            "kind": "other",
            "source": "w",
            "orig": "polski (indeks)",
        }
    ]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_drops_redundant_columns_losslessly(
    tmp_path: Path,
) -> None:
    """Drop dataset, pos and sense-category kind/source losslessly."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["zwierzę"],
                    "categories": [
                        {
                            "name": "Język polski",
                            "kind": "other",
                            "source": "w",
                        },
                        {
                            "name": "Ssaki",
                            "kind": "other",
                            "source": "w",
                        },
                    ],
                },
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "pies",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [{"glosses": ["zwierzę"]}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "biec",
            "pos": "verb",
            "pos_title": "czasownik",
            "senses": [{"glosses": ["poruszać się szybko"]}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "konflikt",
            "pos": "adj",
            "pos_title": "rzeczownik",
            "senses": [{"glosses": ["sprzeczny pos"]}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "inny_kind",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["zły kind"],
                    "categories": [
                        {"name": "Kat", "kind": "pos", "source": "w"}
                    ],
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "senses"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    expected_active = 3
    assert (result.records, result.deferred) == (expected_active, TWO)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    for dropped in (
        "dataset",
        "pos",
        "senses.categories.kind",
        "senses.categories.source",
    ):
        assert dropped not in table["columns"]
        assert dropped not in table["json_columns"]
    assert table[CONSTANT_COLUMNS_KEY]["dataset"] == "kaikki_plwiktionary"
    assert table[MAPPED_COLUMNS_KEY] == {
        "pos": {
            "source": "pos_title",
            "mapping": {
                '"czasownik"': '"verb"',
                '"rzeczownik"': '"noun"',
            },
        }
    }
    assert table[SHAPE_CONSTANT_COLUMNS_KEY] == {
        "senses.categories.kind": {
            "template": "senses.categories.name",
            "value": "other",
        },
        "senses.categories.source": {
            "template": "senses.categories.name",
            "value": "w",
        },
    }
    assert table["deferred_file"]["reasons"] == {
        AMBIGUOUS_MAPPED_REASON: 1,
        NON_CONSTANT_REASON: 1,
    }

    # The reader restores dataset, pos, and full categories losslessly.
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert len(read_back) == expected_active
    for rec, expected in zip(
        read_back, records[:expected_active], strict=True
    ):
        assert rec.cells["dataset"] == "kaikki_plwiktionary"
        assert json.loads(rec.cells["pos"]) == expected["pos"]
        assert json.loads(rec.cells["senses"]) == expected["senses"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_unwraps_senses_and_glosses(
    tmp_path: Path,
) -> None:
    """Unwrap single-sense Kaikki PL rows and defer multi-sense rows."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["zwierzę domowe"],
                    "sense_index": "1.1",
                    "id": "pl-kot-pl-noun-AbCdEf12",
                    "topics": ["zoology"],
                    "tags": ["animate"],
                    "categories": [
                        {"name": "Ssaki", "kind": "other", "source": "w"}
                    ],
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "pies",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["zwierzę"],
                    "sense_index": "1.1",
                    "id": "pl-pies-pl-noun-ZyXwVu98",
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "zamek",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {"glosses": ["budowla"], "sense_index": "1.1"},
                {"glosses": ["zamknięcie"], "sense_index": "1.2"},
            ],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "senses"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    assert (result.records, result.deferred) == (TWO, 1)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    for col in (
        "senses.glosses",
        "senses.sense_index",
        "senses.id",
        "senses.topics",
        "senses.tags",
        "senses.categories.name",
    ):
        assert col in table[UNWRAPPED_LISTS_KEY]
    assert "senses.categories.kind" not in table[UNWRAPPED_LISTS_KEY]
    assert table[UNWRAPPED_LIST_DEPTHS_KEY] == {"senses.glosses": TWO}

    lines = (
        (out / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert rows[0]["senses.glosses"] == '"zwierzę domowe"'
    assert rows[0]["senses.sense_index"] == ""
    assert "senses.categories.name" not in rows[0]
    assert rows[0]["senses.id.hash"] == '"AbCdEf12"'
    assert rows[1]["senses.id.hash"] == '"ZyXwVu98"'
    assert rows[1]["senses.glosses"] == '"zwierzę"'
    assert rows[1]["senses.topics"] == ""
    assert "senses.categories.name" not in rows[1]

    d_lines = (
        (out / "deferred" / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_row = dict(
        zip(d_lines[0].split("\t"), d_lines[1].split("\t"), strict=True)
    )
    assert d_row["word"] == '"zamek"'
    assert d_row[DEFER_REASON_COLUMN] == MULTI_ELEMENT_REASON
    assert d_row["senses.glosses"] == '[["budowla"],["zamknięcie"]]'

    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert len(read_back) == TWO
    assert json.loads(read_back[0].cells["senses"]) == records[0]["senses"]
    assert json.loads(read_back[1].cells["senses"]) == records[1]["senses"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_collapses_uniform_forms_sense_index(
    tmp_path: Path,
) -> None:
    """Collapse uniform ``forms.sense_index`` lists and keep mixed."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "forms": [
                {"form": "kota", "sense_index": "1.1", "tags": ["genitive"]},
                {"form": "koty", "sense_index": "1.1", "tags": ["plural"]},
            ],
            "senses": [{"glosses": ["zwierzę"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "pies",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "forms": [
                {"form": "psa", "tags": ["genitive"]},
                {"form": "psy", "tags": ["plural"]},
            ],
            "senses": [{"glosses": ["zwierzę"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "zamek",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "forms": [
                {"form": "zamku", "sense_index": "1.2", "tags": ["genitive"]},
                {"form": "zamka", "sense_index": "1.2", "tags": ["genitive"]},
            ],
            "senses": [{"glosses": ["budowla"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "forms", "senses"],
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
    table = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert table[DERIVED_FORMS_SENSE_INDEX_KEY]["matched_rows"] == 1
    assert (
        table[DERIVED_FORMS_SENSE_INDEX_KEY]["exceptions_file"]["rows"] == TWO
    )
    assert "forms.sense_index" not in table["columns"]

    exc_lines = (
        (out / "kaikki_plwiktionary" / "forms_sense_index_exceptions.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert exc_lines[1:] == ["2\t", '3\t"1.2"']

    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["forms"]) == expected["forms"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_deduplicates_forms_and_related(
    tmp_path: Path,
) -> None:
    """Deduplicate exact duplicate forms/related items keeping order."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "czytać",
            "pos": "verb",
            "pos_title": "czasownik",
            "forms": [
                {
                    "form": "poczytam",
                    "tags": ["singular", "future"],
                    "sense_index": "1.1",
                },
                {
                    "form": "poczytam",
                    "tags": ["singular", "future"],
                    "sense_index": "1.1",
                },
                {
                    "form": "poczytam",
                    "tags": ["singular", "future"],
                    "sense_index": "1.1, 1.2",
                },
                {
                    "form": "czytam",
                    "tags": ["singular", "present"],
                    "sense_index": "1.1",
                },
            ],
            "related": [
                {"word": "czytanie", "sense_index": "1.1", "tags": ["noun"]},
                {"word": "czytanie", "sense_index": "1.1", "tags": ["noun"]},
                {"word": "czytanie", "sense_index": "1.1", "tags": ["gerund"]},
                {"word": "czytelnik", "sense_index": "1.1"},
            ],
            "senses": [{"glosses": ["odbierać tekst"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=[
            "word",
            "pos",
            "pos_title",
            "forms",
            "related",
            "senses",
        ],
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
    table = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert table[DEDUPLICATED_LISTS_KEY] == {
        "forms": {
            "columns": ["forms.form", "forms.tags", "forms.sense_index"],
            "affected_rows": 1,
            "removed_items": 1,
        },
        "related": {
            "columns": [
                "related.word",
                "related.sense_index",
                "related.tags",
            ],
            "affected_rows": 1,
            "removed_items": 1,
        },
    }

    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["forms"]) == [
        records[0]["forms"][0],
        # A list of ranges covering the row sense is not restored.
        {**records[0]["forms"][2], "sense_index": "1.1"},
        records[0]["forms"][3],
    ]
    # Untagged phrases are restored before the other related words.
    assert json.loads(read_back[0].cells["related"]) == [
        records[0]["related"][3],
        records[0]["related"][0],
        records[0]["related"][2],
    ]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_strips_technical_categories(
    tmp_path: Path,
) -> None:
    """Strip technical PL categories while keeping linguistic ones."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    tech_cats = [
        {
            "name": "Cudzysłowy w parametrze „hasło”",
            "kind": "other",
            "source": "w",
        },
        {
            "name": "Hasła wymagające uzupełnienia źródeł",
            "kind": "other",
            "source": "w",
        },
        {
            "name": "Nieznany region",
            "kind": "other",
            "source": "w",
        },
        {
            "name": "Zerwane miękkie przekierowania",
            "kind": "other",
            "source": "w",
        },
    ]
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["zwierzę"],
                    "sense_index": "1.1",
                    "categories": [
                        *tech_cats,
                        {"name": "Ssaki", "kind": "other", "source": "w"},
                    ],
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "pies",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["zwierzę"],
                    "sense_index": "1.1",
                    "categories": tech_cats,
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "zamek",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "senses": [
                {
                    "glosses": ["budowla"],
                    "sense_index": "1.1",
                    "categories": tech_cats,
                },
                {"glosses": ["zamknięcie"], "sense_index": "1.2"},
            ],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "senses"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    assert (result.records, result.deferred) == (TWO, 1)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert table[FILTERED_VALUES_KEY] == {
        "senses.categories.name": [
            "Cudzysłowy w parametrze „hasło”",
            "Hasła wymagające uzupełnienia źródeł",
            "Nieznany region",
            "Zerwane miękkie przekierowania",
        ]
    }
    assert table[COMPANION_TABLES_KEY]["records_categories"]["rows"] == 1
    assert "senses.categories.name" not in table["columns"]
    cat_lines = (
        (out / "kaikki_plwiktionary" / "records_categories.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert cat_lines == ["record_row\tcategory", '1\t"Ssaki"']

    d_lines = (
        (out / "deferred" / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_row = dict(
        zip(d_lines[0].split("\t"), d_lines[1].split("\t"), strict=True)
    )
    assert "Zerwane miękkie przekierowania" in d_row["senses.categories.name"]

    # The reader reconstructs categories with matching kind/source.
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["senses"])[0]["categories"] == [
        {"name": "Ssaki", "kind": "other", "source": "w"}
    ]
    assert "categories" not in json.loads(read_back[1].cells["senses"])[0]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_normalizes_forms_tags_dictionary(
    tmp_path: Path,
) -> None:
    """Normalize Kaikki PL ``forms.tags`` into a lookup TSV."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "forms": [
                {"form": "kota", "tags": ["genitive"], "sense_index": "1.1"},
                {"form": "koty", "tags": ["plural"], "sense_index": "1.1"},
            ],
            "senses": [{"glosses": ["zwierzę"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "pies",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "forms": [
                {"form": "psa", "tags": ["genitive"], "sense_index": "1.1"},
                {"form": "psa", "tags": ["genitive"], "sense_index": "1.1"},
                {"form": "psy", "tags": ["plural"], "sense_index": "1.1"},
            ],
            "senses": [{"glosses": ["zwierzę"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "forms", "senses"],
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
    table = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    dict_meta = table[DICTIONARY_COLUMNS_KEY]["forms.tags"]
    assert dict_meta["path"] == "kaikki_plwiktionary/forms_tags_schemas.tsv"
    # After dedup both rows share schema 1.
    assert dict_meta["rows"] == 1
    assert "forms.tags" not in table["json_columns"]

    lines = (
        (out / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert [r["forms.tags"] for r in rows] == ["1", "1"]

    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["forms"]) == records[0]["forms"]
    assert json.loads(read_back[1].cells["forms"]) == [
        records[1]["forms"][0],
        records[1]["forms"][2],
    ]
