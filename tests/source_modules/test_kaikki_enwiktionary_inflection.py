"""Stage 00b inflection tests of the kaikki_enwiktionary source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DICTIONARY_COLUMNS_KEY,
)
from polmorfex.pipeline.form_headers import FORM_HEADERS_KEY
from polmorfex.pipeline.inflected_cleanup import DERIVED_HEAD_TEMPLATES_KEY
from polmorfex.pipeline.kaikki_en_cleanup import (
    INFLECTION_TEMPLATE_KEY,
)
from polmorfex.pipeline.singleton_lists import (
    CONSTANT_COLUMNS_KEY,
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    SELF_FORM_OF_REASON,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.test_helpers import (
    TWO,
    adecl_paradigm,
    load_yaml_mapping,
    write_raw_jsonl,
)
from tests.test_helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_extracts_form_table_headers(
    tmp_path: Path,
) -> None:
    """Extract standard and non-standard form headers losslessly."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    std_forms = [
        {
            "form": "no-table-tags",
            "source": "declension",
            "tags": ["table-tags"],
        },
        {
            "form": "pl-decl-noun-m-in",
            "source": "declension",
            "tags": ["inflection-template"],
        },
        {
            "form": "domu",
            "source": "declension",
            "tags": ["genitive", "singular"],
        },
    ]
    nonstd_forms = [
        {
            "form": "imperfective",
            "source": "conjugation",
            "tags": ["table-tags"],
        },
        {
            "form": "l",
            "source": "conjugation",
            "tags": ["inflection-template"],
        },
        {
            "form": "V",
            "source": "conjugation",
            "tags": ["class"],
        },
        {
            "form": "klęczę",
            "source": "conjugation",
            "tags": ["first-person", "present", "singular"],
        },
    ]
    no_hdr_forms = [
        {
            "form": "kota",
            "source": "declension",
            "tags": ["genitive", "singular"],
        },
    ]
    records: list[dict[str, Any]] = [
        {
            "word": "dom",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "inflection_templates": [
                {"name": "pl-decl-noun-m-in", "args": {}}
            ],
            "forms": std_forms,
            "senses": [
                {
                    "tags": ["inanimate", "masculine"],
                    "id": "en-dom-pl-noun-AbCdEf19",
                    "categories": [{"name": "Polish nouns"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "klęczeć",
            "pos": "verb",
            "head_templates": [{"name": "pl-verb", "args": {"1": "impf"}}],
            "forms": nonstd_forms,
            "senses": [
                {
                    "tags": ["imperfective"],
                    "id": "en-klęczeć-pl-verb-AbCdEf20",
                    "categories": [{"name": "Polish verbs"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "kot",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-anml"}}],
            "inflection_templates": [
                {"name": "pl-decl-noun-m-anml", "args": {}}
            ],
            "forms": no_hdr_forms,
            "senses": [
                {
                    "tags": ["animate", "masculine", "animal-not-person"],
                    "id": "en-kot-pl-noun-AbCdEf21",
                    "categories": [{"name": "Polish nouns"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=[
            "word",
            "pos",
            "head_templates",
            "inflection_templates",
            "forms",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    expected_rows = 3
    assert (result.records, result.deferred) == (expected_rows, 0)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    hdr_meta = table[FORM_HEADERS_KEY]
    assert hdr_meta["path"] == "kaikki_enwiktionary/form_table_headers.tsv"
    assert hdr_meta["standard_rows"] == 1
    assert hdr_meta["affected_rows"] == TWO

    # The active TSV omits technical headers.
    tsv_text = (out / "kaikki_enwiktionary" / "records.tsv").read_text("utf-8")
    assert "no-table-tags" not in tsv_text
    assert "table-tags" not in tsv_text
    assert "inflection-template" not in tsv_text
    assert '"class"' not in tsv_text

    # Stage 00c reconstructs every row's forms list losslessly.
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["forms"]) == std_forms
    assert json.loads(read_back[1].cells["forms"]) == nonstd_forms
    assert json.loads(read_back[2].cells["forms"]) == no_hdr_forms


def test_stage00b_kaikki_en_self_links_and_inflected_categories(
    tmp_path: Path,
) -> None:
    """Defer self-referential forms and split sparse inflected cats."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "bąk",
            "pos": "noun",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            "senses": [
                {
                    "tags": ["form-of", "genitive", "plural"],
                    "id": "en-bąk-pl-noun-AbCdEf22",
                    "categories": [
                        {"name": "Forms linking to themselves"},
                        {"name": "Pages with 1 entry"},
                    ],
                    "form_of": [{"word": "bąk"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "kota",
            "pos": "noun",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            "senses": [
                {
                    "tags": ["form-of", "genitive", "singular"],
                    "id": "en-kota-pl-noun-AbCdEf23",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "kot"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "kocie",
            "pos": "noun",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            "senses": [
                {
                    "tags": ["form-of", "singular", "vocative"],
                    "id": "en-kocie-pl-noun-AbCdEf24",
                    "categories": [
                        {"name": "Pages with 2 entries"},
                        {"name": "Greater Poland Polish"},
                    ],
                    "form_of": [{"word": "kot"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=["word", "pos", "head_templates", "senses"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    assert (result.records, result.deferred) == (TWO, 1)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    file_tables = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]
    # Self-referential row deferred with original categories intact.
    rec_tbl = file_tables["records"]
    assert rec_tbl["deferred_file"]["reasons"] == {SELF_FORM_OF_REASON: 1}
    d_lines = (
        (out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_row = dict(
        zip(d_lines[0].split("\t"), d_lines[1].split("\t"), strict=True)
    )
    assert d_row[DEFER_REASON_COLUMN] == SELF_FORM_OF_REASON
    assert d_row[DEFER_COLUMNS_COLUMN] == "word,senses.form_of.word"
    assert "Forms linking to themselves" in d_row["senses.categories.name"]

    # Inflected forms omit senses.categories.name; 1 row in sidecar.
    inf_tbl = file_tables["inflected_forms"]
    assert "senses.categories.name" not in inf_tbl["columns"]
    cat_meta = inf_tbl[COMPANION_TABLES_KEY]["inflected_forms_categories"]
    expected_cat_path = "kaikki_enwiktionary/inflected_forms_categories.tsv"
    assert cat_meta["path"] == expected_cat_path
    assert cat_meta["rows"] == 1
    assert cat_meta["key_column"] == "inflected_row"

    # Stage 00c restores categories for both rows seamlessly.
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("inflected_forms")
    )
    assert json.loads(read_back[0].cells["senses"])[0]["categories"] == []
    assert json.loads(read_back[1].cells["senses"])[0]["categories"] == [
        {"name": "Greater Poland Polish"}
    ]


def test_stage00b_kaikki_en_normalizes_inflected_forms_schema(
    tmp_path: Path,
) -> None:
    """Reduce inflected_forms.tsv to 5 columns with lossless 00c."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kocie",
            "pos": "noun",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            "senses": [
                {
                    "tags": ["form-of", "locative", "singular"],
                    "id": "en-kocie-pl-noun--TTbWCRy",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "kot"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "lepszą",
            "pos": "adj",
            "head_templates": [
                {
                    "name": "head",
                    "args": {"1": "pl", "2": "comparative adjective form"},
                }
            ],
            "senses": [
                {
                    "tags": ["accusative", "feminine", "form-of", "singular"],
                    "id": "en-lepszą-pl-adj-AbCdEf25",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "lepszy"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "pisząc",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "cont-adv"}}
            ],
            "senses": [
                {
                    "tags": [
                        "adverbial",
                        "contemporary",
                        "form-of",
                        "participle",
                    ],
                    "id": "en-pisząc-pl-verb-AbCdEf26",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "pisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "napisawszy",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "ant-adv"}}
            ],
            "senses": [
                {
                    "tags": [
                        "adverbial",
                        "anterior",
                        "form-of",
                        "participle",
                    ],
                    "id": "en-napisawszy-pl-verb-AbCdEf27",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "napisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "piszący",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "act"}}
            ],
            "senses": [
                {
                    "tags": ["active", "adjectival", "form-of", "participle"],
                    "id": "en-piszący-pl-verb-AbCdEf28",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "pisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "pisany",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "pass"}}
            ],
            "senses": [
                {
                    "tags": ["adjectival", "form-of", "participle", "passive"],
                    "id": "en-pisany-pl-verb-AbCdEf29",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "pisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "czytając",
            "pos": "verb",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "verb form"}}
            ],
            "senses": [
                {
                    "tags": [
                        "adverbial",
                        "contemporary",
                        "form-of",
                        "participle",
                    ],
                    "id": "en-czytając-pl-verb-AbCdEf30",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "czytać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=["word", "pos", "head_templates", "senses"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    assert (result.records, result.deferred) == (len(records), 0)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    inf_tbl = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"][
        "inflected_forms"
    ]
    assert inf_tbl["columns"] == [
        "word",
        "pos",
        "senses.form_of.word",
        "senses.tags",
        "senses.id.hash",
    ]
    assert inf_tbl[CONSTANT_COLUMNS_KEY] == {"dataset": "kaikki_enwiktionary"}
    tags_meta = inf_tbl[DICTIONARY_COLUMNS_KEY]["senses.tags"]
    assert (
        tags_meta["path"]
        == "kaikki_enwiktionary/inflected_forms_tags_schemas.tsv"
    )
    assert tags_meta["implicit_tag"] == "form-of"
    assert tags_meta["sorted"] is True
    # Shared tag schema for pisząc and czytając -> 6 unique schemas.
    expected_schemas = 6
    assert tags_meta["rows"] == expected_schemas
    schemas_text = (
        out / "kaikki_enwiktionary" / "inflected_forms_tags_schemas.tsv"
    ).read_text("utf-8")
    assert "form-of" not in schemas_text

    head_meta = inf_tbl[DERIVED_HEAD_TEMPLATES_KEY]
    expected_matched = 5
    assert head_meta["matched_rows"] == expected_matched
    assert head_meta["exceptions_file"]["rows"] == TWO

    # Stage 00c restores head_templates, senses.tags order, dataset.
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("inflected_forms")
    )
    assert len(read_back) == len(records)
    for rec, orig in zip(read_back, records, strict=True):
        assert rec.cells["dataset"] == "kaikki_enwiktionary"
        assert (
            json.loads(rec.cells["head_templates"]) == orig["head_templates"]
        )
        got_sense = json.loads(rec.cells["senses"])[0]
        assert got_sense["tags"] == orig["senses"][0]["tags"]
        assert got_sense["form_of"] == orig["senses"][0]["form_of"]
        assert got_sense["id"] == orig["senses"][0]["id"]
        assert got_sense["categories"] == []


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_conjugation_headers_and_stage2_cleanup(
    tmp_path: Path,
) -> None:
    """Verify conjugation default headers, scalar tags, helpers."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    std_conj_forms = [
        {
            "form": "imperfective",
            "source": "conjugation",
            "tags": ["table-tags"],
        },
        {
            "form": "l",
            "source": "conjugation",
            "tags": ["inflection-template"],
        },
        {
            "form": "piszę",
            "source": "conjugation",
            "tags": ["first-person", "present", "singular"],
        },
    ]
    exc_conj_forms = [
        {
            "form": "no-table-tags",
            "source": "conjugation",
            "tags": ["table-tags"],
        },
        {
            "form": "l-self",
            "source": "conjugation",
            "tags": ["inflection-template"],
        },
        {
            "form": "taje",
            "source": "conjugation",
            "tags": ["present", "singular", "third-person"],
        },
    ]
    alt_only_forms = [
        {
            "form": "siedzieć",
            "tags": ["alternative"],
        },
    ]
    records: list[dict[str, Any]] = [
        {
            "word": "pisać",
            "pos": "verb",
            "head_templates": [{"name": "pl-verb", "args": {"1": "impf"}}],
            "forms": std_conj_forms,
            "etymology_templates": [
                {"name": "lg", "args": {"1": "pl"}},
                {"name": "glossary", "args": {"1": "x"}},
                {"name": "nonlemma", "args": {"1": "y"}},
                {"name": "inh", "args": {"1": "pl", "2": "zlw-opl"}},
            ],
            "senses": [
                {
                    "tags": ["imperfective"],
                    "id": "en-pisać-pl-verb-AbCdEf31",
                    "categories": [{"name": "Polish verbs"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "tajać",
            "pos": "verb",
            "head_templates": [{"name": "pl-verb", "args": {"1": "impf"}}],
            "forms": exc_conj_forms,
            "senses": [
                {
                    "tags": ["imperfective"],
                    "id": "en-tajać-pl-verb-AbCdEf32",
                    "categories": [{"name": "Polish verbs"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "chodzić",
            "pos": "verb",
            "head_templates": [{"name": "pl-verb", "args": {"1": "impf"}}],
            "forms": alt_only_forms,
            "senses": [
                {
                    "tags": ["imperfective"],
                    "id": "en-chodzić-pl-verb-AbCdEf33",
                    "categories": [{"name": "Polish verbs"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=[
            "word",
            "pos",
            "head_templates",
            "forms",
            "etymology_templates",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    rec_tbl = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"][
        "records"
    ]
    hdr_meta = rec_tbl[FORM_HEADERS_KEY]
    assert hdr_meta["standard_rows"] == 1
    assert hdr_meta["affected_rows"] == TWO
    hdr_lines = (
        (out / "kaikki_enwiktionary" / "form_table_headers.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr_cols = hdr_lines[0].split("\t")
    assert hdr_cols == ["record_row", "form_index", "form", "source", "tags"]
    hdr_rows = [
        dict(zip(hdr_cols, ln.split("\t"), strict=True))
        for ln in hdr_lines[1:]
    ]
    assert [r["tags"] for r in hdr_rows] == [
        '"table-tags"',
        '"inflection-template"',
        "",
    ]
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["forms"]) == std_conj_forms
    assert json.loads(read_back[1].cells["forms"]) == exc_conj_forms
    assert json.loads(read_back[2].cells["forms"]) == alt_only_forms
    assert json.loads(read_back[0].cells["etymology_templates"]) == [
        {"name": "inh", "args": {"1": "pl", "2": "zlw-opl"}}
    ]
    assert "form_of" not in json.loads(read_back[0].cells["senses"])[0]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_splits_inflection_template_name(
    tmp_path: Path,
) -> None:
    """Split inflection_templates.name into gender and subtype."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kawa",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "f"}}],
            "inflection_templates": [{"name": "pl-decl-noun-f", "args": {}}],
            "forms": [
                {
                    "form": "no-table-tags",
                    "source": "declension",
                    "tags": ["table-tags"],
                },
                {
                    "form": "pl-decl-noun-f",
                    "source": "declension",
                    "tags": ["inflection-template"],
                },
                {
                    "form": "kawy",
                    "source": "declension",
                    "tags": ["genitive", "singular"],
                },
            ],
            "senses": [
                {
                    "tags": ["uncountable", "feminine"],
                    "id": "en-kawa-pl-noun-AbCdEf91",
                    "categories": [{"name": "Polish nouns"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "dom",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "inflection_templates": [
                {"name": "pl-decl-noun-m-in", "args": {}}
            ],
            "forms": [
                {
                    "form": "domu",
                    "source": "declension",
                    "tags": ["genitive", "singular"],
                }
            ],
            "senses": [
                {
                    "tags": ["inanimate", "masculine"],
                    "id": "en-dom-pl-noun-AbCdEf92",
                    "categories": [{"name": "Polish nouns"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "pisać",
            "pos": "verb",
            "head_templates": [{"name": "pl-verb", "args": {"1": "impf"}}],
            "forms": [
                {
                    "form": "piszę",
                    "source": "conjugation",
                    "tags": ["first-person", "present", "singular"],
                }
            ],
            "senses": [
                {
                    "tags": ["imperfective"],
                    "id": "en-pisać-pl-verb-AbCdEf93",
                    "categories": [{"name": "Polish verbs"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "pisany",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "pass"}}
            ],
            "inflection_templates": [{"name": "pl-adecl", "args": {}}],
            "forms": adecl_paradigm("pisany"),
            "senses": [
                {
                    "tags": ["adjectival", "form-of", "participle", "passive"],
                    "id": "en-pisany-pl-verb-AbCdEf94",
                    "categories": [{"name": "Polish participles"}],
                    "form_of": [{"word": "pisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=[
            "word",
            "pos",
            "head_templates",
            "inflection_templates",
            "forms",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    ftables = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]
    rec_tbl = ftables["records"]
    assert "inflection_templates.name" not in rec_tbl["columns"]
    # Neither noun has a nominative form, so both names are stored.
    assert rec_tbl[INFLECTION_TEMPLATE_KEY]["exceptions_file"]["rows"] == TWO

    raw = RawSource(
        out, "kaikki_enwiktionary", summary["tables"]["kaikki_enwiktionary"]
    )
    rec_back = list(raw.records("records"))
    assert json.loads(rec_back[0].cells["inflection_templates"]) == [
        {"name": "pl-decl-noun-f", "args": {}}
    ]
    assert json.loads(rec_back[0].cells["forms"]) == records[0]["forms"]
    assert json.loads(rec_back[1].cells["inflection_templates"]) == [
        {"name": "pl-decl-noun-m-in", "args": {}}
    ]
    assert json.loads(rec_back[1].cells["forms"]) == records[1]["forms"]
    assert rec_back[2].cells["inflection_templates"] == ""
    assert json.loads(rec_back[2].cells["forms"]) == records[2]["forms"]

    # A name which the rule does not predict is kept verbatim.
    odd_raw = tmp_path / "odd_raw"
    odd = [{"name": "pl-decl-noun", "args": {}}]
    write_raw_jsonl(
        odd_raw,
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        [
            {
                "word": "x",
                "pos": "noun",
                "head_templates": [{"name": "pl-noun", "args": {"1": "f"}}],
                "inflection_templates": odd,
                "senses": [
                    {
                        "tags": ["feminine"],
                        "id": "en-x-pl-noun-AbCdEf95",
                        "categories": [{"name": "Polish nouns"}],
                    }
                ],
                "dataset": "kaikki_enwiktionary",
            }
        ],
        json_columns=[
            "word",
            "pos",
            "head_templates",
            "inflection_templates",
            "senses",
        ],
    )
    odd_out = tmp_path / "odd_out"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=odd_raw,
            sources_dir=sources,
            output_dir=odd_out,
            sources=("kaikki_enwiktionary",),
        )
    )
    tables = load_yaml_mapping((odd_out / "SUMMARY.yaml").read_text("utf-8"))[
        "tables"
    ]["kaikki_enwiktionary"]
    (record,) = RawSource(odd_out, "kaikki_enwiktionary", tables).records(
        "records"
    )
    assert json.loads(record.cells["inflection_templates"]) == odd
