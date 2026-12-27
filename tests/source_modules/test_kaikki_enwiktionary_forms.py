"""Stage 00b forms cleanup tests of the kaikki_enwiktionary source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.form_cleanup import (
    DEFERRED_FORMS_KEY,
    ERROR_FORM_REASON,
    FORM_DEFERRAL_RULES,
    ORPHANED_HEADER_REASON,
    DeferredFormRow,
    merge_deferred_forms,
    split_deferred_forms,
)
from polmorfex.pipeline.inflected_cleanup import DERIVED_HEAD_TEMPLATES_KEY
from polmorfex.pipeline.singleton_lists import (
    UNIFORM_LISTS_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers import (
    TWO,
    adecl_paradigm,
    load_yaml_mapping,
    write_raw_jsonl,
)
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_collapses_uniform_forms_source(
    tmp_path: Path,
) -> None:
    """Collapse uniform ``forms.source`` lists and keep mixed ones."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    sense_kot = {
        "glosses": ["word"],
        "tags": ["masculine", "animal-not-person"],
        "id": "en-kot-pl-noun-AbCdEf16",
        "categories": [{"name": "Polish nouns"}],
    }
    sense_live = {
        "glosses": ["word"],
        "tags": ["masculine", "not-comparable"],
        "id": "en-live-pl-adv-AbCdEf16",
        "categories": [{"name": "Polish nouns"}],
    }
    sense_kosmos = {
        "glosses": ["word"],
        "tags": ["masculine", "inanimate"],
        "id": "en-kosmos-pl-noun-AbCdEf16",
        "categories": [{"name": "Polish nouns"}],
    }
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-anml"}}],
            "forms": [
                {"form": "kota", "source": "declension", "tags": ["genitive"]},
                {"form": "koty", "source": "declension", "tags": ["plural"]},
            ],
            "senses": [sense_kot],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "live",
            "pos": "adv",
            "head_templates": [{"name": "pl-adv", "args": {"1": "-"}}],
            "forms": [
                {"form": "lajw", "tags": ["alternative"]},
                {"form": "lajf", "tags": ["alternative"]},
            ],
            "senses": [sense_live],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "kosmos",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "forms": [
                {
                    "form": "kosmosu",
                    "source": "declension",
                    "tags": ["genitive"],
                },
                {"form": "Kosmos", "tags": ["alternative"]},
            ],
            "senses": [sense_kosmos],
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
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    assert "forms.source" not in table["columns"]
    assert UNIFORM_LISTS_KEY not in table
    assert table["derived_forms_source"]["matched_rows"] == len(records)
    assert "exceptions_file" not in table["derived_forms_source"]
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["forms"]) == expected["forms"]


def test_split_deferred_forms_handles_headers_and_roundtrips() -> None:
    """Defer error forms and orphaned headers, preserving roundtrip."""
    rule = FORM_DEFERRAL_RULES["kaikki_enwiktionary"]
    orig_forms = [
        "no-table-tags",
        "pl-adecl",
        "pity",
        "imperfective",
        "pl-conj",
        "zły",
        "dobry",
    ]
    orig_sources = ["declension"] * 3 + ["conjugation"] * 4
    orig_tags = [
        ["table-tags"],
        ["inflection-template"],
        ["error-unrecognized-form", "masculine"],
        ["table-tags"],
        ["inflection-template"],
        ["error-unrecognized-form", "plural"],
        ["first-person", "singular"],
    ]
    row = {
        "forms.form": json.dumps(orig_forms),
        "forms.source": json.dumps(orig_sources),
        "forms.tags": json.dumps(orig_tags),
    }
    updated, deferred = split_deferred_forms(row, rule)
    # First table had only an error form, so its headers move too.
    assert json.loads(updated["forms.form"]) == [
        "imperfective",
        "pl-conj",
        "dobry",
    ]
    assert json.loads(updated["forms.source"]) == ["conjugation"] * 3
    assert json.loads(updated["forms.tags"]) == [
        ["table-tags"],
        ["inflection-template"],
        ["first-person", "singular"],
    ]
    assert [(d.form_index, d.form, d.reason) for d in deferred] == [
        (0, "no-table-tags", ORPHANED_HEADER_REASON),
        (1, "pl-adecl", ORPHANED_HEADER_REASON),
        (2, "pity", ERROR_FORM_REASON),
        (5, "zły", ERROR_FORM_REASON),
    ]
    assert deferred[2].table_tags == "no-table-tags"
    assert deferred[2].inflection_template == "pl-adecl"
    assert deferred[3].table_tags == "imperfective"
    assert deferred[3].inflection_template == "pl-conj"

    rebuilt = merge_deferred_forms(
        json.loads(updated["forms.form"]),
        json.loads(updated["forms.source"]),
        json.loads(updated["forms.tags"]),
        deferred,
    )
    assert rebuilt == (orig_forms, orig_sources, orig_tags)


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_defers_error_forms_to_separate_table(
    tmp_path: Path,
) -> None:
    """Split ``error-unrecognized-form`` entries into deferred TSV."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "pity",
            "pos": "verb",
            "head_templates": [{"name": "pl-part", "args": {"1": "p"}}],
            "inflection_templates": [
                {"name": "pl-decl-noun-m-pr", "args": {}}
            ],
            "forms": [
                {
                    "form": "no-table-tags",
                    "source": "declension",
                    "tags": ["table-tags"],
                },
                {
                    "form": "pl-decl-noun-m-pr",
                    "source": "declension",
                    "tags": ["inflection-template"],
                },
                {
                    "form": "pity",
                    "source": "declension",
                    "tags": [
                        "error-unrecognized-form",
                        "masculine",
                        "singular",
                    ],
                },
                {
                    "form": "pitego",
                    "source": "declension",
                    "tags": ["genitive", "masculine", "singular"],
                },
                {
                    "form": "pitych",
                    "source": "declension",
                    "tags": ["error-unrecognized-form", "genitive", "plural"],
                },
            ],
            "senses": [
                {
                    "glosses": ["drunk"],
                    "tags": ["participle"],
                    "id": "en-pity-pl-verb-AbCdEf17",
                    "categories": [{"name": "Polish participles"}],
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
    assert (result.records, result.deferred) == (1, 0)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    df_meta = table[DEFERRED_FORMS_KEY]
    assert df_meta["path"] == "deferred/kaikki_enwiktionary/forms.tsv"
    assert df_meta["rows"] == TWO
    assert df_meta["affected_rows"] == 1
    assert df_meta["reasons"] == {ERROR_FORM_REASON: TWO}

    sample_summary = load_yaml_mapping(
        (out / "sample_SUMMARY.yaml").read_text("utf-8")
    )
    assert (
        "deferred/kaikki_enwiktionary/sample_forms.tsv"
        not in (sample_summary["tables"])
    )
    assert not (
        out / "deferred" / "kaikki_enwiktionary" / "sample_forms.tsv"
    ).exists()

    df_lines = (
        (out / "deferred" / "kaikki_enwiktionary" / "forms.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    df_hdr = df_lines[0].split("\t")
    df_rows = [
        dict(zip(df_hdr, ln.split("\t"), strict=True)) for ln in df_lines[1:]
    ]
    assert len(df_rows) == TWO
    assert [r["record_row"] for r in df_rows] == ["1", "1"]
    assert [r["form_index"] for r in df_rows] == ["2", "4"]
    assert [json.loads(r["form"]) for r in df_rows] == ["pity", "pitych"]
    assert [json.loads(r["table_tags"]) for r in df_rows] == [
        "no-table-tags",
        "no-table-tags",
    ]
    assert [json.loads(r["inflection_template"]) for r in df_rows] == [
        "pl-decl-noun-m-pr",
        "pl-decl-noun-m-pr",
    ]
    assert all(r["defer_reason"] == ERROR_FORM_REASON for r in df_rows)

    # Reading gives active rows with synchronized headers and forms.
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    active_forms = json.loads(read_back[0].cells["forms"])
    assert [f["form"] for f in active_forms] == [
        "no-table-tags",
        "pl-decl-noun-m-pr",
        "pitego",
    ]
    # Combining active forms with deferred_forms restores all 5 items.
    deferred_objs = [
        DeferredFormRow(
            form_index=int(r["form_index"]),
            form=json.loads(r["form"]),
            source=json.loads(r["source"]),
            tags=json.loads(r["tags"]),
            table_tags=(
                json.loads(r["table_tags"]) if r["table_tags"] else None
            ),
            inflection_template=(
                json.loads(r["inflection_template"])
                if r["inflection_template"]
                else None
            ),
            table_class=(
                json.loads(r["table_class"]) if r["table_class"] else None
            ),
            reason=r["defer_reason"],
        )
        for r in df_rows
    ]
    rebuilt_f, rebuilt_s, rebuilt_t = merge_deferred_forms(
        [f["form"] for f in active_forms],
        [f["source"] for f in active_forms],
        [f["tags"] for f in active_forms],
        deferred_objs,
    )
    assert [
        {"form": fm, "source": src, "tags": tgs}
        for fm, src, tgs in zip(rebuilt_f, rebuilt_s, rebuilt_t, strict=True)
    ] == records[0]["forms"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_stage3_categories_and_forms_source(
    tmp_path: Path,
) -> None:
    """Dedup categories, write long format, derive forms.source."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "foljować",
            "pos": "verb",
            "head_templates": [{"name": "pl-verb", "args": {"1": "impf"}}],
            "forms": [
                {
                    "form": "foljuję",
                    "source": "declension",
                    "tags": ["first-person", "present", "singular"],
                }
            ],
            "senses": [
                {
                    "tags": ["imperfective"],
                    "id": "en-foljować-pl-verb-AbCdEf41",
                    "categories": [
                        {"name": "Polish verbs"},
                        {"name": "Polish terms with collocations"},
                        {"name": "Polish verbs"},
                    ],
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
            "forms": [
                {
                    "form": "kota",
                    "source": "declension",
                    "tags": ["genitive", "singular"],
                },
                {
                    "form": "koty",
                    "tags": ["dialectal"],
                },
            ],
            "senses": [
                {
                    "tags": ["animate", "masculine", "animal-not-person"],
                    "id": "en-kot-pl-noun-AbCdEf42",
                    "categories": [
                        {"name": "Polish nouns"},
                        {"name": "Polish lemmas"},
                    ],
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
    rec_tbl = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"][
        "records"
    ]
    assert "forms.source" not in rec_tbl["columns"]
    assert "senses.categories.name" not in rec_tbl["columns"]
    assert rec_tbl["derived_forms_source"]["matched_rows"] == 1
    assert rec_tbl["derived_forms_source"]["exceptions_file"]["rows"] == 1
    exc_lines = (
        (out / "kaikki_enwiktionary" / "forms_source_exceptions.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert exc_lines == ["record_row\tforms.source", '1\t"declension"']
    cat_lines = (
        (out / "kaikki_enwiktionary" / "records_categories.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert cat_lines == [
        "record_row\tcategory",
        '1\t"Polish verbs"',
        '2\t"Polish nouns"',
        '2\t"Polish lemmas"',
    ]
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["forms"]) == records[0]["forms"]
    assert json.loads(read_back[1].cells["forms"]) == records[1]["forms"]
    assert json.loads(read_back[0].cells["senses"])[0]["categories"] == [
        {"name": "Polish verbs"}
    ]
    assert json.loads(read_back[1].cells["senses"])[0]["categories"] == [
        {"name": "Polish nouns"},
        {"name": "Polish lemmas"},
    ]


def test_stage00b_kaikki_en_stage5_declinable_forms_split(
    tmp_path: Path,
) -> None:
    """Split form-of pl-adecl rows into declinable_forms.tsv."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    adecl_forms = [
        {
            "form": "no-table-tags",
            "source": "declension",
            "tags": ["table-tags"],
        },
        {
            "form": "pl-adecl",
            "source": "declension",
            "tags": ["inflection-template"],
        },
    ]
    records: list[dict[str, Any]] = [
        {
            "word": "pisany",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "pass"}}
            ],
            "inflection_templates": [{"name": "pl-adecl", "args": {}}],
            "forms": [
                *adecl_forms,
                *adecl_paradigm("pisany"),
                {"form": "pisan", "tags": ["alternative"]},
            ],
            "senses": [
                {
                    "tags": ["adjectival", "form-of", "participle", "passive"],
                    "id": "en-pisany-pl-verb-AbCdEf61",
                    "categories": [{"name": "Polish participles"}],
                    "form_of": [{"word": "pisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "najszybszy",
            "pos": "adj",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "adjective form"}}
            ],
            "inflection_templates": [{"name": "pl-adecl", "args": {}}],
            "forms": [*adecl_forms, *adecl_paradigm("najszybszy")],
            "senses": [
                {
                    "tags": ["form-of", "superlative"],
                    "id": "en-najszybszy-pl-adj-AbCdEf62",
                    "categories": [{"name": "Polish adjectives"}],
                    "form_of": [{"word": "szybki"}],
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
            "senses": [
                {
                    "tags": ["inanimate", "masculine"],
                    "id": "en-dom-pl-noun-AbCdEf63",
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
    assert (result.records, result.deferred) == (len(records), 0)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    ftables = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]
    assert set(ftables) == {"records", "declinable_forms"}
    dec_tbl = ftables["declinable_forms"]
    assert dec_tbl["rows"] == TWO
    assert "inflection_templates.name" not in dec_tbl["columns"]
    assert "head_templates.name" not in dec_tbl["columns"]
    assert "forms.source" not in dec_tbl["columns"]
    assert "senses.categories.name" not in dec_tbl["columns"]
    assert dec_tbl[DERIVED_HEAD_TEMPLATES_KEY]["matched_rows"] == 1
    assert dec_tbl[DERIVED_HEAD_TEMPLATES_KEY]["exceptions_file"]["rows"] == 1
    raw = RawSource(
        out, "kaikki_enwiktionary", summary["tables"]["kaikki_enwiktionary"]
    )
    dec_back = list(raw.records("declinable_forms"))
    assert len(dec_back) == TWO
    for got, orig in zip(dec_back, records[:2], strict=True):
        assert json.loads(got.cells["word"]) == orig["word"]
        assert (
            json.loads(got.cells["head_templates"]) == orig["head_templates"]
        )
        assert (
            json.loads(got.cells["inflection_templates"])
            == orig["inflection_templates"]
        )
        assert json.loads(got.cells["forms"]) == orig["forms"]
        assert json.loads(got.cells["senses"]) == orig["senses"]
    rec_back = list(raw.records("records"))
    assert [json.loads(r.cells["word"]) for r in rec_back] == ["dom"]
