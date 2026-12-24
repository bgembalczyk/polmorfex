"""Tests for Stage 00b singleton-list unwrapping and deferral."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.etymology_cleanup import (
    _LANG_PREFIX_RE,
    ETYMOLOGY_NODE_MODIFIER_REASON,
    ETYMOLOGY_NODES_KEY,
    UNPARSABLE_ETYMOLOGY_REASON,
    EtymologyNodeMerger,
)
from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DEDUPLICATED_LISTS_KEY,
    DEFERRED_FORMS_KEY,
    DERIVED_FORMS_SENSE_INDEX_KEY,
    DICTIONARY_COLUMNS_KEY,
    ERROR_FORM_REASON,
    FILTERED_TEMPLATES_KEY,
    FORM_DEFERRAL_RULES,
    ORPHANED_HEADER_REASON,
    DeferredFormRow,
    merge_deferred_forms,
    split_deferred_forms,
)
from polmorfex.pipeline.form_headers import FORM_HEADERS_KEY
from polmorfex.pipeline.inflected_cleanup import DERIVED_HEAD_TEMPLATES_KEY
from polmorfex.pipeline.kaikki_en_cleanup import (
    INFLECTION_TEMPLATE_KEY,
    paradigm_summary,
)
from polmorfex.pipeline.lifted_tables.constants import PLWN_DC
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_ADMIN_CATEGORIES,
    KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
)
from polmorfex.pipeline.pl_cleanup import (
    _QUAL_PREFIX_RE,
    _SAFE_SLASH_RE,
    PL_ETYMOLOGY_KEY,
    PL_FORMS_CLEANUP_KEY,
)
from polmorfex.pipeline.related_cleanup import (
    COLLOCATION_SENSE_INDEX_REASON,
    COLLOCATION_TAGS_REASON,
    DEFERRED_RELATED_COLLOCATIONS_COLUMNS,
    RELATED_COLLOCATIONS_COLUMNS,
    RELATED_KEY,
    RelatedCollocationRow,
    collocation_deferral,
)
from polmorfex.pipeline.singleton_lists import (
    AMBIGUOUS_MAPPED_REASON,
    COMPACT_SENSE_INDEX_KEY,
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATED_ROWS_KEY,
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    DEFERRED_SPLIT_COLUMN_REASON,
    DEFERRED_SPLIT_VALUE_REASON,
    FILTERED_VALUE_PATTERNS_KEY,
    FILTERED_VALUES_KEY,
    MAPPED_COLUMNS_KEY,
    MISSING_REQUIRED_REASON,
    MULTI_ELEMENT_REASON,
    NON_CONSTANT_REASON,
    REQUIRED_COLUMNS_KEY,
    SELF_FORM_OF_REASON,
    SHAPE_CONSTANT_COLUMNS_KEY,
    SPARSE_COLUMN_REASON,
    SPARSE_COLUMNS_KEY,
    UNIFORM_LISTS_KEY,
    UNWRAPPED_LABELLED_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
    ListColumnStats,
    cell_has_non_null,
    cell_has_value,
    collapse_uniform_cell,
    expand_uniform_cells,
    fill_json_shape,
    missing_required_hits,
    rewrap_cell,
    sparse_hits,
    unwrap_cell,
    unwrap_row,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import (
    RawSource,
    extract_words,
    read_raw_records,
)
from polmorfex.source_modules.ccpl.table import SEGMENT_COLUMNS, build_token
from tests.test_helpers import TWO, load_yaml_mapping, write_raw_jsonl
from tests.test_helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


def make_sense(word: str, pos: str, *tags: str) -> dict[str, Any]:
    """Return the kaikki-en sense JSON of a form."""
    slug = word.replace(" ", "_")
    return {
        "tags": ["masculine", *tags],
        "id": f"en-{slug}-pl-{pos}-AbCdEf18",
        "categories": [{"name": "Polish nouns"}],
    }


def adecl_paradigm(word: str) -> list[dict[str, Any]]:
    """Return the regular declension forms of an adjectival ``word``."""
    rule = paradigm_summary()
    return [
        {
            "form": word.removesuffix("y") + ending,
            "source": "declension",
            "tags": tags,
        }
        for ending, tags in zip(rule["endings"], rule["tags"], strict=True)
    ]


def us_rec(form: str, feats: str) -> dict[str, Any]:
    """Build a record dict with the given form and feats."""
    payload = json.dumps(
        {"UD_feats": feats, "segmentation": [{"span": [0, len(form)]}]}
    )
    return {
        "form": form,
        "lemma": form,
        "upos": "VERB",
        "segmentation": form,
        "annotation_json": payload,
        "dataset": "unisegments_metamorphosis",
    }


def test_list_column_stats_strict_one_percent_threshold() -> None:
    """Only columns strictly below 1% multi-element lists qualify."""
    assert ListColumnStats(single_lists=100, multi_lists=1).qualifies
    assert not ListColumnStats(single_lists=198, multi_lists=2).qualifies
    assert not ListColumnStats(
        single_lists=100, multi_lists=0, non_lists=1
    ).qualifies
    assert not ListColumnStats(empty_lists=10).qualifies


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('["kot"]', '"kot"'),
        ("[42]", "42"),
        ("[true]", "true"),
        ('[{"1":"m-in"}]', '{"1":"m-in"}'),
        ('[["noun","masculine"]]', '["noun","masculine"]'),
        ("[null]", "null"),
        ("[]", "[]"),
        ("", ""),
    ],
)
def test_unwrap_and_rewrap_cell_preserves_types(
    before: str, after: str
) -> None:
    """Unwrapping removes the outer list and round-trips cleanly."""
    unwrapped, is_multi = unwrap_cell(before)
    assert unwrapped == after
    assert not is_multi
    assert rewrap_cell(unwrapped) == before


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('[["cat"]]', '"cat"'),
        ("[null]", "null"),
        ("[[]]", "[]"),
        ("[]", "[]"),
        ("", ""),
    ],
)
def test_unwrap_and_rewrap_cell_nested_depth(before: str, after: str) -> None:
    """Nested unwrapping peels two list levels while keeping null."""
    unwrapped, is_multi = unwrap_cell(before, depth=TWO)
    assert unwrapped == after
    assert not is_multi
    if before != "[[]]":
        assert rewrap_cell(unwrapped, depth=TWO) == before


def test_unwrap_cell_flags_multi_element_and_rejects_non_list() -> None:
    """Multi-element lists stay intact and trigger deferral."""
    cell = '["a","b"]'
    assert unwrap_cell(cell) == (cell, True)
    nested_multi = '[["a","b"]]'
    assert unwrap_cell(nested_multi, depth=TWO) == (nested_multi, True)
    with pytest.raises(TypeError, match="JSON list"):
        unwrap_cell('{"a":1}')


def test_unwrap_row_preserves_all_original_columns_when_deferred() -> None:
    """Deferred rows keep original values even in singleton columns."""
    row = {
        "a": '["one"]',
        "b": '["x","y"]',
        "c": "[1,2]",
        "other": "keep",
    }
    processed, multi = unwrap_row(row, ("a", "b", "c"))
    assert processed == row
    assert multi == ("b", "c")


def test_ccpl_build_token_accepts_unwrapped_lex_cells() -> None:
    """``build_token`` reads unwrapped scalar ``lex.*`` cells."""
    token = build_token(
        {
            "orth": '"kot"',
            "lex.base": '"kot"',
            "lex.ctag": '"subst:sg:nom:m2"',
            "segments": "[]",
        }
    )
    lexes = [c for c in token["children"] if c["tag"] == "lex"]
    assert len(lexes) == 1
    assert lexes[0]["children"] == [
        {"tag": "base", "text": "kot"},
        {"tag": "ctag", "text": "subst:sg:nom:m2"},
    ]


def test_stage00b_ccpl_unwraps_and_defers_multi_lex(tmp_path: Path) -> None:
    """CCPL unwraps singleton ``lex.*`` and defers multi-lex tokens."""
    sources = tmp_path / "sources"
    write_manifest(sources, "ccpl")
    sentence = {
        "tag": "sentence",
        "children": [
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "kot"},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": "kot"},
                            {"tag": "ctag", "text": "subst:sg:nom:m2"},
                        ],
                    },
                ],
            },
            {
                "tag": "tok",
                "children": [{"tag": "orth", "text": "x"}],
            },
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "Ala"},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": "Ala"},
                            {"tag": "ctag", "text": "subst:sg:nom:f"},
                        ],
                    },
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": "ala"},
                            {"tag": "ctag", "text": "xxx"},
                        ],
                    },
                ],
            },
        ],
    }
    write_raw_jsonl(
        tmp_path / "raw",
        "ccpl",
        "a.xml",
        [
            {
                "member": "a/1.ann.xml",
                "layer": "ccl",
                "node_path": "0/0/0",
                "tag": "sentence",
                "id": "s1",
                "record": sentence,
                "dataset": "ccpl",
            }
        ],
        json_columns=["record"],
    )
    out = tmp_path / "00b"
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("ccpl",),
        )
    )
    assert result.records == 1
    assert result.deferred == TWO
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["ccpl"]["a.xml"]["records"]
    assert table[UNWRAPPED_LISTS_KEY] == ["lex.base", "lex.ctag"]
    assert summary["stats"]["deferred_per_source"] == {"ccpl": TWO}
    assert summary["stats"]["total_deferred"] == TWO
    assert table["deferred_file"]["path"] == "deferred/ccpl/records.tsv"
    assert table["deferred_file"]["rows"] == TWO

    # Active TSV keeps valid unwrapped single-analysis token.
    lines = (out / "ccpl" / "records.tsv").read_text("utf-8").splitlines()
    header = lines[0].split("\t")
    active = [
        dict(zip(header, ln.split("\t"), strict=True)) for ln in lines[1:]
    ]
    assert [r["lex.base"] for r in active] == ['"kot"']
    assert [r["lex.ctag"] for r in active] == ['"subst:sg:nom:m2"']

    # Deferred TSV keeps original lists plus reason and column names.
    d_lines = (
        (out / "deferred" / "ccpl" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_header = d_lines[0].split("\t")
    deferred = [
        dict(zip(d_header, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    assert len(deferred) == TWO
    assert deferred[0]["orth"] == '"x"'
    assert deferred[0][DEFER_REASON_COLUMN] == "ccpl_broken_token"
    assert deferred[0][DEFER_COLUMNS_COLUMN] == "lex.base,lex.ctag"
    assert deferred[1]["orth"] == '"Ala"'
    assert deferred[1]["lex.base"] == '["Ala","ala"]'
    assert deferred[1]["lex.ctag"] == '["subst:sg:nom:f","xxx"]'
    assert deferred[1][DEFER_REASON_COLUMN] == MULTI_ELEMENT_REASON
    assert deferred[1][DEFER_COLUMNS_COLUMN] == "lex.base,lex.ctag"

    # Stage 00c reader skips deferred and restores JSON lists.
    raw_00b = RawSource(out, "ccpl", summary["tables"]["ccpl"])
    read_back = list(raw_00b.records("records"))
    assert len(read_back) == 1
    assert [r.cells["lex.base"] for r in read_back] == ['["kot"]']
    assert [r.cells["lex.ctag"] for r in read_back] == ['["subst:sg:nom:m2"]']


def test_stage00b_ccpl_defers_merged_tokens(tmp_path: Path) -> None:
    """Merged tokens keep their segments only in the deferred table."""
    sources = tmp_path / "sources"
    write_manifest(sources, "ccpl")
    tokens = [
        ("kupiła", "kupić", "praet:sg:f:perf"),
        ("m", "być", "aglt:sg:pri:imperf:nwok"),
        ("kot", "kot", "subst:sg:nom:m2"),
    ]
    children: list[dict[str, Any]] = []
    for orth, base, tag in tokens:
        children.append(
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": orth},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": base},
                            {"tag": "ctag", "text": tag},
                        ],
                    },
                ],
            }
        )
    children.insert(1, {"tag": "ns"})
    write_raw_jsonl(
        tmp_path / "raw",
        "ccpl",
        "a.xml",
        [
            {
                "record": {"tag": "sentence", "children": children},
                "dataset": "ccpl",
            }
        ],
        json_columns=["record"],
    )
    out = tmp_path / "00b"
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("ccpl",),
        )
    )
    assert result.records == result.deferred == 1
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    tables = summary["tables"]["ccpl"]
    table = tables["a.xml"]["records"]
    assert table[SPARSE_COLUMNS_KEY] == list(SEGMENT_COLUMNS)
    assert not set(SEGMENT_COLUMNS) & set(table["columns"])
    assert not set(SEGMENT_COLUMNS) & set(table["json_columns"])
    assert not set(SEGMENT_COLUMNS) & set(table["token_rows"]["columns"])
    active = list(RawSource(out, "ccpl", tables).records("records"))
    assert build_token(active[0].cells)["children"][0]["text"] == "kot"
    deferred = (
        (out / "deferred" / "ccpl" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    row = dict(
        zip(deferred[0].split("\t"), deferred[1].split("\t"), strict=True)
    )
    assert row["orth"] == '"kupiłam"'
    assert row["segments.orth"] == '["kupiła","m"]'
    assert row["segments.lex.base"] == '[["kupić"],["być"]]'
    assert row["segments.ns"] == "[true,false]"
    assert row[DEFER_REASON_COLUMN] == SPARSE_COLUMN_REASON
    assert row[DEFER_COLUMNS_COLUMN] == ",".join(SEGMENT_COLUMNS)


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
    result = export_source_words(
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
        read_raw_records(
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


def test_stage00b_nested_objects_roundtrip_all_sources(tmp_path: Path) -> None:
    """Nested-object list columns flatten and reconstruct losslessly."""
    sources = tmp_path / "sources"
    for src in (
        "kaikki_enwiktionary",
        "kaikki_plwiktionary",
        "obserwatorium_uw",
    ):
        write_manifest(sources, src)

    en_record = {
        "word": "pies",
        "head_templates": [
            {
                "name": "pl-noun",
                "args": {"1": "m-anml", "2": "psa"},
            }
        ],
        "etymology_templates": [
            {"name": "inh", "args": {"1": "pl", "2": "sla-pro", "3": "*pьsъ"}},
            {"name": "empty", "args": {}},
        ],
        "senses": [
            {
                "tags": ["animate", "masculine", "animal-not-person"],
                "categories": [
                    {
                        "name": "Polish nouns",
                    }
                ],
                "form_of": [{"word": "piesek"}],
            },
        ],
        "dataset": "kaikki_enwiktionary",
    }
    pl_record = {
        "word": "kot",
        "senses": [
            {
                "glosses": ["zwierzę"],
                "categories": [
                    {"name": "rzeczowniki", "kind": "other", "source": "w"}
                ],
            },
        ],
        "dataset": "kaikki_plwiktionary",
    }
    uw_record = {
        "headword": "kot",
        "fields": [{"label": "Odsyłacze", "text": "x", "html": "<p>x</p>"}],
        "senses": [
            {
                "fields": [
                    {"label": "Definicja", "text": "d", "html": "<p>d</p>"}
                ],
            },
        ],
        "tags": [{"label": "rzecz."}],
        "dataset": "obserwatorium_uw",
    }

    for src, fname, rec, jcols in (
        (
            "kaikki_enwiktionary",
            "en.jsonl.gz",
            en_record,
            ["word", "head_templates", "etymology_templates", "senses"],
        ),
        (
            "kaikki_plwiktionary",
            "pl.jsonl.gz",
            pl_record,
            ["word", "senses"],
        ),
        (
            "obserwatorium_uw",
            "uw.jsonl",
            uw_record,
            ["headword", "fields", "senses", "tags"],
        ),
    ):
        raw_dir = tmp_path / f"raw_{src}"
        out_dir = tmp_path / f"out_{src}"
        write_raw_jsonl(raw_dir, src, fname, [rec], json_columns=jcols)
        export_source_words(
            SourceWordsOptions(
                raw_dir=raw_dir,
                sources_dir=sources,
                output_dir=out_dir,
                sources=(src,),
            )
        )
        summary = load_yaml_mapping(
            (out_dir / "SUMMARY.yaml").read_text("utf-8")
        )
        table = summary["tables"][src][fname]["records"]
        read_back = list(
            read_raw_records(out_dir / table["path"], fname, "records", table)
        )
        assert len(read_back) == 1
        for col in jcols:
            assert json.loads(read_back[0].cells[col]) == rec[col]


def test_cell_has_non_null_and_sparse_hits() -> None:
    """Trigger only on cells with at least one non-null element."""
    assert not cell_has_non_null("")
    assert not cell_has_non_null("null")
    assert not cell_has_non_null("[]")
    assert not cell_has_non_null("[null]")
    assert not cell_has_non_null("[null,null,null]")
    assert not cell_has_non_null("[[null],[null,null]]")
    assert not cell_has_non_null("[[],[]]")
    assert cell_has_non_null('["Pred"]')
    assert cell_has_non_null('[null,[null,"note"]]')
    assert cell_has_non_null('[null,"Yes"]')
    assert cell_has_non_null("plain")
    assert not cell_has_value("")
    assert not cell_has_value('""')
    assert not cell_has_value('"   "')
    assert not cell_has_value("[null]")
    assert not cell_has_value("[[]]")
    assert cell_has_value('"pl-noun"')
    assert cell_has_value('[["Polish nouns"]]')
    row = {
        "a": "[null]",
        "b": '["Plur"]',
        "c": '["Yes"]',
    }
    assert sparse_hits(row, ("a", "b", "c")) == ("b", "c")
    assert missing_required_hits(
        {"a": '""', "b": '"ok"', "c": "[[]]"}, ("a", "b", "c")
    ) == ("a", "c")


def test_stage00b_unisegments_defers_and_drops_sparse_ud_feats(
    tmp_path: Path,
) -> None:
    """UniSegments defers >99%-null UD_feats rows and drops them."""
    sources = tmp_path / "sources"
    write_manifest(sources, "unisegments_metamorphosis")

    def make_rec(form: str, lemma: str, feats: str) -> dict[str, Any]:
        """Build a record dict with the given form, lemma and feats."""
        payload = json.dumps(
            {
                "UD_feats": feats,
                "segmentation": [{"span": [0, len(form)]}],
            }
        )
        return {
            "form": form,
            "lemma": lemma,
            "upos": "NOUN",
            "segmentation": form,
            "annotation_json": payload,
            "dataset": "unisegments_metamorphosis",
        }

    records = [
        make_rec("kot", "kot", "Case=Nom|Number=Sing"),
        make_rec("między", "między", "AdpType=Prep"),
        make_rec("jako", "jako", "ConjType=Pred"),
        make_rec("wasze", "wasz", "Number[psor]=Plur|Poss=Yes"),
        make_rec("widać", "widać", "VerbType=Quasi"),
        make_rec("obaj", "oba", "NumForm=Word"),
        make_rec("kilka", "kilka", "NumType=Card"),
        make_rec("nich", "on", "PrepCase=Pre|Variant=Long"),
        make_rec("byś", "być", "Clitic=Yes"),
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "unisegments_metamorphosis",
        "pol-Metamorphosis.useg",
        records,
        json_columns=[],
    )
    out = tmp_path / "00b"
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("unisegments_metamorphosis",),
        )
    )
    expected_deferred = 8
    assert result.records == 1
    assert result.deferred == expected_deferred

    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["unisegments_metamorphosis"][
        "pol-Metamorphosis.useg"
    ]["records"]
    dropped = [
        "annotation_json.UD_feats.AdpType",
        "annotation_json.UD_feats.Clitic",
        "annotation_json.UD_feats.ConjType",
        "annotation_json.UD_feats.Number[psor]",
        "annotation_json.UD_feats.NumForm",
        "annotation_json.UD_feats.NumType",
        "annotation_json.UD_feats.Poss",
        "annotation_json.UD_feats.PrepCase",
        "annotation_json.UD_feats.Variant",
        "annotation_json.UD_feats.VerbType",
    ]
    assert table[SPARSE_COLUMNS_KEY] == dropped
    assert not set(dropped) & set(table["columns"])
    assert not set(dropped) & set(table["json_columns"])
    assert "annotation_json.UD_feats.Case" in table["columns"]

    deferred_info = table["deferred_file"]
    assert deferred_info["path"] == (
        "deferred/unisegments_metamorphosis/records.tsv"
    )
    assert deferred_info["rows"] == expected_deferred
    assert deferred_info["reasons"] == {
        SPARSE_COLUMN_REASON: expected_deferred
    }
    both_cols = (
        "annotation_json.UD_feats.Number[psor],annotation_json.UD_feats.Poss"
    )
    prep_variant = (
        "annotation_json.UD_feats.PrepCase,annotation_json.UD_feats.Variant"
    )
    assert deferred_info["by_columns"] == {
        "annotation_json.UD_feats.AdpType": 1,
        "annotation_json.UD_feats.Clitic": 1,
        "annotation_json.UD_feats.ConjType": 1,
        both_cols: 1,
        "annotation_json.UD_feats.NumForm": 1,
        "annotation_json.UD_feats.NumType": 1,
        prep_variant: 1,
        "annotation_json.UD_feats.VerbType": 1,
    }

    active_lines = (
        (out / "unisegments_metamorphosis" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    active_header = active_lines[0].split("\t")
    assert not set(dropped) & set(active_header)
    assert len(active_lines) == TWO

    d_lines = (
        (out / "deferred" / "unisegments_metamorphosis" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_header = d_lines[0].split("\t")
    assert set(dropped) <= set(d_header)
    d_rows = [
        dict(zip(d_header, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    assert [r["form"] for r in d_rows] == [
        "między",
        "jako",
        "wasze",
        "widać",
        "obaj",
        "kilka",
        "nich",
        "byś",
    ]
    assert all(r[DEFER_REASON_COLUMN] == SPARSE_COLUMN_REASON for r in d_rows)
    assert d_rows[2][DEFER_COLUMNS_COLUMN] == both_cols
    assert d_rows[6][DEFER_COLUMNS_COLUMN] == prep_variant

    # Stage 00c reads the active table without the dropped columns.
    raw_00b = RawSource(
        out,
        "unisegments_metamorphosis",
        summary["tables"]["unisegments_metamorphosis"],
    )
    read_back = list(raw_00b.records("records"))
    assert len(read_back) == 1
    assert read_back[0].cells["form"] == "kot"
    restored = json.loads(
        read_back[0].cells["annotation_json"].replace('\\"', '"')
    )
    assert restored["UD_feats"] == "Case=Nom|Number=Sing"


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
    en_res = export_source_words(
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
    pl_res = export_source_words(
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


def test_stage00b_sparse_deferral_for_uw_and_plwordnet(
    tmp_path: Path,
) -> None:
    """UW defers sparse rows and plWordNet single relations."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    write_manifest(sources, "plwordnet")

    # Obserwatorium UW: sparse labeled html defers; active round-trips.
    uw_raw = tmp_path / "raw_uw"
    uw_out = tmp_path / "out_uw"
    write_raw_jsonl(
        uw_raw,
        "obserwatorium_uw",
        "uw.jsonl",
        [
            {
                "headword": "kot",
                "fields": [
                    {
                        "label": "Informacja o pochodzeniu jednostki",
                        "text": "x",
                        "html": "x",
                    }
                ],
                "dataset": "obserwatorium_uw",
            },
            {
                "headword": "pies",
                "fields": [{"label": "Wymowa", "text": "p", "html": "<p>p"}],
                "dataset": "obserwatorium_uw",
            },
        ],
        json_columns=["headword", "fields"],
    )
    uw_res = export_source_words(
        SourceWordsOptions(
            raw_dir=uw_raw,
            sources_dir=sources,
            output_dir=uw_out,
            sources=("obserwatorium_uw",),
        )
    )
    assert uw_res.records == 1
    assert uw_res.deferred == 1
    uw_sum = load_yaml_mapping((uw_out / "SUMMARY.yaml").read_text("utf-8"))
    uw_tbl = uw_sum["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    assert "fields.Wymowa.html" not in uw_tbl["columns"]
    uw_back = list(
        RawSource(
            uw_out,
            "obserwatorium_uw",
            uw_sum["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert len(uw_back) == 1
    assert json.loads(uw_back[0].cells["headword"]) == "kot"

    # 4. plWordNet synsets: a relation with a note defers alone.
    wn_raw = tmp_path / "raw_wn"
    wn_out = tmp_path / "out_wn"
    syn_path = wn_raw / "plwordnet" / "synsets.jsonl"
    syn_path.parent.mkdir(parents=True, exist_ok=True)
    syn_records = [
        {
            "position": 1,
            "id": "plwn-syn-1",
            "record": {
                "tag": "Synset",
                "attributes": {
                    "id": "plwn-syn-1",
                    "ili": "i1",
                    "partOfSpeech": "n",
                },
                "children": [
                    {
                        "tag": "SynsetRelation",
                        "attributes": {
                            "target": "plwn-syn-2",
                            "relType": "hypernym",
                        },
                    }
                ],
            },
            "dataset": "plwordnet",
        },
        {
            "position": 2,
            "id": "plwn-syn-2",
            "record": {
                "tag": "Synset",
                "attributes": {
                    "id": "plwn-syn-2",
                    "ili": "i2",
                    "partOfSpeech": "n",
                },
                "children": [
                    {
                        "tag": "SynsetRelation",
                        "attributes": {
                            "target": "plwn-syn-1",
                            "relType": "other",
                            "note": "Export compatibility: rare",
                            f"{PLWN_DC}relation": "other",
                        },
                    },
                    {
                        "tag": "SynsetRelation",
                        "attributes": {
                            "target": "plwn-syn-1",
                            "relType": "hyponym",
                        },
                    },
                ],
            },
            "dataset": "plwordnet",
        },
    ]
    syn_path.write_text(
        "".join(
            json.dumps(rec, ensure_ascii=False) + "\n" for rec in syn_records
        ),
        encoding="utf-8",
    )
    entry_record = {
        "position": 1,
        "id": "plwn-ent-1",
        "written_form": "kot",
        "part_of_speech": "n",
        "record": {
            "tag": "LexicalEntry",
            "children": [
                {"tag": "Lemma"},
                *(
                    {
                        "tag": "Sense",
                        "attributes": {
                            "id": f"plwn-unt-{number}",
                            "synset": f"plwn-syn-{number}",
                        },
                    }
                    for number in (1, 2)
                ),
            ],
        },
        "dataset": "plwordnet",
    }
    (syn_path.parent / "lexical_entries.jsonl").write_text(
        json.dumps(entry_record) + "\n", encoding="utf-8"
    )
    (wn_raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "stage": "00a_raw_sources",
                "tables": {
                    "plwordnet": {
                        "wn.xml.gz": {
                            "lexical_entries": {
                                "path": "plwordnet/lexical_entries.jsonl",
                                "columns": list(entry_record),
                                "json_columns": ["record"],
                            },
                            "synsets": {
                                "path": "plwordnet/synsets.jsonl",
                                "rows": TWO,
                                "columns": [
                                    "position",
                                    "id",
                                    "record",
                                    "dataset",
                                ],
                                "json_columns": ["record"],
                            },
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    wn_res = export_source_words(
        SourceWordsOptions(
            raw_dir=wn_raw,
            sources_dir=sources,
            output_dir=wn_out,
            sources=("plwordnet",),
        )
    )
    assert wn_res.records == TWO + 1
    assert wn_res.deferred == 0
    wn_sum = load_yaml_mapping((wn_out / "SUMMARY.yaml").read_text("utf-8"))
    wn_tbl = wn_sum["tables"]["plwordnet"]["wn.xml.gz"]["synsets"]
    assert "record.children.attributes.note" not in wn_tbl["columns"]
    assert wn_tbl["deferred_synset_relations_file"]["rows"] == 1
    wn_back = list(
        RawSource(wn_out, "plwordnet", wn_sum["tables"]["plwordnet"]).records(
            "synsets"
        )
    )
    assert [row.cells["id"] for row in wn_back] == ["plwn-syn-1", "plwn-syn-2"]
    assert [
        [
            child["attributes"]["relType"]
            for child in json.loads(row.cells["record"])["children"]
        ]
        for row in wn_back
    ] == [["hypernym"], ["hyponym"]]


def test_stage00b_unwraps_new_singleton_lists_and_defers_multi(
    tmp_path: Path,
) -> None:
    """Kaikki EN/PL and UniSegments unwrap list columns and defer."""
    sources = tmp_path / "sources"
    for src in (
        "kaikki_enwiktionary",
        "kaikki_plwiktionary",
        "unisegments_metamorphosis",
    ):
        write_manifest(sources, src)

    # 1. Kaikki EN: categories.name is deferred regardless of length.
    en_raw = tmp_path / "raw_en_cat"
    en_out = tmp_path / "out_en_cat"
    write_raw_jsonl(
        en_raw,
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        [
            {
                "word": "bez",
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "kot",
                "categories": [{"name": "Polish nouns"}],
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "pies",
                "categories": [
                    {"name": "Polish nouns"},
                    {"name": "Polish lemmas"},
                ],
                "dataset": "kaikki_enwiktionary",
            },
        ],
        json_columns=["word", "categories"],
    )
    en_res = export_source_words(
        SourceWordsOptions(
            raw_dir=en_raw,
            sources_dir=sources,
            output_dir=en_out,
            sources=("kaikki_enwiktionary",),
        )
    )
    assert en_res.records == 1
    assert en_res.deferred == TWO
    en_sum = load_yaml_mapping((en_out / "SUMMARY.yaml").read_text("utf-8"))
    en_tbl = en_sum["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    assert "categories.name" not in en_tbl["columns"]
    assert "categories.name" not in en_tbl.get(UNWRAPPED_LISTS_KEY, [])
    en_def = (
        (en_out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    en_dhdr = en_def[0].split("\t")
    en_drows = [
        dict(zip(en_dhdr, ln.split("\t"), strict=True)) for ln in en_def[1:]
    ]
    assert [r["word"] for r in en_drows] == ['"kot"', '"pies"']
    assert [r["categories.name"] for r in en_drows] == [
        '["Polish nouns"]',
        '["Polish nouns","Polish lemmas"]',
    ]
    en_back = list(
        RawSource(
            en_out,
            "kaikki_enwiktionary",
            en_sum["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert [json.loads(r.cells["word"]) for r in en_back] == ["bez"]

    # 2. Kaikki PL: etymology_texts unwraps; raw_tags always defers.
    pl_raw = tmp_path / "raw_pl_lists"
    pl_out = tmp_path / "out_pl_lists"
    write_raw_jsonl(
        pl_raw,
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        [
            {
                "word": "kot",
                "etymology_texts": ["prasł."],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "pies",
                "etymology_texts": ["a", "b"],
                "raw_tags": ["x", "y"],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "lis",
                "etymology_texts": ["prasł."],
                "raw_tags": ["pot."],
                "dataset": "kaikki_plwiktionary",
            },
        ],
        json_columns=["word", "etymology_texts", "raw_tags"],
    )
    pl_res = export_source_words(
        SourceWordsOptions(
            raw_dir=pl_raw,
            sources_dir=sources,
            output_dir=pl_out,
            sources=("kaikki_plwiktionary",),
        )
    )
    assert (pl_res.records, pl_res.deferred) == (1, TWO)
    pl_sum = load_yaml_mapping((pl_out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = pl_sum["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert "raw_tags" not in pl_tbl["columns"]
    assert "raw_tags" not in pl_tbl[UNWRAPPED_LISTS_KEY]
    pl_lines = (
        (pl_out / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    pl_row = dict(
        zip(pl_lines[0].split("\t"), pl_lines[1].split("\t"), strict=True)
    )
    assert pl_row["etymology_texts"] == '"prasł."'
    pl_back = list(
        RawSource(
            pl_out,
            "kaikki_plwiktionary",
            pl_sum["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(pl_back[0].cells["etymology_texts"]) == ["prasł."]

    # 3. UniSegments: single-token UD_feats unwrap; multi-token defers.
    us_raw = tmp_path / "raw_us_lists"
    us_out = tmp_path / "out_us_lists"

    write_raw_jsonl(
        us_raw,
        "unisegments_metamorphosis",
        "pol-Metamorphosis.useg",
        [
            us_rec("kot", "Case=Nom|Number=Sing"),
            us_rec("miałam", "Aspect=Imp||Clitic=Yes|Person=1"),
        ],
        json_columns=[],
    )
    us_res = export_source_words(
        SourceWordsOptions(
            raw_dir=us_raw,
            sources_dir=sources,
            output_dir=us_out,
            sources=("unisegments_metamorphosis",),
        )
    )
    assert us_res.records == 1
    assert us_res.deferred == 1
    us_sum = load_yaml_mapping((us_out / "SUMMARY.yaml").read_text("utf-8"))
    us_lines = (
        (us_out / "unisegments_metamorphosis" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    us_row = dict(
        zip(us_lines[0].split("\t"), us_lines[1].split("\t"), strict=True)
    )
    assert us_row["annotation_json.UD_feats.Case"] == '"Nom"'
    assert us_row["annotation_json.UD_feats.Gender"] == "null"
    us_back = list(
        RawSource(
            us_out,
            "unisegments_metamorphosis",
            us_sum["tables"]["unisegments_metamorphosis"],
        ).records("records")
    )
    restored = json.loads(
        us_back[0].cells["annotation_json"].replace('\\"', '"')
    )
    assert restored["UD_feats"] == "Case=Nom|Number=Sing"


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
    result = export_source_words(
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
    result = export_source_words(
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


def test_stage00b_kaikki_en_strips_admin_categories(tmp_path: Path) -> None:
    """Drop category metadata and strip admin categories."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    admin_cats = [
        {"name": "Pages using catfix", "kind": "other"},
        {"name": "Pages using etymon with no ID", "kind": "other"},
        {"name": "Pages with 1 entry", "kind": "other", "source": "w"},
        {"name": "Pages with 5 entries", "kind": "other", "source": "w"},
        {"name": "Pages with entries", "kind": "other", "source": "w"},
        {"name": "Pages with etymology trees", "kind": "other"},
        {"name": "Pages with etymon", "kind": "other"},
        {
            "name": "Polish entries referencing missing etymons",
            "kind": "other",
        },
        {
            "name": "Polish entries with Template:pl-pr with extra",
            "kind": "other",
        },
        {"name": "Polish entries with etymology texts", "kind": "other"},
        {
            "name": "Polish entries with incorrect language header",
            "kind": "other",
            "source": "w+disamb",
            "_dis": "50 50",
        },
        {"name": "Polish links with manual fragments", "kind": "other"},
        {
            "name": "Latin links with redundant target parameters",
            "kind": "other",
        },
        {
            "name": "Polish links with redundant alt parameters",
            "kind": "other",
        },
        {"name": "Polish links with redundant wikilinks", "kind": "other"},
    ]
    records: list[dict[str, Any]] = [
        {
            "word": "kota",
            "head_templates": [{"name": "head", "args": {"1": "pl"}}],
            "senses": [
                {
                    "glosses": ["genitive of kot"],
                    "tags": ["form-of"],
                    "categories": admin_cats,
                }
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
                    "categories": [
                        *admin_cats,
                        {"name": "Polish nouns", "kind": "other"},
                        {"name": "Greater Poland Polish", "kind": "other"},
                    ],
                },
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "pies",
            "head_templates": [
                {"name": "pl-noun", "args": {"1": "m-anml", "dim": "piesek"}}
            ],
            "senses": [
                {
                    "glosses": ["dog"],
                    "tags": ["masculine", "animal-not-person"],
                    "categories": admin_cats,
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
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    assert (result.records, result.deferred) == (TWO, 1)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    for skipped in (
        "senses.categories.kind",
        "senses.categories.source",
        "senses.categories._dis",
    ):
        assert skipped not in table["columns"]
    assert table[FILTERED_VALUES_KEY] == {
        "senses.categories.name": list(KAIKKI_EN_ADMIN_CATEGORIES),
    }
    assert table[FILTERED_VALUE_PATTERNS_KEY] == {
        "senses.categories.name": list(KAIKKI_EN_ADMIN_CATEGORY_PATTERNS),
    }
    lines = (
        (out / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    assert "senses.categories.name" not in hdr
    cat_lines = (
        (out / "kaikki_enwiktionary" / "records_categories.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert cat_lines[0] == "record_row\tcategory"
    cat_rows = [ln.split("\t") for ln in cat_lines[1:]]
    assert cat_rows == [
        ["2", '"Polish nouns"'],
        ["2", '"Greater Poland Polish"'],
    ]
    d_lines = (
        (out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_row = dict(
        zip(d_lines[0].split("\t"), d_lines[1].split("\t"), strict=True)
    )
    assert "Pages with 1 entry" in d_row["senses.categories.name"]
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["senses"])[0]["categories"] == []
    senses_kot = json.loads(read_back[1].cells["senses"])
    assert senses_kot[0]["categories"] == [
        {"name": "Polish nouns"},
        {"name": "Greater Poland Polish"},
    ]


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
    result = export_source_words(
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
    result = export_source_words(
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
    words_path = extract_words(raw_src, extracted)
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


def test_collapse_and_expand_uniform_lists() -> None:
    """Uniform lists collapse to a scalar and expand via a sibling."""
    assert collapse_uniform_cell('["declension","declension"]') == (
        '"declension"'
    )
    assert collapse_uniform_cell("[null,null]") == "null"
    assert collapse_uniform_cell('["declension",null]') == (
        '["declension",null]'
    )
    assert collapse_uniform_cell("[]") == "[]"
    assert collapse_uniform_cell("") == ""
    expanded = expand_uniform_cells(
        {"forms.form": '["a","b"]', "forms.source": '"declension"'},
        ("forms.source",),
        {"forms": ("form", "source")},
    )
    assert expanded["forms.source"] == '["declension","declension"]'
    mixed = expand_uniform_cells(
        {"forms.form": '["a","b"]', "forms.source": '["declension",null]'},
        ("forms.source",),
        {"forms": ("form", "source")},
    )
    assert mixed["forms.source"] == '["declension",null]'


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
    export_source_words(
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
    result = export_source_words(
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
        in sample_summary["tables"]
    )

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

    # Stage 00c reads active rows with synchronized headers and forms.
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


def test_stage00b_kaikki_en_normalizes_forms_tags_dictionary(
    tmp_path: Path,
) -> None:
    """Replace repeated ``forms.tags`` with schema IDs and restore."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    sense_kot = {
        "glosses": ["word"],
        "tags": ["masculine", "animal-not-person"],
        "id": "en-kot-pl-noun-AbCdEf16",
        "categories": [{"name": "Polish nouns"}],
    }
    sense_pies = {
        "glosses": ["word"],
        "tags": ["masculine", "animal-not-person"],
        "id": "en-pies-pl-noun-AbCdEf16",
        "categories": [{"name": "Polish nouns"}],
    }
    sense_live = {
        "glosses": ["word"],
        "tags": ["masculine", "not-comparable"],
        "id": "en-live-pl-adv-AbCdEf16",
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
            "word": "pies",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-anml"}}],
            "forms": [
                {"form": "psa", "source": "declension", "tags": ["genitive"]},
                {"form": "psy", "source": "declension", "tags": ["plural"]},
            ],
            "senses": [sense_pies],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "live",
            "pos": "adv",
            "head_templates": [{"name": "pl-adv", "args": {"1": "-"}}],
            "forms": [
                {"form": "lajw", "tags": ["alternative"]},
            ],
            "senses": [sense_live],
            "dataset": "kaikki_enwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=["word", "pos", "head_templates", "forms", "senses"],
    )
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    dict_meta = table[DICTIONARY_COLUMNS_KEY]["forms.tags"]
    assert dict_meta["path"] == "kaikki_enwiktionary/forms_tags_schemas.tsv"
    assert dict_meta["rows"] == TWO
    assert dict_meta["key_column"] == "schema_id"
    assert dict_meta["value_column"] == "forms.tags"
    assert "forms.tags" not in table["json_columns"]

    sample_summary = load_yaml_mapping(
        (out / "sample_SUMMARY.yaml").read_text("utf-8")
    )
    assert (
        "kaikki_enwiktionary/sample_forms_tags_schemas.tsv"
        in sample_summary["tables"]
    )

    lines = (
        (out / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert [r["forms.tags"] for r in rows] == ["1", "1", "2"]

    schema_lines = (
        (out / "kaikki_enwiktionary" / "forms_tags_schemas.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert schema_lines == [
        "schema_id\tforms.tags",
        '1\t[["genitive"],["plural"]]',
        '2\t[["alternative"]]',
    ]

    # Stage 00c reconstructs original forms losslessly from dictionary.
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["forms"]) == expected["forms"]


def test_fill_json_shape_preserves_nesting_and_nulls() -> None:
    """Shape filling mirrors list depth and keeps nulls intact."""
    assert fill_json_shape('[["a","b"],null,[]]', "other") == (
        '[["other","other"],null,[]]'
    )
    assert fill_json_shape("[null]", "w") == "[null]"
    assert fill_json_shape("", "w") == ""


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
    result = export_source_words(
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

    # Stage 00c restores dataset, pos, and full categories losslessly.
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
    result = export_source_words(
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
                {"form": "zamku", "sense_index": "1.1", "tags": ["genitive"]},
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
    export_source_words(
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
    assert exc_lines[1:] == ["2\t", '3\t["1.1","1.2"]']

    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["forms"]) == expected["forms"]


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
                    "form": "będę czytać",
                    "tags": ["singular", "future"],
                    "sense_index": "1.1",
                },
                {
                    "form": "będę czytać",
                    "tags": ["singular", "future"],
                    "sense_index": "1.1",
                },
                {
                    "form": "będę czytać",
                    "tags": ["singular", "future"],
                    "sense_index": "1.2",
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
    export_source_words(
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
        records[0]["forms"][2],
        records[0]["forms"][3],
    ]
    assert json.loads(read_back[0].cells["related"]) == [
        records[0]["related"][0],
        records[0]["related"][2],
        records[0]["related"][3],
    ]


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
    result = export_source_words(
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

    # Stage 00c reconstructs categories with matching kind/source.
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
    export_source_words(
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
        "senses": [],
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
            "senses": [],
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
            "senses": [],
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
    result = export_source_words(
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
            "senses": [],
            "tags": [{"label": "Wykrzyknik"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "kot",
            "fields": [
                {
                    "label": "Odsyłacze",
                    "text": "zob. kotek",
                    "html": "<a>k</a>",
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
    result = export_source_words(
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

    # Stage 00c restores 0-sense and 1-sense rows losslessly.
    read_back = list(
        RawSource(
            out,
            "obserwatorium_uw",
            summary["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert len(read_back) == TWO
    assert json.loads(read_back[0].cells["senses"]) == []
    assert json.loads(read_back[1].cells["senses"]) == records[1]["senses"]


def test_stage00b_uw_splits_html_into_companion_table(
    tmp_path: Path,
) -> None:
    """Move UW ``.html`` columns into ``html_fields.tsv`` losslessly."""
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
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["headword", "fields", "senses", "tags"],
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
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    assert not any(c.endswith(".html") for c in table["columns"])
    assert "fields.Odsyłacze.text" in table["columns"]
    assert "senses.fields.Definicja.text" in table["columns"]

    html_meta = table[COMPANION_TABLES_KEY]["html_fields"]
    assert html_meta["path"] == "obserwatorium_uw/html_fields.tsv"
    expected_html_rows = 3
    assert html_meta["rows"] == expected_html_rows
    assert html_meta["key_column"] == "record_row"
    assert html_meta["long_field_column"] == "field"
    assert html_meta["long_format_column"] == "html"
    assert "fields.Odsyłacze.html" in html_meta["value_columns"]
    assert "senses.fields.Definicja.html" in html_meta["value_columns"]

    html_lines = (
        (out / "obserwatorium_uw" / "html_fields.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    html_hdr = html_lines[0].split("\t")
    assert html_hdr == ["record_row", "field", "html"]
    html_rows = [
        dict(zip(html_hdr, ln.split("\t"), strict=True))
        for ln in html_lines[1:]
    ]
    assert [(r["record_row"], r["field"]) for r in html_rows] == [
        ("1", "fields.Odsyłacze.html"),
        ("1", "senses.fields.Definicja.html"),
        ("2", "fields.Informacja o pochodzeniu jednostki.html"),
    ]
    assert "/h/szklo" in html_rows[0]["html"]
    assert "<em>pierwsze</em>" in html_rows[1]["html"]
    assert "/h/ekran" in html_rows[2]["html"]

    # Stage 00c stream-joins HTML back onto both homograph records.
    read_back = list(
        RawSource(
            out,
            "obserwatorium_uw",
            summary["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert len(read_back) == TWO
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["fields"]) == expected["fields"]
        assert json.loads(rec.cells["senses"]) == expected["senses"]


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
            "senses": [],
            "tags": [{"label": "Rzeczownik"}, {"label": "Derywat prosty"}],
            "dataset": "obserwatorium_uw",
        },
        {
            "headword": "pies",
            "fields": std_field,
            "senses": [],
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
    export_source_words(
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

    # Stage 00c restores sorted label lists.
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
                    "text": "zob. cel\u200b",
                    "html": "<p>zob.\r\ncel\xad</p>",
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
            "senses": [],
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
    export_source_words(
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
        "fields.Odsyłacze.text",
        "fields.Informacje dodatkowe.text",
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
        "html": "<p>znaczenie\nkoniec</p>",
    }
    assert json.loads(red_back[0].cells["fields"]) == [
        {"label": "Odsyłacze", "text": "zob. cel", "html": "<p>zob.\ncel</p>"}
    ]
    assert json.loads(red_back[0].cells["senses"]) == []
    assert json.loads(red_back[0].cells["tags"]) == [
        {"label": "Odsyłacz"},
        {"label": "Rzeczownik"},
    ]
    assert json.loads(rec_back[1].cells["tags"]) == [
        {"label": "Odsyłacz"},
        {"label": "Rzeczownik"},
    ]


def test_stage00b_plwordnet_stage4_constants_id_and_strip(
    tmp_path: Path,
) -> None:
    """Drop plWordNet dataset/entry id and trim whitespace."""
    sources = tmp_path / "sources"
    write_manifest(sources, "plwordnet")
    raw_wn = tmp_path / "raw_wn"
    wn_out = tmp_path / "out_wn"
    ent_path = raw_wn / "plwordnet" / "lexical_entries.jsonl"
    ent_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "position": 42,
        "id": "plwn-ent-42",
        "written_form": "budynkowy ",
        "part_of_speech": "a",
        "record": {
            "tag": "LexicalEntry",
            "children": [
                {
                    "tag": "Lemma",
                    "attributes": {
                        "writtenForm": "budynkowy ",
                        "partOfSpeech": "a",
                    },
                },
                {
                    "tag": "Sense",
                    "attributes": {"id": "plwn-unt-7", "synset": "plwn-syn-9"},
                    "children": [{"tag": "Example", "text": "  przykład\n"}],
                },
            ],
        },
        "dataset": "plwordnet",
    }
    syn_path = raw_wn / "plwordnet" / "synsets.jsonl"
    synset = {
        "position": 9,
        "id": "plwn-syn-9",
        "record": {
            "tag": "Synset",
            "attributes": {
                "id": "plwn-syn-9",
                "ili": "i1",
                "partOfSpeech": "a",
            },
            "children": [{"tag": "Definition", "text": " opis synsetu "}],
        },
        "dataset": "plwordnet",
    }
    ent_path.write_text(json.dumps(entry, ensure_ascii=False) + "\n", "utf-8")
    syn_path.write_text(json.dumps(synset, ensure_ascii=False) + "\n", "utf-8")
    (raw_wn / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "plwordnet": {
                        "wn.xml.gz": {
                            "lexical_entries": {
                                "path": "plwordnet/lexical_entries.jsonl",
                                "columns": list(entry),
                                "json_columns": ["record"],
                            },
                            "synsets": {
                                "path": "plwordnet/synsets.jsonl",
                                "columns": list(synset),
                                "json_columns": ["record"],
                            },
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    export_source_words(
        SourceWordsOptions(
            raw_dir=raw_wn,
            sources_dir=sources,
            output_dir=wn_out,
            sources=("plwordnet",),
        )
    )
    summary = load_yaml_mapping((wn_out / "SUMMARY.yaml").read_text("utf-8"))
    wn_tbls = summary["tables"]["plwordnet"]["wn.xml.gz"]
    le_meta = wn_tbls["lexical_entries"]
    syn_meta = wn_tbls["synsets"]
    assert "dataset" not in le_meta["columns"]
    assert "id" not in le_meta["columns"]
    assert le_meta["columns"] == ["position", "written_form", "part_of_speech"]
    assert le_meta["constant_columns"] == {"dataset": "plwordnet"}
    assert le_meta["derived_template_columns"] == {
        "id": {"source": "position", "prefix": "plwn-ent-"}
    }
    assert le_meta["plwordnet_entries"]["unit_id_prefix"] == "plwn-unt-"
    assert "dataset" not in syn_meta["columns"]
    assert syn_meta["columns"] == ["id", "ili", "definition"]
    assert syn_meta["plwordnet_synsets"]["synset_id_prefix"] == "plwn-syn-"
    raw = RawSource(wn_out, "plwordnet", summary["tables"]["plwordnet"])
    le_back = next(iter(raw.records("lexical_entries")))
    syn_back = next(iter(raw.records("synsets")))
    assert le_back.cells["id"] == "plwn-ent-42"
    assert le_back.cells["dataset"] == "plwordnet"
    assert le_back.cells["written_form"] == "budynkowy"
    assert json.loads(le_back.cells["record"]) == {
        "children": [
            {"tag": "Lemma"},
            {
                "tag": "Sense",
                "attributes": {
                    "id": "plwn-unt-7",
                    "synset": "plwn-syn-9",
                },
                "children": [{"tag": "Example", "text": "przykład"}],
            },
        ]
    }
    assert syn_back.cells["id"] == "plwn-syn-9"
    assert syn_back.cells["position"] == "9"
    assert json.loads(syn_back.cells["record"]) == {
        "attributes": {"ili": "i1", "partOfSpeech": "a"},
        "children": [{"tag": "Definition", "text": "opis synsetu"}],
    }


def test_stage00b_wiktionary_affixes_cleanup_and_split(
    tmp_path: Path,
) -> None:
    """Clean Wiktionary affix placeholders, ellipsis, and split."""
    sources = tmp_path / "sources"
    write_manifest(sources, "wiktionary_prefixes")
    write_manifest(sources, "wiktionary_suffixes")
    pref_rows = [
        {
            "prefix": "arcy-",
            "variants": "-",
            "meaning_en": "arch-",
            "meaning_pl": "…wskazujący na zwierzchnictwo",
            "source_languages": "-",
            "etymology_pl": "-",
            "examples": "arcymistrz",
            "sources": "en,pl",
            "dataset": "wiktionary_prefixes",
        },
    ]
    suff_rows = [
        {
            "suffix": "-owy",
            "kind": "suffix",
            "variants": "-",
            "meaning_en": "relating to",
            "meaning_pl": "… tworzący przymiotniki",
            "source_languages": "-",
            "etymology_pl": "< (1.2) test",
            "examples": "domowy",
            "sources": "en,pl",
            "dataset": "wiktionary_suffixes",
        },
        {
            "suffix": "-a",
            "kind": "suffix_form",
            "variants": "-",
            "meaning_en": "noun form of -ek",
            "meaning_pl": "-",
            "source_languages": "-",
            "etymology_pl": "-",
            "examples": "-",
            "sources": "en",
            "dataset": "wiktionary_suffixes",
        },
    ]
    pref_cols = list(pref_rows[0])
    suff_cols = list(suff_rows[0])
    write_raw_jsonl(
        tmp_path / "raw_pref",
        "wiktionary_prefixes",
        "prefixes.tsv",
        pref_rows,
        json_columns=[],
    )
    write_raw_jsonl(
        tmp_path / "raw_suff",
        "wiktionary_suffixes",
        "suffixes.tsv",
        suff_rows,
        json_columns=[],
    )
    assert pref_cols[0] == "prefix"
    assert suff_cols[0] == "suffix"
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw_pref",
            sources_dir=sources,
            output_dir=out,
            sources=("wiktionary_prefixes",),
        )
    )
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw_suff",
            sources_dir=sources,
            output_dir=out,
            sources=("wiktionary_suffixes",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pref_meta = summary["tables"]["wiktionary_prefixes"]["prefixes.tsv"][
        "records"
    ]
    assert pref_meta["constant_columns"] == {"dataset": "wiktionary_prefixes"}
    expected_placeholders = 3
    assert (
        pref_meta["empty_placeholders"]["replaced_cells"]
        == expected_placeholders
    )
    assert pref_meta["text_cleanup"]["leading_ellipsis_stripped"] == 1
    pref_back = list(
        RawSource(
            out,
            "wiktionary_prefixes",
            summary["tables"]["wiktionary_prefixes"],
        ).records("records")
    )
    assert pref_back[0].cells["dataset"] == "wiktionary_prefixes"
    assert pref_back[0].cells["variants"] == ""
    assert pref_back[0].cells["meaning_pl"] == "wskazujący na zwierzchnictwo"

    suff_tables = summary["tables"]["wiktionary_suffixes"]["suffixes.tsv"]
    assert suff_tables["records"]["rows"] == 1
    assert suff_tables["suffix_forms"]["rows"] == 1
    assert suff_tables["suffix_forms"]["columns"] == ["suffix", "meaning_en"]
    assert suff_tables["suffix_forms"]["constant_columns"] == {
        "dataset": "wiktionary_suffixes",
        "kind": "suffix_form",
        "sources": "en",
    }
    assert suff_tables["records"]["text_cleanup"] == {
        "leading_ellipsis_stripped": 1,
        "kept_notes": {"broken_ety_1_2": 1},
    }
    suff_src = RawSource(
        out, "wiktionary_suffixes", summary["tables"]["wiktionary_suffixes"]
    )
    rec_back = list(suff_src.records("records"))
    sf_back = list(suff_src.records("suffix_forms"))
    assert rec_back[0].cells["meaning_pl"] == "tworzący przymiotniki"
    assert rec_back[0].cells["etymology_pl"] == "< (1.2) test"
    assert sf_back[0].cells["suffix"] == "-a"
    assert sf_back[0].cells["kind"] == "suffix_form"
    assert sf_back[0].cells["sources"] == "en"
    assert sf_back[0].cells["dataset"] == "wiktionary_suffixes"


def test_stage00b_kaikki_en_filters_and_deduplicates_etymology(
    tmp_path: Path,
) -> None:
    """Drop helper etymology templates and deduplicate entries."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")

    records: list[dict[str, Any]] = [
        {
            "word": "remonta",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "f"}}],
            "etymology_templates": [
                {"name": "m-g", "args": {"1": "x"}},
                {"name": "ety", "args": {"1": "pl", "2": ":bor", "3": "fr:r"}},
                {"name": "yesno", "args": {"1": "1"}},
                {"name": "ety", "args": {"1": "pl", "2": ":bor", "3": "fr:r"}},
                {"name": "lit", "args": {"1": "y"}},
                {"name": "bor", "args": {"1": "pl", "2": "fr", "3": "r"}},
            ],
            "etymology_links": [
                ["remonter", "remonter#French"],
                ["remonter", "remonter#French"],
                ["French", "French#English"],
            ],
            "senses": [make_sense("remonta", "noun", "feminine")],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "only_helper",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "etymology_templates": [
                {"name": "etydate", "args": {"1": "1900"}},
                {"name": "mdash", "args": {}},
                {"name": "ref", "args": {"1": "a"}},
            ],
            "senses": [make_sense("only_helper", "noun", "inanimate")],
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
            "etymology_templates",
            "etymology_links",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    removed_helpers = 6
    assert (
        table[FILTERED_TEMPLATES_KEY]["etymology_templates"]["removed_items"]
        == removed_helpers
    )
    assert (
        table[DEDUPLICATED_LISTS_KEY]["etymology_templates"]["removed_items"]
        == 1
    )
    assert (
        table[DEDUPLICATED_LISTS_KEY]["etymology_links"]["removed_items"] == 1
    )

    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["etymology_templates"]) == [
        {"name": "ety", "args": {"1": "pl", "2": ":bor", "3": "fr:r"}},
        {"name": "bor", "args": {"1": "pl", "2": "fr", "3": "r"}},
    ]
    assert json.loads(read_back[0].cells["etymology_links"]) == [
        ["remonter", "remonter#French"],
        ["French", "French#English"],
    ]
    assert read_back[1].cells["etymology_templates"] == ""


def test_stage00b_kaikki_en_cleans_etymology_args_and_extracts_nodes(
    tmp_path: Path,
) -> None:
    """Clean HTML/refs/TEMPLATE, extract trees, defer unparsable."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")

    records: list[dict[str, Any]] = [
        {
            "word": "live",
            "pos": "adv",
            "head_templates": [{"name": "pl-adv", "args": {"1": "-"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":ubor",
                        "3": "en:live<id:alive>",
                    },
                },
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":ubor",
                        "3": "en:live<id:broadcast>",
                    },
                },
            ],
            "senses": [make_sense("live", "adv", "not-comparable")],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "wolej",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":bor",
                        "3": (
                            "en:volley<ety:uder<frm:volée"
                            '<ref:<span class="x">Ref</span>>>>'
                        ),
                    },
                },
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":bor",
                        "3": (
                            "['en:volley<ety:uder<frm:volée<ref:', "
                            "<TEMPLATE(['R:pl:WSWO']){} >, '>>>']"
                        ),
                    },
                },
            ],
            "senses": [make_sense("wolej", "noun", "inanimate")],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "na maksa",
            "pos": "adv",
            "head_templates": [{"name": "pl-adv", "args": {"1": "-"}}],
            "etymology_templates": [
                {
                    "name": "af",
                    "args": {
                        "1": "pl",
                        "2": "na",
                        "3": 'English <i class="Latn" lang="en">full</i>',
                    },
                },
            ],
            "senses": [make_sense("na maksa", "adv", "not-comparable")],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "bad_ety",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {"1": "pl", "2": ":bor", "3": "en:x<unknown:1>"},
                },
            ],
            "senses": [make_sense("bad_ety", "noun", "inanimate")],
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
            "etymology_templates",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    expected_active = 2
    assert (result.records, result.deferred) == (expected_active, 2)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    assert table["deferred_file"]["reasons"] == {
        ETYMOLOGY_NODE_MODIFIER_REASON: 1,
        UNPARSABLE_ETYMOLOGY_REASON: 1,
    }
    nodes_meta = table[ETYMOLOGY_NODES_KEY]
    assert nodes_meta["path"] == "kaikki_enwiktionary/etymology_nodes.tsv"
    assert nodes_meta["affected_rows"] == 1

    # Check cleaned args in records.tsv.
    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    # Duplicate wolej template collapsed after stripping ref markup.
    assert json.loads(read_back[0].cells["etymology_templates"]) == [
        {
            "name": "ety",
            "args": {
                "1": "pl",
                "2": ":bor",
                "3": "en:volley<ety:uder<frm:volée>>",
            },
        }
    ]
    assert json.loads(read_back[1].cells["etymology_templates"]) == [
        {"name": "af", "args": {"1": "pl", "2": "na", "3": "English full"}}
    ]

    # Check extracted structured nodes in etymology_nodes.tsv.
    n_lines = (
        (out / "kaikki_enwiktionary" / "etymology_nodes.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    n_hdr = n_lines[0].split("\t")
    n_rows = [
        dict(zip(n_hdr, ln.split("\t"), strict=True)) for ln in n_lines[1:]
    ]
    assert "word" not in n_hdr
    for col in ("sense_id", "alt", "gloss"):
        assert col not in n_hdr

    # Every node comes from argument 3, so the column is a constant.
    assert table[ETYMOLOGY_NODES_KEY]["default_arg_index"] == len("abc")
    wolej_arg3 = [r for r in n_rows if r["record_row"] == "1"]
    assert len(wolej_arg3) == TWO
    assert wolej_arg3[0]["term"] == '"volley"'
    assert (
        wolej_arg3[1]["parent_node_id"],
        wolej_arg3[1]["relation"],
        wolej_arg3[1]["lang"],
        wolej_arg3[1]["term"],
    ) == ("1", '"uder"', '"frm"', '"volée"')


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
    result = export_source_words(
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

    # Active TSV and forms_tags_schemas.tsv omit technical headers.
    tsv_text = (out / "kaikki_enwiktionary" / "records.tsv").read_text("utf-8")
    assert "no-table-tags" not in tsv_text
    schemas_text = (
        out / "kaikki_enwiktionary" / "forms_tags_schemas.tsv"
    ).read_text("utf-8")
    assert "table-tags" not in schemas_text
    assert "inflection-template" not in schemas_text
    assert '"class"' not in schemas_text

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
    result = export_source_words(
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
    result = export_source_words(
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
    export_source_words(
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
    export_source_words(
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


def test_stage00b_kaikki_en_stage4_etymology_nodes_and_links(
    tmp_path: Path,
) -> None:
    """Merge ety arg2+arg3, drop template_index, split links."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "wolej",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":bor",
                        "3": "en:volley",
                    },
                },
            ],
            "etymology_links": [
                ["volley", "volley#English"],
                ["English", "en#Language"],
            ],
            "senses": [
                {
                    "tags": ["inanimate", "masculine"],
                    "id": "en-wolej-pl-noun-AbCdEf51",
                    "categories": [{"name": "Polish nouns"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "parę",
            "pos": "num",
            "head_templates": [{"name": "pl-num", "args": {"1": "num"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": "para<id:pair>",
                    },
                },
            ],
            "senses": [
                {
                    "tags": ["numeral"],
                    "id": "en-parę-pl-num-AbCdEf52",
                    "categories": [{"name": "Polish numerals"}],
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
            "etymology_templates",
            "etymology_links",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    export_source_words(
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
    assert "etymology_links" not in rec_tbl["columns"]
    assert rec_tbl[ETYMOLOGY_NODES_KEY]["default_template_index"] == 0
    assert "template_index" not in rec_tbl[ETYMOLOGY_NODES_KEY]["columns"]
    nodes_meta = rec_tbl[ETYMOLOGY_NODES_KEY]
    nodes_path = out / nodes_meta["path"]
    assert nodes_meta["bytes"] == nodes_path.stat().st_size
    sample_meta = nodes_meta["sample_file"]
    sample_path = out / sample_meta["path"]
    assert "template_index" not in sample_meta["columns"]
    assert sample_meta["bytes"] == sample_path.stat().st_size
    assert rec_tbl["deferred_file"]["reasons"] == {
        ETYMOLOGY_NODE_MODIFIER_REASON: 1
    }
    node_lines = (
        (out / "kaikki_enwiktionary" / "etymology_nodes.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    nhdr = node_lines[0].split("\t")
    assert nhdr == [
        "record_row",
        "template_name",
        "node_id",
        "parent_node_id",
        "relation",
        "lang",
        "term",
    ]
    assert rec_tbl[ETYMOLOGY_NODES_KEY]["default_arg_index"] == len("abc")
    assert rec_tbl[ETYMOLOGY_NODES_KEY]["default_uncertain"] is False
    nrows = [
        dict(zip(nhdr, ln.split("\t"), strict=True)) for ln in node_lines[1:]
    ]
    assert len(nrows) == 1
    assert (
        nrows[0]["relation"],
        nrows[0]["lang"],
        nrows[0]["term"],
    ) == ('"bor"', '"en"', '"volley"')

    # records.tsv does not duplicate ety args.2/3.
    rec_lines = (
        (out / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    rhdr = rec_lines[0].split("\t")
    rrows = [
        dict(zip(rhdr, ln.split("\t"), strict=True)) for ln in rec_lines[1:]
    ]
    assert len(rrows) == 1
    assert not any(c.startswith("etymology_templates") for c in rhdr)
    assert not (
        out / "kaikki_enwiktionary" / "etymology_templates.tsv"
    ).exists()

    link_lines = (
        (out / "kaikki_enwiktionary" / "etymology_links.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert link_lines == [
        "record_row\tlink_index\tdisplay\ttarget_page\tlang\tsense",
        '1\t0\t"volley"\t\t"English"\t',
        '1\t1\t"English"\t"en"\t"Language"\t',
    ]

    read_back = list(
        RawSource(
            out,
            "kaikki_enwiktionary",
            summary["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert len(read_back) == 1
    assert (
        json.loads(read_back[0].cells["etymology_templates"])
        == records[0]["etymology_templates"]
    )
    assert (
        json.loads(read_back[0].cells["etymology_links"])
        == records[0]["etymology_links"]
    )


def test_stage00b_kaikki_en_defers_etymology_node_modifiers(
    tmp_path: Path,
) -> None:
    """Defer whole records when any node has sense_id, alt, or gloss."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_enwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "dziyrgój",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-anml"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": "dziergać<alt:dziyrgać>",
                        "3": "-oń",
                    },
                }
            ],
            "senses": [
                {
                    "tags": ["animate", "masculine", "animal-not-person"],
                    "id": "en-dziyrgój-pl-noun-AbCdEf71",
                    "categories": [{"name": "Polish nouns"}],
                }
            ],
            "dataset": "kaikki_enwiktionary",
        },
        {
            "word": "flōs",
            "pos": "noun",
            "head_templates": [{"name": "pl-noun", "args": {"1": "m-in"}}],
            "etymology_templates": [
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":bor",
                        "3": "la:flos<alt:flōs><t:flower>",
                    },
                }
            ],
            "senses": [
                {
                    "tags": ["inanimate", "masculine"],
                    "id": "en-flōs-pl-noun-AbCdEf72",
                    "categories": [{"name": "Polish nouns"}],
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
                    "id": "en-wolej-pl-noun-AbCdEf73",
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
            "etymology_templates",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    assert (result.records, result.deferred) == (1, 2)
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    rec_tbl = summary["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"][
        "records"
    ]
    assert rec_tbl["deferred_file"]["reasons"] == {
        ETYMOLOGY_NODE_MODIFIER_REASON: 2
    }
    assert rec_tbl["deferred_file"]["by_columns"] == {
        "etymology_nodes.alt": 1,
        "etymology_nodes.alt,etymology_nodes.gloss": 1,
    }
    node_lines = (
        (out / "kaikki_enwiktionary" / "etymology_nodes.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert len(node_lines) == TWO

    # Legacy 12-column TSV with sense_id/alt/gloss still merges cleanly.
    legacy_dir = tmp_path / "legacy" / "kaikki_enwiktionary"
    legacy_dir.mkdir(parents=True)
    legacy_nodes = legacy_dir / "etymology_nodes.tsv"
    legacy_nodes.write_text(
        "record_row\ttemplate_name\targ_index\tnode_id\tparent_node_id\t"
        "relation\tlang\tterm\tsense_id\talt\tgloss\tuncertain\n"
        '1\t"ety"\t3\t1\t\t"bor"\t"la"\t"flos"\t"blossom"\t"flōs"\t'
        '"flower"\tfalse\n',
        encoding="utf-8",
    )
    merger = EtymologyNodeMerger(
        tmp_path / "legacy" / "kaikki_enwiktionary" / "records.tsv",
        {
            "path": "kaikki_enwiktionary/records.tsv",
            ETYMOLOGY_NODES_KEY: {
                "path": "kaikki_enwiktionary/etymology_nodes.tsv",
                "default_template_index": 0,
            },
        },
    )
    cells = {"etymology_templates.name": '["ety"]'}
    merger.merge_into(1, cells)
    assert cells["etymology_templates.args.2"] == '[":bor"]'
    assert cells["etymology_templates.args.3"] == (
        '["la:flos<id:blossom><alt:flōs><t:flower>"]'
    )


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
    result = export_source_words(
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
    result = export_source_words(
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
    export_source_words(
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
    export_source_words(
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


def test_stage00b_kaikki_pl_stage1_round_trip(tmp_path: Path) -> None:
    """Verify PL sense ID hash, link dedup, and slot tag dedup."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "bez końca",
            "pos": "adv_phrase",
            "pos_title": "przysłówkowa",
            "etymology_links": [
                ["bez", "bez#bez (język polski)"],
                ["bez", "bez#bez (język polski)"],
                ["koniec", "koniec"],
            ],
            "forms": [
                {
                    "form": "bez końca",
                    "tags": [
                        "potential",
                        "rare",
                        "potential",
                        "rare",
                        "nominative",
                    ],
                    "sense_index": "1.1",
                }
            ],
            "senses": [
                {
                    "glosses": ["stale"],
                    "sense_index": "1.1",
                    "id": "pl-bez_końca-pl-adv_phrase-~TxGyYXK1",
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
        json_columns=[
            "word",
            "pos",
            "pos_title",
            "etymology_links",
            "forms",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert "senses.id.hash" in pl_tbl["columns"]
    assert pl_tbl[DEDUPLICATED_LISTS_KEY]["etymology_links"] == {
        "columns": ["etymology_links"],
        "affected_rows": 1,
        "removed_items": 1,
    }
    schema_lines = (
        (out / "kaikki_plwiktionary" / "forms_tags_schemas.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert json.loads(schema_lines[1].split("\t")[1]) == [
        ["potential", "rare", "nominative"]
    ]
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["pos"]) == "adv_phrase"
    assert json.loads(read_back[0].cells["senses"])[0]["id"] == (
        "pl-bez_końca-pl-adv_phrase-~TxGyYXK1"
    )
    assert json.loads(read_back[0].cells["etymology_links"]) == [
        ["bez", "bez#bez (język polski)"],
        ["koniec", "koniec"],
    ]
    assert json.loads(read_back[0].cells["forms"])[0]["tags"] == [
        "potential",
        "rare",
        "nominative",
    ]


def test_stage00b_kaikki_pl_stage2_round_trip(tmp_path: Path) -> None:
    """Verify PL dicts, records_categories, and compact sense_index."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "tags": ["animate"],
            "senses": [
                {
                    "glosses": ["zwierzę"],
                    "sense_index": "1.1",
                    "tags": ["colloquial"],
                    "topics": ["zoology"],
                    "categories": [
                        {"name": "Ssaki", "kind": "other", "source": "w"},
                        {"name": "Zwierzęta", "kind": "other", "source": "w"},
                    ],
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "zamek",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "tags": ["animate"],
            "forms": [
                {"form": "zamku", "tags": ["genitive"], "sense_index": "2.1"}
            ],
            "senses": [
                {
                    "glosses": ["urządzenie"],
                    "sense_index": "2.1",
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
        json_columns=["word", "pos", "pos_title", "tags", "forms", "senses"],
    )
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert set(pl_tbl[DICTIONARY_COLUMNS_KEY]) == {
        "forms.tags",
        "tags",
        "senses.tags",
        "senses.topics",
    }
    assert pl_tbl[COMPACT_SENSE_INDEX_KEY] == {
        "column": "senses.sense_index",
        "default": "1.1",
        "suffix": ".1",
    }
    lines = (
        (out / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert [r["senses.sense_index"] for r in rows] == ["", "2"]
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["tags"]) == expected["tags"]
        assert json.loads(rec.cells["senses"]) == expected["senses"]
        if "forms" in expected:
            assert json.loads(rec.cells["forms"]) == expected["forms"]


def test_stage00b_kaikki_pl_stage3_related_round_trip(tmp_path: Path) -> None:
    """Verify PL related normalization and collocation splitting."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "Piotr",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "Piotrek", "sense_index": "1.1", "tags": ["noun"]},
                {"word": "Piotrowy", "tags": ["adjective"]},
                {"word": "Piotruś", "sense_index": "1-2", "tags": ["noun"]},
                {
                    "word": "pan Piotr • święty Piotr",
                    "sense_index": "1.1",
                },
                {"word": "zob. Piotrusia"},
                {"word": "Piotr"},
            ],
            "senses": [{"glosses": ["imię męskie"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "Jan",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [{"word": "pan Jan • święty Jan"}],
            "senses": [{"glosses": ["imię męskie"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "Bielce",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "bielczanin"},
                {
                    "word": "Bielce • w Bielcach",
                    "sense_index": "1.1",
                    "tags": ["no-singulative"],
                },
            ],
            "senses": [{"glosses": ["miasto"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "Felikula",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "Felikulanka"},
                {
                    "word": "święta Felikula • dzień Felikuli",
                    "sense_index": "1",
                },
            ],
            "senses": [{"glosses": ["imię żeńskie"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "related", "senses"],
    )
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    for col in ("related.word", "related.sense_index", "related.tags"):
        assert col not in pl_tbl["columns"]
    rel_meta = pl_tbl[RELATED_KEY]
    expected_clean = 7
    assert rel_meta["rows"] == expected_clean
    colloc_meta = rel_meta["collocations_file"]
    assert colloc_meta["items"] == TWO
    assert colloc_meta["affected_rows"] == TWO
    assert colloc_meta["columns"] == list(RELATED_COLLOCATIONS_COLUMNS)
    assert colloc_meta["json_columns"] == ["text"]
    def_meta = colloc_meta["deferred_file"]
    assert def_meta["path"] == (
        "deferred/kaikki_plwiktionary/related_collocations.tsv"
    )
    assert def_meta["rows"] == TWO
    assert def_meta["columns"] == list(DEFERRED_RELATED_COLLOCATIONS_COLUMNS)
    assert def_meta["json_columns"] == ["text", "tags"]
    assert def_meta["reasons"] == {
        COLLOCATION_SENSE_INDEX_REASON: 1,
        COLLOCATION_TAGS_REASON: 1,
    }
    assert def_meta["by_columns"] == {"sense_index": 1, "tags": 1}
    assert rel_meta["kept_notes"] == {
        "zob_prefix": 1,
        "por_prefix": 0,
        "self_references": 1,
    }
    colloc_lines = (
        (out / "kaikki_plwiktionary" / "related_collocations.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert colloc_lines[0].split("\t") == ["record_row", "text", "sense_index"]
    assert len(colloc_lines) == 1 + TWO
    def_lines = (
        (out / "deferred" / "kaikki_plwiktionary" / "related_collocations.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert def_lines[0].split("\t") == list(
        DEFERRED_RELATED_COLLOCATIONS_COLUMNS
    )
    assert len(def_lines) == 1 + TWO
    assert def_lines[1].startswith('3\t"Bielce • w Bielcach"\t1.1\t')
    assert def_lines[1].endswith(f"\t{COLLOCATION_TAGS_REASON}\ttags")
    assert def_lines[2].startswith(
        '4\t"święta Felikula • dzień Felikuli"\t1\t'
    )
    assert def_lines[2].endswith(
        f"\t{COLLOCATION_SENSE_INDEX_REASON}\tsense_index"
    )
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["related"]) == [
        {"word": "Piotrek", "sense_index": "1.1", "tags": ["noun"]},
        {"word": "Piotrowy", "tags": ["adjective"]},
        {"word": "Piotruś", "sense_index": "1-2", "tags": ["noun"]},
        {"word": "zob. Piotrusia"},
        {"word": "Piotr"},
    ]
    assert read_back[1].cells["related"] == ""
    assert json.loads(read_back[2].cells["related"]) == [
        {"word": "bielczanin"}
    ]
    assert json.loads(read_back[3].cells["related"]) == [
        {"word": "Felikulanka"}
    ]
    with pytest.raises(ValueError, match="Unexpected non-empty collocation"):
        collocation_deferral(
            RelatedCollocationRow(
                text="x • y", sense_index="1.1", tags_json='["other"]'
            )
        )


def test_stage00b_kaikki_pl_stage4_round_trip(tmp_path: Path) -> None:
    """Verify PL form cleanup and etymology table extraction."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "Algieria",
            "pos": "name",
            "pos_title": "nazwa własna",
            "etymology_texts": ["z fr. Algérie"],
            "etymology_links": [
                ["Algiers", "Algiers#Algiers (język polski)"],
                ["Algérie", "Algérie"],
                ["fr.", "Słownik języka francuskiego"],
            ],
            "forms": [
                {
                    "form": "hamburgery^([potrzebne źródło])",
                    "tags": ["nominative"],
                    "sense_index": "1.1",
                },
                {
                    "form": "Algierii\nprzest. Algieryj",
                    "tags": ["genitive"],
                    "sense_index": "1.1",
                },
                {
                    "form": "Danii / przest. Danij",
                    "tags": ["genitive"],
                    "sense_index": "1.1",
                },
                {
                    "form": "Bycy / Byki mzw",
                    "tags": ["nominative"],
                    "sense_index": "1.1",
                },
                {
                    "form": "(tylko po „ku”) Krzeszowu",
                    "tags": ["dative"],
                    "sense_index": "1.1",
                },
            ],
            "senses": [{"glosses": ["państwo"], "sense_index": "1.1"}],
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
            "etymology_texts",
            "etymology_links",
            "forms",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert "etymology_texts" not in pl_tbl["columns"]
    assert "etymology_links" not in pl_tbl["columns"]
    assert pl_tbl[PL_ETYMOLOGY_KEY]["texts_file"]["rows"] == 1
    expected_links = 3
    assert pl_tbl[PL_ETYMOLOGY_KEY]["links_file"]["rows"] == expected_links
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["citation_stripped"] == 1
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["newline_split"] == 1
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["slash_split"] == 1
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["kept_notes"] == {
        "slash_complex": 1,
        "slash_nospace": 0,
        "parens": 1,
    }
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["etymology_texts"]) == [
        "z fr. Algérie"
    ]
    assert (
        json.loads(read_back[0].cells["etymology_links"])
        == records[0]["etymology_links"]
    )
    assert json.loads(read_back[0].cells["forms"]) == [
        {"form": "hamburgery", "tags": ["nominative"], "sense_index": "1.1"},
        {"form": "Algierii", "tags": ["genitive"], "sense_index": "1.1"},
        {
            "form": "Algieryj",
            "tags": ["genitive", "dated"],
            "sense_index": "1.1",
        },
        {"form": "Danii", "tags": ["genitive"], "sense_index": "1.1"},
        {"form": "Danij", "tags": ["genitive", "dated"], "sense_index": "1.1"},
        {
            "form": "Bycy / Byki mzw",
            "tags": ["nominative"],
            "sense_index": "1.1",
        },
        {
            "form": "(tylko po „ku”) Krzeszowu",
            "tags": ["dative"],
            "sense_index": "1.1",
        },
    ]


def test_prefix_regex_groups_keep_results() -> None:
    """Match results of the prefix/slash regexes stay unchanged."""
    lang = _LANG_PREFIX_RE.match("fr: bouche")
    assert lang is not None
    assert (lang.group(1), lang.group(2)) == ("fr", " bouche")
    assert _LANG_PREFIX_RE.match("fr") is None
    qual = _QUAL_PREFIX_RE.match("przest. dawny")
    assert qual is not None
    assert (qual.group(1), qual.group(2)) == ("przest", "dawny")
    assert _QUAL_PREFIX_RE.match("now. modny") is None
    assert _SAFE_SLASH_RE.match("kot / przest. bywać") is not None
    assert _SAFE_SLASH_RE.match("kot / kot, kota") is None
