"""Stage 00b etymology tests of the kaikki_enwiktionary source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_NODE_MODIFIER_REASON,
    ETYMOLOGY_NODES_KEY,
    UNPARSABLE_ETYMOLOGY_REASON,
    EtymologyNodeMerger,
)
from polmorfex.pipeline.form_cleanup import (
    DEDUPLICATED_LISTS_KEY,
    FILTERED_TEMPLATES_KEY,
)
from polmorfex.pipeline.singleton_lists import (
    FILTERED_VALUE_PATTERNS_KEY,
    FILTERED_VALUES_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.source_modules.kaikki_enwiktionary.constants import (
    KAIKKI_EN_ADMIN_CATEGORIES,
    KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
)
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


@pytest.mark.usefixtures("unlisted")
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
            "etymology_text": "From French remonter.",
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
            "etymology_text",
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


@pytest.mark.usefixtures("unlisted")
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
    result = SourceWords.export(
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


@pytest.mark.usefixtures("unlisted")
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
            "etymology_text": "From English volley.",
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
            "etymology_text",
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
    result = SourceWords.export(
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
