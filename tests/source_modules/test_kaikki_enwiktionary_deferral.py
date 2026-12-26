"""Stage 00b deferral tests of the kaikki_enwiktionary source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DEDUPLICATED_LISTS_KEY,
    DICTIONARY_COLUMNS_KEY,
    FILTERED_TEMPLATES_KEY,
)
from polmorfex.pipeline.singleton_lists import (
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    DEFERRED_SPLIT_COLUMN_REASON,
    DEFERRED_SPLIT_VALUE_REASON,
    MISSING_REQUIRED_REASON,
    MULTI_ELEMENT_REASON,
    REQUIRED_COLUMNS_KEY,
    SPARSE_COLUMN_REASON,
    SPARSE_COLUMNS_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction import Record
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


def test_stage00b_kaikki_en_unwraps_and_deduplicates_deferred(
    tmp_path: Path,
) -> None:
    """Kaikki EN unwraps templates and writes multi-reason rows once."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records = [
        {
            "word": "kot",
            "head_templates": [{"name": "pl-noun", "args": {"1": "anim"}}],
            "inflection_templates": [
                {"name": "pl-decl-noun-m-anml", "args": {}}
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "bez",
            "head_templates": [{"name": "pl-prep", "args": {"1": "gen"}}],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "dwa",
            "head_templates": [
                {"name": "h1", "args": {"1": "a"}},
                {"name": "h2", "args": {"1": "b"}},
            ],
            "inflection_templates": [{"name": "i1", "args": {"1": "c"}}],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "oba",
            "head_templates": [
                {"name": "h1", "args": {}},
                {"name": "h2", "args": {}},
            ],
            "inflection_templates": [
                {"name": "i1", "args": {}},
                {"name": "i2", "args": {}},
            ],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "enwiktionary-pl.jsonl.gz",
        records,
        json_columns=["word", "head_templates", "inflection_templates"],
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
    assert result.records == TWO
    assert result.deferred == TWO

    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"][
        "enwiktionary-pl.jsonl.gz"
    ]["records"]
    assert table[UNWRAPPED_LISTS_KEY] == [
        "head_templates.name",
        "head_templates.args",
        "inflection_templates.name",
        "inflection_templates.args",
    ]
    sample_summary = load_yaml_mapping(
        (out / "sample_SUMMARY.yaml").read_text("utf-8")
    )
    assert (
        "deferred/kaikki_enwiktionary/sample_records.tsv"
        in sample_summary["tables"]
    )

    # Check active rows: scalars, spread object keys and missing cells.
    assert UNWRAPPED_OBJECTS_KEY in table
    assert "head_templates.args" in table[UNWRAPPED_OBJECTS_KEY]
    assert "inflection_templates.args" in table[UNWRAPPED_OBJECTS_KEY]
    lines = (
        (out / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    active = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert "head_templates.args" not in hdr
    assert "inflection_templates.args" not in hdr
    assert "head_templates.args.dim" not in hdr
    assert not any(c.startswith("inflection_templates.args.") for c in hdr)
    assert table[UNWRAPPED_OBJECTS_KEY]["head_templates.args"] == ["1", "2"]
    assert table[UNWRAPPED_OBJECTS_KEY]["inflection_templates.args"] == []
    assert active[0]["head_templates.name"] == '"pl-noun"'
    assert active[0]["head_templates.args.1"] == '"anim"'
    assert active[0]["head_templates.args.2"] == ""
    # Without ``forms`` there is no rule to derive the name from.
    assert active[0]["inflection_templates.name"] == '"pl-decl-noun-m-anml"'
    assert active[1]["head_templates.name"] == '"pl-prep"'
    assert active[1]["head_templates.args.1"] == '"gen"'
    assert active[1]["inflection_templates.name"] == ""

    # Check deferred rows: written once each, original lists intact.
    d_lines = (
        (out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_hdr = d_lines[0].split("\t")
    deferred = [
        dict(zip(d_hdr, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    assert [r["word"] for r in deferred] == ['"dwa"', '"oba"']
    assert deferred[0]["inflection_templates.name"] == '["i1"]'
    assert deferred[0][DEFER_COLUMNS_COLUMN] == (
        "head_templates.name,head_templates.args"
    )
    assert deferred[1][DEFER_COLUMNS_COLUMN] == (
        "head_templates.name,head_templates.args,"
        "inflection_templates.name,inflection_templates.args"
    )

    # Stage 00c reconstructs full template lists.
    read_back = list(
        Record.read(
            out / table["path"],
            "enwiktionary-pl.jsonl.gz",
            "records",
            table,
        )
    )
    assert len(read_back) == TWO
    assert json.loads(read_back[0].cells["head_templates"]) == [
        {"name": "pl-noun", "args": {"1": "anim"}}
    ]
    assert json.loads(read_back[0].cells["inflection_templates"]) == [
        {"name": "pl-decl-noun-m-anml", "args": {}}
    ]
    assert read_back[1].cells["inflection_templates"] == ""


def test_stage00b_sparse_deferral_for_kaikki(tmp_path: Path) -> None:
    """Kaikki EN defers sparse rows and round-trips active ones."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")

    # Kaikki EN: only head_templates.args 1/2 stay active; other head
    # args, all inflection args, categories, derived, related defer.
    en_raw = tmp_path / "raw_en"
    en_out = tmp_path / "out_en"
    write_raw_jsonl(
        en_raw,
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        [
            {
                "word": "kot",
                "head_templates": [
                    {"name": "pl-noun", "args": {"1": "m-anml", "2": "kota"}}
                ],
                "inflection_templates": [
                    {"name": "pl-decl-noun-m-anml", "args": {}}
                ],
                "senses": [
                    {
                        "glosses": ["cat"],
                        "tags": ["masculine", "animal-not-person"],
                        "categories": [
                            {
                                "name": "Polish nouns",
                                "kind": "other",
                                "source": "w",
                            }
                        ],
                    }
                ],
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "pies",
                "head_templates": [
                    {"name": "pl-noun", "args": {"1": "m-anml", "dim": "p"}}
                ],
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "lis",
                "inflection_templates": [
                    {"name": "pl-decl-noun-m-anml", "args": {"1": "lisa"}}
                ],
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "wilk",
                "categories": [{"name": "Polish nouns"}],
                "derived": [{"word": "wilczek", "tags": ["noun"]}],
                "related": [{"word": "wilczy", "sense": "of a wolf"}],
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "kuna",
                "etymology_templates": [
                    {
                        "name": "af",
                        "args": {"1": "pl", "4": "four", "5": "extra"},
                    }
                ],
                "senses": [
                    {
                        "glosses": ["marten"],
                        "categories": [
                            {
                                "name": "Polish nouns",
                                "parents": ["Polish"],
                                "orig": "Polish nouns",
                                "langcode": "pl",
                            }
                        ],
                        "derived": [{"word": "kunka"}],
                        "related": [{"word": "kuni"}],
                        "form_of": [{"word": "kuna", "extra": "note"}],
                        "alt_of": [{"word": "kun"}],
                        "topics": ["zoology"],
                        "qualifier": "rare",
                        "raw_tags": ["archaic"],
                    }
                ],
                "dataset": "kaikki_enwiktionary",
            },
        ],
        json_columns=[
            "word",
            "categories",
            "derived",
            "etymology_templates",
            "related",
            "head_templates",
            "inflection_templates",
            "senses",
        ],
    )
    en_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=en_raw,
            sources_dir=sources,
            output_dir=en_out,
            sources=("kaikki_enwiktionary",),
        )
    )
    expected_en_deferred = 4
    assert en_res.records == 1
    assert en_res.deferred == expected_en_deferred
    en_sum = load_yaml_mapping((en_out / "SUMMARY.yaml").read_text("utf-8"))
    en_tbl = en_sum["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    for dropped in (
        "categories.name",
        "derived.tags",
        "derived.word",
        "derived.sense",
        "etymology_templates.args.4",
        "etymology_templates.args.5",
        "head_templates.args.dim",
        "head_templates.args.aug",
        "inflection_templates.args.1",
        "inflection_templates.args.tantum",
        "related.tags",
        "related.word",
        "related.sense",
        "senses.derived.word",
        "senses.categories.parents",
        "senses.categories.orig",
        "senses.categories.langcode",
        "senses.topics",
        "senses.qualifier",
        "senses.related.word",
        "senses.form_of.extra",
        "senses.alt_of.word",
        "senses.raw_tags",
    ):
        assert dropped not in en_tbl["columns"]
        assert dropped in en_tbl[SPARSE_COLUMNS_KEY]
    for pruned in ("senses.derived", "senses.related", "senses.alt_of"):
        assert pruned not in en_tbl["list_columns"]
        assert pruned not in en_tbl["list_depths"]
    assert not (
        {"derived", "related", "alt_of"}
        & set(en_tbl["list_columns"]["senses"])
    )
    assert en_tbl[UNWRAPPED_OBJECTS_KEY]["head_templates.args"] == ["1", "2"]
    assert en_tbl[UNWRAPPED_OBJECTS_KEY]["inflection_templates.args"] == []
    en_back = list(
        RawSource(
            en_out,
            "kaikki_enwiktionary",
            en_sum["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert len(en_back) == 1
    assert json.loads(en_back[0].cells["word"]) == "kot"
    assert json.loads(en_back[0].cells["head_templates"]) == [
        {"name": "pl-noun", "args": {"1": "m-anml", "2": "kota"}}
    ]
    assert json.loads(en_back[0].cells["inflection_templates"]) == [
        {"name": "pl-decl-noun-m-anml", "args": {}}
    ]
    en_def = (
        (en_out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    en_dhdr = en_def[0].split("\t")
    en_drows = [
        dict(zip(en_dhdr, ln.split("\t"), strict=True)) for ln in en_def[1:]
    ]
    assert [row["word"] for row in en_drows] == [
        '"pies"',
        '"lis"',
        '"wilk"',
        '"kuna"',
    ]
    assert all(
        row[DEFER_REASON_COLUMN] == SPARSE_COLUMN_REASON for row in en_drows
    )
    assert en_drows[0][DEFER_COLUMNS_COLUMN] == "head_templates.args.dim"
    assert en_drows[1][DEFER_COLUMNS_COLUMN] == "inflection_templates.args.1"
    assert en_drows[2][DEFER_COLUMNS_COLUMN] == (
        "categories.name,derived.tags,derived.word,related.word,related.sense"
    )
    assert en_drows[2]["categories.name"] == '["Polish nouns"]'
    assert en_drows[2]["derived.word"] == '["wilczek"]'
    assert en_drows[2]["related.sense"] == '["of a wolf"]'
    assert en_drows[3][DEFER_COLUMNS_COLUMN] == (
        "etymology_templates.args.4,etymology_templates.args.5,"
        "senses.derived.word,senses.categories.parents,"
        "senses.categories.orig,senses.categories.langcode,"
        "senses.topics,senses.qualifier,senses.related.word,"
        "senses.form_of.extra,senses.alt_of.word,senses.raw_tags"
    )


def test_stage00b_kaikki_en_defers_missing_required_columns(
    tmp_path: Path,
) -> None:
    """Defer Kaikki EN rows missing required values, keep columns."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    full_sense = {
        "glosses": ["cat"],
        "tags": ["masculine", "animal-not-person"],
        "categories": [
            {"name": "Polish nouns", "kind": "other", "source": "w"}
        ],
    }
    records = [
        {
            "word": "kot",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-anml"}}],
            "senses": [full_sense],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "bez",
            "head_templates": [{"name": "pl-noun", "args": {"1": ""}}],
            "senses": [full_sense],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "pies",
            "senses": [{"glosses": ["dog"]}],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=["word", "head_templates", "senses"],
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
    assert result.records == 1
    assert result.deferred == TWO

    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    required = [
        "head_templates.name",
        "head_templates.args.1",
        "senses.tags",
        "senses.categories.name",
    ]
    assert table[REQUIRED_COLUMNS_KEY] == required
    assert "senses.categories.name" not in table["columns"]
    assert "senses.categories.name" not in table["json_columns"]
    assert (
        table[COMPANION_TABLES_KEY]["records_categories"]["long_format_column"]
        == "category"
    )
    assert set(required) - {"senses.categories.name"} <= set(table["columns"])
    assert set(required) - {"senses.tags", "senses.categories.name"} <= set(
        table["json_columns"]
    )
    assert "senses.tags" in table[DICTIONARY_COLUMNS_KEY]
    assert table["deferred_file"]["reasons"] == {MISSING_REQUIRED_REASON: TWO}

    d_lines = (
        (out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_hdr = d_lines[0].split("\t")
    d_rows = [
        dict(zip(d_hdr, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    assert [row["word"] for row in d_rows] == ['"bez"', '"pies"']
    assert all(
        row[DEFER_REASON_COLUMN] == MISSING_REQUIRED_REASON for row in d_rows
    )
    assert d_rows[0][DEFER_COLUMNS_COLUMN] == "head_templates.args.1"
    assert d_rows[1][DEFER_COLUMNS_COLUMN] == (
        "head_templates.name,head_templates.args.1,senses.tags,"
        "senses.categories.name"
    )

    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert [json.loads(r.cells["word"]) for r in read_back] == ["kot"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_unwraps_singleton_senses(tmp_path: Path) -> None:
    """Unwrap single-sense Kaikki EN rows and defer multi-sense rows."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "zamek",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "senses": [
                {
                    "glosses": ["castle"],
                    "tags": ["masculine", "inanimate"],
                    "id": "en-zamek-1",
                    "categories": [{"name": "Polish nouns"}],
                },
                {
                    "glosses": ["lock"],
                    "tags": ["masculine"],
                    "id": "en-zamek-2",
                    "categories": [{"name": "Polish nouns"}],
                },
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "kot",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-anml"}}],
            "senses": [
                {
                    "glosses": ["cat"],
                    "tags": ["masculine", "animal-not-person"],
                    "id": "en-kot-pl-noun-AbCdEf12",
                    "categories": [{"name": "Pages with 1 entry"}],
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
        json_columns=["word", "head_templates", "senses"],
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
    assert (result.records, result.deferred) == (1, 1)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    for col in (
        "senses.tags",
        "senses.id",
        "senses.categories.name",
        "senses.form_of.word",
    ):
        assert col in table[UNWRAPPED_LISTS_KEY]
    assert "senses.glosses" not in table["columns"]
    assert table[UNWRAPPED_LIST_DEPTHS_KEY] == {
        "senses.form_of.word": TWO,
    }
    lines = (
        (out / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    row = dict(zip(lines[0].split("\t"), lines[1].split("\t"), strict=True))
    assert row["senses.tags"] == "1"
    assert table[DICTIONARY_COLUMNS_KEY]["senses.tags"]["path"] == (
        "kaikki_enwiktionary/records_tags_schemas.tsv"
    )
    assert row["senses.id.hash"] == '"AbCdEf12"'
    assert row["senses.id.pos"] == '"noun"'
    assert "senses.id.edition" not in row
    assert "senses.id.word" not in row
    assert "senses.id.lang" not in row
    assert "senses.id.pos" in row
    assert "senses.categories.name" not in row
    assert row["senses.form_of.word"] == ""
    d_lines = (
        (out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_row = dict(
        zip(d_lines[0].split("\t"), d_lines[1].split("\t"), strict=True)
    )
    assert d_row["word"] == '"zamek"'
    assert d_row[DEFER_REASON_COLUMN] == MULTI_ELEMENT_REASON
    assert d_row["senses.id"] == '["en-zamek-1","en-zamek-2"]'
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["senses"]) == [
        {
            "tags": ["masculine", "animal-not-person"],
            "id": "en-kot-pl-noun-AbCdEf12",
            "categories": [],
        }
    ]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_en_splits_inflected_forms(tmp_path: Path) -> None:
    """Split Kaikki EN inflected forms into a narrower active table."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kota",
            "pos": "noun",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            "senses": [
                {
                    "glosses": ["genitive of kot"],
                    "tags": ["form-of", "genitive"],
                    "id": "en-kota-pl-noun-AbCdEf13",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "kot"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "koty",
            "pos": "noun",
            "etymology_text": "From kot + -y.",
            "etymology_links": [["kot", "kot#Polish"]],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {"1": "pl", "text": "+", "tree": "1"},
                }
            ],
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            "senses": [
                {
                    "glosses": ["plural of kot"],
                    "tags": ["form-of", "plural"],
                    "id": "en-koty-pl-noun-AbCdEf14",
                    "categories": [{"name": "Pages with 1 entry"}],
                    "form_of": [{"word": "kot"}],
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
            "forms": [{"form": "kota", "source": "declension"}],
            "senses": [
                {
                    "glosses": ["cat"],
                    "tags": ["masculine", "animal-not-person"],
                    "id": "en-kot-pl-noun-AbCdEf15",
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
            "etymology_text",
            "etymology_links",
            "etymology_templates",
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
    expected_total = 3
    assert (result.records, result.deferred) == (expected_total, 0)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    file_tables = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]
    assert set(file_tables) == {"records", "inflected_forms"}
    rec_tbl = file_tables["records"]
    assert rec_tbl["rows"] == TWO
    for dropped in (
        "etymology_templates.args.text",
        "etymology_templates.args.tree",
        "etymology_text",
        "senses.glosses",
    ):
        assert dropped not in rec_tbl["columns"]
    inf_tbl = file_tables["inflected_forms"]
    assert inf_tbl["rows"] == 1
    assert inf_tbl["path"] == "kaikki_enwiktionary/inflected_forms.tsv"
    for omitted in (
        "etymology_links",
        "forms.form",
        "inflection_templates.name",
        "senses.glosses",
    ):
        assert omitted not in inf_tbl["columns"]
    assert "inflection_templates.args" not in inf_tbl[UNWRAPPED_OBJECTS_KEY]
    assert "inflection_templates.name" not in inf_tbl[UNWRAPPED_LISTS_KEY]
    assert inf_tbl[UNWRAPPED_LIST_DEPTHS_KEY] == {
        "senses.form_of.word": TWO,
    }
    inf_lines = (
        (out / "kaikki_enwiktionary" / "inflected_forms.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    inf_row = dict(
        zip(inf_lines[0].split("\t"), inf_lines[1].split("\t"), strict=True)
    )
    assert inf_row["senses.form_of.word"] == '"kot"'

    # Stage 00c extractor reads both records and inflected_forms.
    extracted = tmp_path / "extracted"
    extracted.mkdir()
    raw_src = RawSource(
        out, "kaikki_enwiktionary", summary["tables"]["kaikki_enwiktionary"]
    )
    words_path = raw_src.extract_words(extracted)
    lines = words_path.read_text("utf-8").splitlines()
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert {r["source_table"] for r in rows} == {"records", "inflected_forms"}
    inf_words = [
        (r["word"], r["source_field"])
        for r in rows
        if r["source_table"] == "inflected_forms"
    ]
    assert inf_words == [("kota", "word"), ("kot", "senses.form_of")]


def test_stage00b_kaikki_en_declinable_forms_deferral(
    tmp_path: Path,
) -> None:
    """Defer kopiący and etymology rows inside declinable_forms only."""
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
        {
            "form": "pisany",
            "source": "declension",
            "tags": ["masculine", "nominative", "singular"],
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
            "forms": [*adecl_forms[:2], *adecl_paradigm("pisany")],
            "senses": [
                {
                    "tags": ["adjectival", "form-of", "participle", "passive"],
                    "id": "en-pisany-pl-verb-AbCdEf81",
                    "categories": [{"name": "Polish participles"}],
                    "form_of": [{"word": "pisać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "kopiący",
            "pos": "verb",
            "head_templates": [
                {"name": "pl-participle", "args": {"1": "act"}}
            ],
            "inflection_templates": [{"name": "pl-adecl", "args": {}}],
            "forms": adecl_forms,
            "senses": [
                {
                    "tags": ["adjectival", "form-of", "participle", "active"],
                    "id": "en-kopiący-pl-verb-AbCdEf82",
                    "categories": [{"name": "Polish participles"}],
                    "form_of": [{"word": "kopać"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "słodszy",
            "pos": "adj",
            "head_templates": [
                {"name": "head", "args": {"1": "pl", "2": "adjective form"}}
            ],
            "inflection_templates": [{"name": "pl-adecl", "args": {}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {"1": "pl", "2": ":inh", "3": "zlw-opl:słodszy"},
                }
            ],
            "etymology_links": [["słodszy", "słodszy#Old_Polish"]],
            "forms": adecl_forms,
            "senses": [
                {
                    "tags": ["comparative", "form-of"],
                    "id": "en-słodszy-pl-adj-AbCdEf83",
                    "categories": [{"name": "Polish adjectives"}],
                    "form_of": [{"word": "słodki"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "wolej",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {"1": "pl", "2": ":bor", "3": "en:volley"},
                }
            ],
            "senses": [
                {
                    "tags": ["inanimate", "masculine"],
                    "id": "en-wolej-pl-noun-AbCdEf84",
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
            "etymology_templates",
            "etymology_links",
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
    assert (result.records, result.deferred) == (TWO, TWO)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    ftables = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]
    rec_tbl = ftables["records"]
    dec_tbl = ftables["declinable_forms"]
    assert rec_tbl["rows"] == 1
    assert dec_tbl["rows"] == 1
    assert rec_tbl["deferred_file"]["reasons"] == {
        DEFERRED_SPLIT_COLUMN_REASON: 1,
        DEFERRED_SPLIT_VALUE_REASON: 1,
    }
    assert rec_tbl["deferred_file"]["by_columns"] == {
        "etymology_templates.name,etymology_templates.args.1,"
        "etymology_templates.args.2,etymology_templates.args.3,"
        "etymology_links": 1,
        "word": 1,
    }
    for col in (
        "etymology_templates.name",
        "etymology_templates.args.1",
        "etymology_templates.args.2",
        "etymology_templates.args.3",
    ):
        assert col not in dec_tbl["columns"]
        assert col not in dec_tbl["json_columns"]
    assert FILTERED_TEMPLATES_KEY not in dec_tbl
    assert "etymology_templates" not in dec_tbl.get(DEDUPLICATED_LISTS_KEY, {})
    assert "etymology_links" not in dec_tbl.get(DEDUPLICATED_LISTS_KEY, {})
    assert not (
        out / "kaikki_enwiktionary" / "declinable_forms_etymology_nodes.tsv"
    ).exists()
    assert not (
        out / "kaikki_enwiktionary" / "declinable_forms_etymology_links.tsv"
    ).exists()
    raw = RawSource(
        out, "kaikki_enwiktionary", summary["tables"]["kaikki_enwiktionary"]
    )
    assert [
        json.loads(r.cells["word"]) for r in raw.records("declinable_forms")
    ] == ["pisany"]
    assert [json.loads(r.cells["word"]) for r in raw.records("records")] == [
        "wolej"
    ]
