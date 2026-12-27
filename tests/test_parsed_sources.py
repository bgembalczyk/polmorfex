"""Tests for the Stage 00c source exports and normalization."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.parsed_sources import (
    AFFIX_NORMALIZED_COLUMNS,
    CANONICAL_POS,
    CANONICAL_RELATION_TYPES,
    COPIED_SOURCES,
    DIVIDER_COLUMN,
    DIVIDER_VALUE,
    NORMALIZED_COLUMNS,
    RELATION_NORMALIZED_COLUMNS,
    ParsedSources,
    ParsedSourcesOptions,
)
from polmorfex.pipeline.parsed_sources import (
    parsed_sources as parsed_sources_module,
)
from polmorfex.pipeline.parsed_sources.normalization import (
    DeferRowError,
    UdFeatures,
    expand_suffix_forms_meaning,
    infer_affix_type,
    infer_uw_pos,
    normalize_affix_text,
    normalize_ccpl_ctag,
    normalize_enwikt_record_ctag,
    normalize_enwikt_tags,
    normalize_nkjp_ctag,
    normalize_plwikt_ctag,
    normalize_plwikt_related,
    normalize_ud_row,
    split_ctag_columns,
)
from tests.helpers import load_yaml_mapping

if TYPE_CHECKING:
    from pathlib import Path


def _assert_canonical_headers(output: Path) -> None:
    """Assert every normalized header fits its canonical schema."""
    schemas = {
        "records.tsv": set(NORMALIZED_COLUMNS),
        "sample_records.tsv": set(NORMALIZED_COLUMNS),
        "affixes.tsv": set(AFFIX_NORMALIZED_COLUMNS),
        "sample_affixes.tsv": set(AFFIX_NORMALIZED_COLUMNS),
        "relations.tsv": set(RELATION_NORMALIZED_COLUMNS),
        "sample_relations.tsv": set(RELATION_NORMALIZED_COLUMNS),
    }
    for path in output.rglob("*.tsv"):
        rel = path.relative_to(output)
        if rel.parts[0] in ("deferred", "removed"):
            continue
        allowed = schemas.get(path.name)
        if allowed is None:
            continue
        header = (
            path.open(encoding="utf-8").readline().rstrip("\n").split("\t")
        )
        norm_cols = (
            header[: header.index(DIVIDER_COLUMN)]
            if DIVIDER_COLUMN in header
            else header
        )
        assert set(norm_cols) <= allowed, f"{rel}: {norm_cols}"


def _run_parse(
    tmp_path: Path, native: Path, tables: dict[str, object]
) -> tuple[Path, dict[str, object]]:
    (native / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": tables}), encoding="utf-8"
    )
    output = tmp_path / "normalized"
    result = ParsedSources.parse(
        ParsedSourcesOptions(
            sources_dir=tmp_path / "sources",
            source_words_dir=native,
            output_dir=output,
            workers=1,
        )
    )
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    return output, summary


def test_parse_copies_only_configured_00b_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Copy only ``COPIED_SOURCES`` verbatim, without ``deferred``."""
    native = tmp_path / "words"
    (native / "morphynet").mkdir(parents=True)
    (native / "wiktionary_prefixes").mkdir(parents=True)
    (native / "deferred" / "morphynet").mkdir(parents=True)
    row_data = "lemma\tform\nkot\tkota\n"
    sample_data = "lemma\tform\nkot\tkota\n"
    (native / "morphynet" / "records.tsv").write_text(
        row_data, encoding="utf-8"
    )
    (native / "morphynet" / "sample_records.tsv").write_text(
        sample_data, encoding="utf-8"
    )
    (native / "deferred" / "morphynet" / "records.tsv").write_text(
        "lemma\nignored\n", encoding="utf-8"
    )
    (native / "wiktionary_prefixes" / "records.tsv").write_text(
        "prefix\nnie\n", encoding="utf-8"
    )
    assert (
        frozenset(
            {
                "ccpl",
                "morphynet",
                "polish_wfn",
                "unisegments_metamorphosis",
                "wiktionary_prefixes",
                "wiktionary_suffixes",
            }
        )
        == COPIED_SOURCES
    )
    monkeypatch.setattr(
        parsed_sources_module, "COPIED_SOURCES", frozenset({"morphynet"})
    )
    monkeypatch.setattr(parsed_sources_module, "TABLE_DIVIDERS", {})
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "morphynet": {
                "records": {
                    "path": "morphynet/records.tsv",
                    "rows": 1,
                    "sample_file": {
                        "path": "morphynet/sample_records.tsv",
                        "rows": 1,
                    },
                    "deferred_file": {
                        "path": "deferred/morphynet/records.tsv",
                        "rows": 1,
                    },
                }
            },
            "wiktionary_prefixes": {
                "prefixes.tsv": {
                    "records": {
                        "path": "wiktionary_prefixes/records.tsv",
                        "rows": 1,
                    }
                }
            },
        },
    )
    assert (output / "morphynet" / "records.tsv").read_text(
        encoding="utf-8"
    ) == row_data
    assert (output / "morphynet" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == sample_data
    assert not (output / "deferred").exists()
    assert not (output / "wiktionary_prefixes").exists()
    assert summary["stats"] == {
        "per_source": {"morphynet": 1},
        "total_records": 1,
    }


def test_parse_copies_only_selected_tables_for_kaikki(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Copy only listed files and skip deferred and empty dicts."""
    monkeypatch.setattr(parsed_sources_module, "TABLE_DIVIDERS", {})
    native = tmp_path / "words"
    src = native / "kaikki_enwiktionary"
    src.mkdir(parents=True)
    for name in (
        "records.tsv",
        "sample_records.tsv",
        "records_head_name_exceptions.tsv",
        "sample_records_head_name_exceptions.tsv",
        "records_categories.tsv",
        "sample_records_categories.tsv",
        "etymology_nodes.tsv",
        "sample_etymology_nodes.tsv",
    ):
        (src / name).write_text(
            f"{name}\nr1\nr2\nr3\nr4\nr5\n", encoding="utf-8"
        )
    (native / "deferred" / "kaikki_enwiktionary").mkdir(parents=True)
    (
        native / "deferred" / "kaikki_enwiktionary" / "etymology_links.tsv"
    ).write_text("deferred\n", encoding="utf-8")
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "kaikki_enwiktionary": {
                "enwiktionary-pl.jsonl.gz": {
                    "records": {
                        "path": "kaikki_enwiktionary/records.tsv",
                        "rows": 5,
                        "sample_file": {
                            "path": "kaikki_enwiktionary/sample_records.tsv",
                            "rows": 5,
                        },
                        "companion_tables": {
                            "records_categories": {
                                "path": (
                                    "kaikki_enwiktionary/"
                                    "records_categories.tsv"
                                ),
                                "rows": 2,
                            }
                        },
                        "etymology_nodes_file": {
                            "path": "kaikki_enwiktionary/etymology_nodes.tsv",
                            "rows": 1,
                        },
                        "deferred_etymology_links_file": {
                            "path": (
                                "deferred/kaikki_enwiktionary/"
                                "etymology_links.tsv"
                            ),
                            "rows": 3,
                        },
                        "derived_head_name": {
                            "exceptions_file": {
                                "path": (
                                    "kaikki_enwiktionary/"
                                    "records_head_name_exceptions.tsv"
                                ),
                                "rows": 1,
                                "sample_file": {
                                    "path": (
                                        "kaikki_enwiktionary/"
                                        "sample_records_head_name_exceptions"
                                        ".tsv"
                                    ),
                                    "rows": 1,
                                },
                            }
                        },
                    }
                }
            }
        },
    )
    dst = output / "kaikki_enwiktionary"
    assert sorted(p.name for p in dst.iterdir()) == [
        "records.tsv",
        "sample_records.tsv",
    ]
    assert not (output / "deferred").exists()
    assert summary["stats"] == {
        "per_source": {"kaikki_enwiktionary": 5},
        "total_records": 5,
    }


def test_parse_copies_selected_child_under_skipped_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep allowed nested files when their parent file is omitted."""
    monkeypatch.setattr(parsed_sources_module, "TABLE_DIVIDERS", {})
    monkeypatch.setattr(
        parsed_sources_module,
        "COPIED_SOURCE_TABLES",
        {
            "plwordnet": frozenset(
                {"lexical_entries.tsv", "synset_pos_exceptions.tsv"}
            )
        },
    )
    native = tmp_path / "words"
    src = native / "plwordnet"
    src.mkdir(parents=True)
    for name in (
        "lexical_entries.tsv",
        "sample_lexical_entries.tsv",
        "synsets.tsv",
        "synset_pos_exceptions.tsv",
        "sample_synset_pos_exceptions.tsv",
    ):
        (src / name).write_text(f"{name}\nr1\nr2\nr3\n", encoding="utf-8")
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "plwordnet": {
                "wn.xml.gz": {
                    "lexical_entries": {
                        "path": "plwordnet/lexical_entries.tsv",
                        "rows": 3,
                        "sample_file": {
                            "path": "plwordnet/sample_lexical_entries.tsv",
                            "rows": 3,
                        },
                    },
                    "synsets": {
                        "path": "plwordnet/synsets.tsv",
                        "rows": 2,
                        "plwordnet_synsets": {
                            "pos_exceptions_file": {
                                "path": "plwordnet/synset_pos_exceptions.tsv",
                                "rows": 1,
                                "sample_file": {
                                    "path": (
                                        "plwordnet/"
                                        "sample_synset_pos_exceptions.tsv"
                                    ),
                                    "rows": 1,
                                },
                            }
                        },
                    },
                }
            }
        },
    )
    dst = output / "plwordnet"
    assert sorted(p.name for p in dst.iterdir()) == [
        "lexical_entries.tsv",
        "sample_lexical_entries.tsv",
        "sample_synset_pos_exceptions.tsv",
        "synset_pos_exceptions.tsv",
    ]
    assert summary["stats"] == {
        "per_source": {"plwordnet": 3},
        "total_records": 3,
    }


def test_parse_drops_configured_columns_when_copying(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Drop configured columns from copied TSV tables and samples."""
    monkeypatch.setattr(parsed_sources_module, "TABLE_DIVIDERS", {})
    native = tmp_path / "words"
    src = native / "kaikki_plwiktionary"
    src.mkdir(parents=True)
    (src / "records.tsv").write_text(
        'forms.form\tsenses.glosses\tword\n1\t"definicja"\t"kot"\n',
        encoding="utf-8",
    )
    (src / "sample_records.tsv").write_text(
        'forms.form\tsenses.glosses\tword\tsources\n1\t"definicja"\t"kot"\t'
        "kaikki_plwiktionary\n",
        encoding="utf-8",
    )
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "kaikki_plwiktionary": {
                "pl.jsonl.gz": {
                    "records": {
                        "path": "kaikki_plwiktionary/records.tsv",
                        "rows": 1,
                        "bytes": 46,
                        "columns": ["forms.form", "senses.glosses", "word"],
                        "json_columns": ["senses.glosses", "word"],
                        "sample_file": {
                            "path": "kaikki_plwiktionary/sample_records.tsv",
                            "rows": 1,
                            "bytes": 74,
                            "columns": [
                                "forms.form",
                                "senses.glosses",
                                "word",
                                "sources",
                            ],
                        },
                    }
                }
            }
        },
    )
    assert (output / "kaikki_plwiktionary" / "records.tsv").read_text(
        encoding="utf-8"
    ) == 'forms.form\tword\n1\t"kot"\n'
    assert (output / "kaikki_plwiktionary" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == 'forms.form\tword\tsources\n1\t"kot"\tkaikki_plwiktionary\n'
    tables = summary["tables"]
    assert isinstance(tables, dict)
    rec = tables["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert rec["columns"] == ["forms.form", "word"]
    assert rec["json_columns"] == ["word"]
    assert rec["rows"] == 1


def test_group_a_ccpl_divider_and_bad_tags(tmp_path: Path) -> None:
    """Normalize CCPL and defer the 4 corrupted tags."""
    native = tmp_path / "words"
    src = native / "ccpl"
    src.mkdir(parents=True)
    raw = (
        "orth\tlex.base\tlex.ctag\tns\tdataset\n"
        '"no"\t"no"\t"qub"\tfalse\tccpl\n'
        '"Co"\t"co"\t"subst:sg:nom:N"\tfalse\tccpl\n'
        '"zmniejszenie"\t"zmniejszyć"\t"ger:sg:nom:n:per:aff"\tfalse\tccpl\n'
        '"co"\t"co"\t"prep:co"\tfalse\tccpl\n'
        '"pokazujący"\t"pokazywać"\t"pact:sg:nom:impe"\tfalse\tccpl\n'
        '"dwoje"\t"dwa"\t"numcol:pl:acc:m1:rec"\tfalse\tccpl\n'
    )
    (src / "records.tsv").write_text(raw, encoding="utf-8")
    (src / "sample_records.tsv").write_text(raw, encoding="utf-8")
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "ccpl": {
                "records": {
                    "path": "ccpl/records.tsv",
                    "rows": 6,
                    "columns": [
                        "orth",
                        "lex.base",
                        "lex.ctag",
                        "ns",
                        "dataset",
                    ],
                    "json_columns": ["orth"],
                    "sample_file": {
                        "path": "ccpl/sample_records.tsv",
                        "rows": 6,
                        "columns": [
                            "orth",
                            "lex.base",
                            "lex.ctag",
                            "ns",
                            "dataset",
                        ],
                    },
                }
            }
        },
    )
    lines = (
        (output / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    expected_cols = [
        "form",
        "lemma",
        "pos",
        "odm.liczba",
        "odm.przypadek",
        "odm.rodzaj",
        "rzecz_licz.zbiorowość",
        "licz.składnia",
    ]
    assert lines[0] == "\t".join(expected_cols)
    assert lines[1] == "no\tno\tpartykuła\t\t\t\t\t"
    assert lines[2].split("\t")[:8] == [
        "dwoje",
        "dwa",
        "liczebnik",
        "mnoga",
        "biernik",
        "męskoosobowy",
        "zbiorowy",
        "rządzący",
    ]
    _assert_canonical_headers(output)
    expected_kept_lines = 3
    assert len(lines) == expected_kept_lines
    assert (output / "ccpl" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == (output / "ccpl" / "records.tsv").read_text(encoding="utf-8")
    deferred = (
        (output / "deferred" / "raw" / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    expected_deferred_lines = 5
    assert len(deferred) == expected_deferred_lines
    assert deferred[0] == (
        "orth\tlex.base\tlex.ctag\tns\tdataset\tdefer_reason\tdefer_columns"
    )
    assert deferred[1].endswith("\tcorrupted_ctag\tlex.ctag")
    tables = summary["tables"]
    assert isinstance(tables, dict)
    rec = tables["ccpl"]["records"]
    expected_rows = 2
    assert rec["rows"] == expected_rows
    assert rec["raw_deferred_file"]["path"] == "deferred/raw/ccpl/records.tsv"
    assert rec["raw_deferred_file"]["rows"] == expected_deferred_lines - 1
    assert rec["json_columns"] == []
    assert rec["columns"] == expected_cols


def test_group_a_sgjp_polimorf_nkjp1m_joins(tmp_path: Path) -> None:
    """Join lexemes/tags for sgjp, polimorf, and nkjp1m."""
    native = tmp_path / "words"
    for src_id in ("sgjp", "polimorf"):
        d = native / src_id
        d.mkdir(parents=True)
        (d / "lexemes.tsv").write_text("lemma\nkot\n", encoding="utf-8")
        (d / "tags_schemas.tsv").write_text(
            "tag_id\ttag\n1\tsubst:sg:nom:m2\n", encoding="utf-8"
        )
        (d / "records.tsv").write_text(
            "form\tlexeme_row\ttag\nkot\t1\t1\n",
            encoding="utf-8",
        )
    nkjp_dir = native / "nkjp1m"
    nkjp_dir.mkdir(parents=True)
    (nkjp_dir / "tags_schemas.tsv").write_text(
        "tag_id\ttags\n1\tburk\n", encoding="utf-8"
    )
    (nkjp_dir / "records.tsv").write_text(
        "tokens\ttags\tspace\nhej\t1\t1\n", encoding="utf-8"
    )
    output, _ = _run_parse(
        tmp_path,
        native,
        {
            "sgjp": {"records": {"path": "sgjp/records.tsv", "rows": 1}},
            "polimorf": {
                "records": {"path": "polimorf/records.tsv", "rows": 1}
            },
            "nkjp1m": {"records": {"path": "nkjp1m/records.tsv", "rows": 1}},
        },
    )
    for src_id in ("sgjp", "polimorf"):
        line = (
            (output / src_id / "records.tsv")
            .read_text(encoding="utf-8")
            .splitlines()[1]
        )
        assert line == (
            "kot\tkot\trzeczownik\tpojedyncza\tmianownik\tmęski\t"
            "żywotny\tnieosobowy"
        )
    nline = (
        (output / "nkjp1m" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()[1]
    )
    assert nline == (f"hej\thej\tfraza związana\t{DIVIDER_VALUE}\t1")
    _assert_canonical_headers(output)


def test_group_b_ud_reordering_and_verb_features(tmp_path: Path) -> None:
    """Normalize unisegments_metamorphosis UD rows with two dividers."""
    native = tmp_path / "words"
    src = native / "unisegments_metamorphosis"
    src.mkdir(parents=True)
    raw = (
        "form\tlemma\tupos\tsegmentation\tgender\taspect\tcase\tdegree\tnumber\n"
        "kota\tkot\tNOUN\tkot-a\tMasc.Anim\t\tGen\t\tSing\n"
        "dawać\tdawać\tVERB\td-a-w-a-ć\t\tImp\t\t\t\n"
        "wydając\twydawać\tVERB\twy-d-a-jąc\t\tImp\t\t\t\n"
        "szło\tiść\tVERB\tsz-ł-o\tNeut\tImp\t\t\tSing\n"
    )
    (src / "records.tsv").write_text(raw, encoding="utf-8")
    output, _ = _run_parse(
        tmp_path,
        native,
        {
            "unisegments_metamorphosis": {
                "records": {
                    "path": "unisegments_metamorphosis/records.tsv",
                    "rows": 4,
                    "columns": raw.splitlines()[0].split("\t"),
                }
            }
        },
    )
    lines = (
        (output / "unisegments_metamorphosis" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert lines[0] == (
        "form\tlemma\tpos\tpodklasa\todm.liczba\todm.przypadek\t"
        "odm.rodzaj\todm.żywotność\todm.osobowość\tczas.tryb\t"
        "czas.aspekt\tsegmentation"
    )
    assert lines[1] == (
        "kota\tkot\trzeczownik\t\tpojedyncza\tdopełniacz\tmęski\t"
        "żywotny\tnieosobowy\t\t\tkot-a"
    )
    assert lines[2] == (
        "dawać\tdawać\tczasownik\tbezokolicznik\t\t\t\t\t\t\t"
        "niedokonany\td-a-w-a-ć"
    )
    assert lines[3] == (
        "wydając\twydawać\tczasownik\timiesłów przysłówkowy współczesny\t"
        "\t\t\t\t\t\tniedokonany\twy-d-a-jąc"
    )
    assert lines[4] == (
        "szło\tiść\tczasownik\tczas przeszły\tpojedyncza\t\t"
        "nijaki\t\t\toznajmujący\tniedokonany\tsz-ł-o"
    )
    _assert_canonical_headers(output)


def test_group_b_kaikki_en_all_three_tables(tmp_path: Path) -> None:
    """Merge records, inflected, and declinable into one records.tsv."""
    native = tmp_path / "words"
    src = native / "kaikki_enwiktionary"
    src.mkdir(parents=True)
    (src / "inflected_forms_tags_schemas.tsv").write_text(
        'schema_id\tsenses.tags\n1\t["accusative","singular","unstressed"]\n'
        '2\t["genitive","singular","masculine"]\n',
        encoding="utf-8",
    )
    (src / "inflected_forms_alternatives.tsv").write_text(
        'inflected_row\tform\n1\t"ciebie"\n', encoding="utf-8"
    )
    (src / "inflected_forms_head_args2_exceptions.tsv").write_text(
        "inflected_row\thead_templates.args.2\n", encoding="utf-8"
    )
    (src / "inflected_forms.tsv").write_text(
        "word\tpos\tsenses.form_of.word\tsenses.tags\tsenses.id.hash\n"
        '"cię"\t"pron"\t"ty"\t1\t"h1"\n'
        '"-nego"\t"suffix"\t"-ny"\t2\t"h2"\n',
        encoding="utf-8",
    )
    (src / "sample_inflected_forms.tsv").write_text(
        "word\tpos\tsenses.form_of.word\tsenses.tags\tsenses.id.hash\n"
        '"cię"\t"pron"\t"ty"\t1\t"h1"\n'
        '"-nego"\t"suffix"\t"-ny"\t2\t"h2"\n',
        encoding="utf-8",
    )
    (src / "declinable_forms_tags_schemas.tsv").write_text(
        'schema_id\tsenses.tags\n1\t["comparative"]\n', encoding="utf-8"
    )
    (src / "declinable_forms_alternatives.tsv").write_text(
        'record_row\tform\n1\t"lepszy_alt"\n', encoding="utf-8"
    )
    (src / "declinable_forms_head_args2_exceptions.tsv").write_text(
        "record_row\thead_templates.args.2\n", encoding="utf-8"
    )
    (src / "declinable_forms.tsv").write_text(
        "word\tsenses.form_of.word\tsenses.tags\tsenses.id.hash\n"
        '"lepszy"\t"dobry"\t1\t"d1"\n',
        encoding="utf-8",
    )
    (src / "sample_declinable_forms.tsv").write_text(
        "word\tsenses.form_of.word\tsenses.tags\tsenses.id.hash\n"
        '"lepszy"\t"dobry"\t1\t"d1"\n',
        encoding="utf-8",
    )
    (src / "records_head_name_exceptions.tsv").write_text(
        'record_row\thead_templates.name\n3\t"pl-participle"\n',
        encoding="utf-8",
    )
    (src / "records_tags_schemas.tsv").write_text(
        "schema_id\tsenses.tags\n"
        '1\t["morpheme","colloquial"]\n'
        "2\t[]\n"
        '3\t["transitive","literary"]\n',
        encoding="utf-8",
    )
    (src / "records.tsv").write_text(
        "head_templates.args.1\tpos\tsenses.tags\tsenses.id.hash\tword\n"
        '"pl"\t"prefix"\t1\t"r1"\t"pseudo-"\n'
        '"-"\t"adv"\t2\t"r2"\t"zima"\n'
        '"pass"\t"verb"\t1\t"r3"\t"przyłozóny"\n'
        '"m-in"\t"noun"\t1\t"r4"\t"dom"\n'
        '"impf"\t"verb"\t3\t"r5"\t"pisać"\n',
        encoding="utf-8",
    )
    (src / "sample_records.tsv").write_text(
        "head_templates.args.1\tpos\tsenses.tags\tsenses.id.hash\tword\n"
        '"pl"\t"prefix"\t1\t"r1"\t"pseudo-"\n'
        '"impf"\t"verb"\t3\t"r5"\t"pisać"\n',
        encoding="utf-8",
    )
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "kaikki_enwiktionary": {
                "inflected_forms": {
                    "path": "kaikki_enwiktionary/inflected_forms.tsv",
                    "rows": 1,
                    "sample_file": {
                        "path": (
                            "kaikki_enwiktionary/sample_inflected_forms.tsv"
                        ),
                        "rows": 1,
                    },
                },
                "declinable_forms": {
                    "path": "kaikki_enwiktionary/declinable_forms.tsv",
                    "rows": 1,
                    "sample_file": {
                        "path": (
                            "kaikki_enwiktionary/sample_declinable_forms.tsv"
                        ),
                        "rows": 1,
                    },
                },
                "records": {
                    "path": "kaikki_enwiktionary/records.tsv",
                    "rows": 5,
                    "sample_file": {
                        "path": "kaikki_enwiktionary/sample_records.tsv",
                        "rows": 2,
                    },
                },
            }
        },
    )
    dst = output / "kaikki_enwiktionary"
    assert sorted(p.name for p in dst.iterdir()) == [
        "affixes.tsv",
        "records.tsv",
        "sample_affixes.tsv",
        "sample_records.tsv",
    ]
    lines = (dst / "records.tsv").read_text(encoding="utf-8").splitlines()
    expected_hdr = (
        "form\tlemma\tpos\tpodklasa\todm.liczba\todm.przypadek\todm.rodzaj\t"
        "odm.żywotność\tczas.aspekt\tczas.przechodniość\tprzym_przysl.stopień\t"
        f"zaim.akcent\t{DIVIDER_COLUMN}\tsenses.tags"
    )
    assert lines[0] == expected_hdr
    # ``lepszy_alt`` is routed to deferred/ as multiword (underscore).
    expected_rec_lines = 29
    assert len(lines) == expected_rec_lines
    assert lines[4].startswith("\tpisać\tczasownik\t\t\t\t\t\tniedokonany\t")
    assert lines[4].endswith(f"{DIVIDER_VALUE}\tliterary")
    assert lines[5].startswith("cię\tty\tzaimek\t\tpojedyncza\tbiernik\t")
    assert lines[5].endswith(f"{DIVIDER_VALUE}\t")
    assert lines[6].startswith("ciebie\tty\tzaimek\t")
    assert lines[7].startswith("lepszy\tdobry\tprzymiotnik\t")
    assert all("lepszy_alt" not in ln for ln in lines)
    assert all(", " not in ln for ln in lines)
    aff_lines = (dst / "affixes.tsv").read_text(encoding="utf-8").splitlines()
    expected_aff_hdr = (
        "form\taffix\taffix_type\todm.liczba\todm.przypadek\todm.rodzaj\t"
        f"{DIVIDER_COLUMN}\tsenses.tags"
    )
    assert aff_lines == [
        expected_aff_hdr,
        f"\tpseudo\tprefiks\t\t\t\t{DIVIDER_VALUE}\tcolloquial",
        (
            "nego\tny\tsufiks\tpojedyncza\tdopełniacz\tmęski\t"
            f"{DIVIDER_VALUE}\t"
        ),
    ]
    sample_lines = (
        (dst / "sample_records.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert sample_lines[0] == expected_hdr
    # 1 record + 2 inflected + 22 declinable + header.
    expected_sample_lines = 26
    assert len(sample_lines) == expected_sample_lines
    saff_lines = (
        (dst / "sample_affixes.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert saff_lines == aff_lines
    assert summary["stats"] == {
        "per_source": {"kaikki_enwiktionary": 30},
        "total_records": 30,
        "total_deferred": 1,
        "total_removed": 0,
        "total_raw_deferred": 0,
    }
    tables = summary["tables"]
    assert isinstance(tables, dict)
    assert list(tables["kaikki_enwiktionary"]) == ["records", "affixes"]
    assert tables["kaikki_enwiktionary"]["records"]["rows"] == (
        expected_rec_lines - 1
    )
    assert (
        tables["kaikki_enwiktionary"]["affixes"]["rows"] == len(aff_lines) - 1
    )


def test_kaikki_en_declinable_does_not_leak_base_tags(tmp_path: Path) -> None:
    """Base masculine/singular must not leak into paradigm rows."""
    native = tmp_path / "words"
    src = native / "kaikki_enwiktionary"
    src.mkdir(parents=True)
    (src / "declinable_forms_tags_schemas.tsv").write_text(
        "schema_id\tsenses.tags\n"
        '1\t["adjectival","masculine","participle","passive","singular"]\n',
        encoding="utf-8",
    )
    (src / "declinable_forms_alternatives.tsv").write_text(
        "record_row\tform\n", encoding="utf-8"
    )
    (src / "declinable_forms_head_args2_exceptions.tsv").write_text(
        "record_row\thead_templates.args.2\n", encoding="utf-8"
    )
    (src / "declinable_forms.tsv").write_text(
        "word\tsenses.form_of.word\tsenses.tags\tsenses.id.hash\n"
        '"pity"\t"pić"\t1\t"ZWRm8kgh"\n',
        encoding="utf-8",
    )
    (src / "records.tsv").write_text(
        "head_templates.args.1\tpos\tsenses.tags\tsenses.id.hash\tword\n",
        encoding="utf-8",
    )
    output, _ = _run_parse(
        tmp_path,
        native,
        {
            "kaikki_enwiktionary": {
                "records": {
                    "path": "kaikki_enwiktionary/records.tsv",
                    "rows": 0,
                },
                "declinable_forms": {
                    "path": "kaikki_enwiktionary/declinable_forms.tsv",
                    "rows": 1,
                },
            }
        },
    )
    rows = (
        (output / "kaikki_enwiktionary" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    hdr = rows[0].split("\t")
    by_form = {
        line.split("\t")[0]: dict(zip(hdr, line.split("\t"), strict=True))
        for line in rows[1:]
    }
    assert by_form["pitej"]["odm.liczba"] == "pojedyncza"
    assert by_form["pitej"]["odm.rodzaj"] == "żeński"
    assert by_form["pitą"]["odm.rodzaj"] == "żeński"
    assert by_form["pitych"]["odm.liczba"] == "mnoga"
    assert by_form["pitymi"]["odm.liczba"] == "mnoga"


def test_group_b_kaikki_pl_expansion_and_mismatch(tmp_path: Path) -> None:
    """Restructure plWiktionary into records + relations."""
    native = tmp_path / "words"
    src = native / "kaikki_plwiktionary"
    src.mkdir(parents=True)
    (src / "pos_titles.tsv").write_text(
        'pos_title_id\tpos_title\n1\t"rzeczownik"\n2\t"przyrostek"\n',
        encoding="utf-8",
    )
    (src / "tags_schemas.tsv").write_text(
        'schema_id\ttags\n1\t["inanimate","masculine"]\n2\t[]\n',
        encoding="utf-8",
    )
    (src / "forms_endings.tsv").write_text(
        'pattern_id\tcut\tendings\n1\t0\t["u","a"]\n2\t1\t["a"]\n',
        encoding="utf-8",
    )
    (src / "forms_tags_schemas.tsv").write_text(
        "schema_id\tforms.tags\n"
        '1\t[["genitive","singular"],["nominative","plural"]]\n'
        '2\t[["genitive","singular"]]\n'
        '3\t[["nominative","singular","feminine"]]\n',
        encoding="utf-8",
    )
    (src / "related_tags_schemas.tsv").write_text(
        'schema_id\ttags\n1\t["noun","masculine","inanimate"]\n'
        '2\t["verb","imperfective"]\n'
        '3\t["suffix"]\n'
        '4\t["prefix"]\n',
        encoding="utf-8",
    )
    (src / "records.tsv").write_text(
        "forms.form\tforms.tags\tpos_title\tsenses.glosses\t"
        "senses.id.hash\ttags\tword\n"
        '1\t1\t1\t"gloss"\t"h1"\t1\t"kot"\n'
        '2\t3\t2\t"gloss"\t"h2"\t2\t"-aty"\n',
        encoding="utf-8",
    )
    (src / "sample_records.tsv").write_text(
        "forms.form\tforms.tags\tpos_title\tsenses.glosses\t"
        "senses.id.hash\ttags\tword\n"
        '1\t1\t1\t"gloss"\t"h1"\t1\t"kot"\n'
        '2\t3\t2\t"gloss"\t"h2"\t2\t"-aty"\n',
        encoding="utf-8",
    )
    (src / "related.tsv").write_text(
        'record_row\tword\ttags_id\n1\t"kocur"\t1\n1\t"kocić"\t2\n'
        '1\t"kocić"\t2\n1\t"letni"\t3\n1\t"prawo"\t4\n1\t"prawo-"\t4\n',
        encoding="utf-8",
    )
    (src / "sample_related.tsv").write_text(
        'record_row\tword\ttags_id\n1\t"kocur"\t1\n1\t"letni"\t3\n',
        encoding="utf-8",
    )
    (src / "etymology_links.tsv").write_text(
        'record_row\tdisplay\n1\t"-ik"\n', encoding="utf-8"
    )
    (src / "sample_etymology_links.tsv").write_text(
        'record_row\tdisplay\n1\t"-ik"\n', encoding="utf-8"
    )
    (src / "related_phrases.tsv").write_text(
        'record_row\tword\n1\t"dziki kot"\n', encoding="utf-8"
    )
    (src / "sample_related_phrases.tsv").write_text(
        'record_row\tword\n1\t"dziki kot"\n', encoding="utf-8"
    )
    pl_tree: dict[str, object] = {
        "kaikki_plwiktionary": {
            "plwiktionary-pl.jsonl.gz": {
                "records": {
                    "path": "kaikki_plwiktionary/records.tsv",
                    "rows": 1,
                    "sample_file": {
                        "path": "kaikki_plwiktionary/sample_records.tsv",
                        "rows": 1,
                    },
                    "related_table": {
                        "path": "kaikki_plwiktionary/related.tsv",
                        "rows": 3,
                        "sample_file": {
                            "path": "kaikki_plwiktionary/sample_related.tsv",
                            "rows": 1,
                        },
                        "phrases_file": {
                            "path": "kaikki_plwiktionary/related_phrases.tsv",
                            "rows": 1,
                            "sample_file": {
                                "path": (
                                    "kaikki_plwiktionary/"
                                    "sample_related_phrases.tsv"
                                ),
                                "rows": 1,
                            },
                        },
                    },
                    "etymology_tables": {
                        "links_file": {
                            "path": "kaikki_plwiktionary/etymology_links.tsv",
                            "rows": 1,
                            "sample_file": {
                                "path": (
                                    "kaikki_plwiktionary/"
                                    "sample_etymology_links.tsv"
                                ),
                                "rows": 1,
                            },
                        }
                    },
                }
            }
        }
    }
    output, summary = _run_parse(tmp_path, native, pl_tree)
    dst = output / "kaikki_plwiktionary"
    assert sorted(p.name for p in dst.iterdir()) == [
        "affixes.tsv",
        "records.tsv",
        "relations.tsv",
        "sample_affixes.tsv",
        "sample_records.tsv",
        "sample_relations.tsv",
    ]
    rec_lines = (dst / "records.tsv").read_text(encoding="utf-8").splitlines()
    # 2 endings + 1 lemma + 2 unique related ("kocić" deduplicated).
    expected_pl_lines = 6
    assert len(rec_lines) == expected_pl_lines
    assert rec_lines[0] == (
        "form\tlemma\tpos\todm.liczba\todm.przypadek\t"
        "odm.rodzaj\todm.żywotność\tczas.aspekt"
    )
    assert rec_lines[1].startswith(
        "kotu\tkot\trzeczownik\tpojedyncza\tdopełniacz\tmęski\tnieżywotny\t"
    )
    assert rec_lines[2].startswith(
        "kota\tkot\trzeczownik\tmnoga\tmianownik\tmęski\tnieżywotny\t"
    )
    assert rec_lines[3].startswith(
        "kot\tkot\trzeczownik\t\t\tmęski\tnieżywotny\t"
    )
    assert rec_lines[4].startswith(
        "\tkocur\trzeczownik\t\t\tmęski\tnieżywotny\t"
    )
    assert rec_lines[5].startswith("\tkocić\tczasownik\t\t\t\t\tniedokonany")
    aff_lines = (dst / "affixes.tsv").read_text(encoding="utf-8").splitlines()
    assert aff_lines == [
        "form\taffix\taffix_type\todm.liczba\todm.przypadek\todm.rodzaj",
        "ata\taty\tsufiks\tpojedyncza\tmianownik\tżeński",
        "aty\taty\tsufiks\t\t\t",
        "\tletni\tsufiks\t\t\t",
        "\tprawo\tprefiks\t\t\t",
    ]
    assert (dst / "sample_affixes.tsv").read_text(
        encoding="utf-8"
    ).splitlines() == aff_lines[:-1]
    rel_lines = (
        (dst / "relations.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert rel_lines == [
        "source\ttarget\trelation_type",
        "kot\tkocur\tpokrewne",
        "kot\tkocić\tpokrewne",
        "kot\tletni\tpokrewne",
        "kot\tprawo\tpokrewne",
    ]
    assert (
        len(
            (output / "deferred" / "kaikki_plwiktionary" / "relations.tsv")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        == len(rel_lines) - 1
    )
    assert (dst / "sample_records.tsv").read_text(
        encoding="utf-8"
    ).splitlines()[0] == rec_lines[0]
    assert (dst / "sample_relations.tsv").read_text(
        encoding="utf-8"
    ).splitlines() == [
        "source\ttarget\trelation_type",
        "kot\tkocur\tpokrewne",
        "kot\tletni\tpokrewne",
    ]
    _assert_canonical_headers(output)
    assert summary["stats"] == {
        "per_source": {"kaikki_plwiktionary": 13},
        "total_records": 13,
        "total_deferred": 3,
        "total_removed": 0,
        "total_raw_deferred": 0,
    }
    tables = summary["tables"]
    assert isinstance(tables, dict)
    assert list(tables["kaikki_plwiktionary"]["plwiktionary-pl.jsonl.gz"]) == [
        "records",
        "affixes",
        "relations",
    ]

    (src / "related.tsv").write_text(
        'record_row\tword\ttags_id\n99\t"kocur"\t1\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Invalid record_row 99"):
        _run_parse(tmp_path / "bad_row", native, pl_tree)

    (src / "related.tsv").write_text(
        'record_row\tword\ttags_id\n1\t"kocur"\t1\n', encoding="utf-8"
    )
    (src / "records.tsv").write_text(
        "forms.form\tforms.tags\tpos_title\tsenses.glosses\t"
        "senses.id.hash\ttags\tword\n"
        '1\t2\t1\t"gloss"\t"h1"\t1\t"kot"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Length mismatch"):
        _run_parse(tmp_path / "bad", native, pl_tree)


def test_group_c_d_e_normalization_and_expansion(tmp_path: Path) -> None:
    """Test plwordnet, morphynet, polish_wfn, and suffixes."""
    native = tmp_path / "words"
    for dname in (
        "plwordnet",
        "morphynet",
        "polish_wfn",
    ):
        (native / dname).mkdir(parents=True)
    (native / "plwordnet" / "lexical_entries.tsv").write_text(
        "written_form\tpart_of_speech\nkot\tn\n", encoding="utf-8"
    )
    (native / "plwordnet" / "sample_lexical_entries.tsv").write_text(
        "written_form\tpart_of_speech\nkot\tn\n", encoding="utf-8"
    )
    (native / "plwordnet" / "synset_pos_exceptions.tsv").write_text(
        "synset_row\tpart_of_speech\n33\ta\n", encoding="utf-8"
    )
    (native / "plwordnet" / "sample_synset_pos_exceptions.tsv").write_text(
        "synset_row\tpart_of_speech\n33\ta\n", encoding="utf-8"
    )
    (native / "morphynet" / "records.tsv").write_text(
        "source_word\ttarget_word\tsource_pos\ttarget_pos\t"
        "morpheme\taffix_type\tdataset\n"
        "słowo\tsłownik\tN\tU\tnik\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )
    (native / "polish_wfn" / "records.tsv").write_text(
        "node_id\tword\tparent_id\tdataset\n"
        "0\t+kroć\t\tpolish_wfn\n"
        "1\tkot\t0\tpolish_wfn\n",
        encoding="utf-8",
    )
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "plwordnet": {
                "wn.xml.gz": {
                    "lexical_entries": {
                        "path": "plwordnet/lexical_entries.tsv",
                        "storage": "local",
                        "rows": 1,
                        "sample_file": {
                            "path": "plwordnet/sample_lexical_entries.tsv",
                            "storage": "git",
                            "rows": 1,
                        },
                    },
                    "synsets": {
                        "path": "plwordnet/synsets.tsv",
                        "rows": 1,
                        "plwordnet_synsets": {
                            "pos_exceptions_file": {
                                "path": "plwordnet/synset_pos_exceptions.tsv",
                                "rows": 1,
                                "sample_file": {
                                    "path": (
                                        "plwordnet/"
                                        "sample_synset_pos_exceptions.tsv"
                                    ),
                                    "rows": 1,
                                },
                            }
                        },
                    },
                }
            },
            "morphynet": {
                "records": {"path": "morphynet/records.tsv", "rows": 1}
            },
            "polish_wfn": {
                "records": {"path": "polish_wfn/records.tsv", "rows": 2}
            },
        },
    )
    assert sorted(p.name for p in (output / "plwordnet").iterdir()) == [
        "records.tsv",
        "sample_records.tsv",
    ]
    plw = (
        (output / "plwordnet" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert plw == [
        "lemma\tpos",
        "kot\trzeczownik",
    ]
    assert (output / "plwordnet" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ).splitlines() == plw
    tables = summary["tables"]
    assert isinstance(tables, dict)
    assert list(tables["plwordnet"]["wn.xml.gz"]) == ["records"]
    stats = summary["stats"]
    assert isinstance(stats, dict)
    assert stats["per_source"]["plwordnet"] == 1
    mn = (
        (output / "morphynet" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert mn == [
        "lemma\tpos",
        "słowo\trzeczownik",
        "słownik\t",
    ]
    mn_rel = (
        (output / "morphynet" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert mn_rel == [
        "source\ttarget\trelation_type\tsource_pos\taffix",
        "słowo\tsłownik\tderywacja sufiksalna\trzeczownik\tnik",
    ]
    wfn = (
        (output / "polish_wfn" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert wfn == ["lemma", "kot"]
    wfn_aff = (
        (output / "polish_wfn" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert wfn_aff == [
        "affix\taffix_type",
        "kroć\tsufiks",
    ]
    wfn_rel = (
        (output / "polish_wfn" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert wfn_rel == [
        "source\ttarget\trelation_type",
        "kroć\tkot\tderywacja",
    ]
    _assert_canonical_headers(output)


def test_morphynet_restructure(tmp_path: Path) -> None:
    """Split MorphyNet into deduplicated records and relations TSVs."""
    native = tmp_path / "words"
    src = native / "morphynet"
    src.mkdir(parents=True)
    header = (
        "source_word\ttarget_word\tsource_pos\ttarget_pos\t"
        "morpheme\taffix_type\tdataset\n"
    )
    (src / "records.tsv").write_text(
        header
        + "wieść\tpowieść\tV\tV\tpo\tprefix\tmorphynet\n"
        + "wieść\tpowieść\tV\tN\tpo\tprefix\tmorphynet\n"
        + "wieść\tpowieść\tV\tN\tpo\tprefix\tmorphynet\n"
        + "słowo\tsłownik\tN\tN\tnik\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )
    (src / "sample_records.tsv").write_text(
        header + "wieść\tpowieść\tV\tN\tpo\tprefix\tmorphynet\n",
        encoding="utf-8",
    )
    tree: dict[str, object] = {
        "morphynet": {
            "pol.derivational.v1.tsv": {
                "records": {
                    "path": "morphynet/records.tsv",
                    "storage": "local",
                    "rows": 4,
                    "sample_file": {
                        "path": "morphynet/sample_records.tsv",
                        "storage": "git",
                        "rows": 1,
                    },
                }
            }
        }
    }
    output, summary = _run_parse(tmp_path, native, tree)
    dst = output / "morphynet"
    assert sorted(p.name for p in dst.iterdir()) == [
        "records.tsv",
        "relations.tsv",
        "sample_records.tsv",
        "sample_relations.tsv",
    ]
    rec = (dst / "records.tsv").read_text(encoding="utf-8").splitlines()
    assert rec == [
        "lemma\tpos",
        "wieść\tczasownik",
        "powieść\tczasownik",
        "powieść\trzeczownik",
        "słowo\trzeczownik",
        "słownik\trzeczownik",
    ]
    rel = (dst / "relations.tsv").read_text(encoding="utf-8").splitlines()
    assert rel == [
        "source\ttarget\trelation_type\tsource_pos\ttarget_pos\taffix",
        "wieść\tpowieść\tderywacja prefiksalna\tczasownik\tczasownik\tpo",
        "wieść\tpowieść\tderywacja prefiksalna\tczasownik\trzeczownik\tpo",
        "słowo\tsłownik\tderywacja sufiksalna\trzeczownik\trzeczownik\tnik",
    ]
    _assert_canonical_headers(output)
    srec = (
        (dst / "sample_records.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert srec == [rec[0], rec[1], rec[3]]
    srel = (
        (dst / "sample_relations.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert srel == [rel[0], rel[2]]
    tables = summary["tables"]
    assert isinstance(tables, dict)
    meta = tables["morphynet"]["pol.derivational.v1.tsv"]
    assert list(meta) == ["records", "relations"]
    assert meta["records"]["storage"] == "local"
    assert meta["relations"]["storage"] == "local"
    assert meta["records"]["sample_file"]["storage"] == "git"
    assert meta["relations"]["sample_file"]["storage"] == "git"
    assert summary["stats"] == {
        "per_source": {"morphynet": 8},
        "total_records": 8,
    }
    (src / "records.tsv").write_text(
        header + "a\tb\tN\tN\tx\tinfix\tmorphynet\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Unknown MorphyNet affix_type"):
        _run_parse(tmp_path / "bad", native, tree)


def test_polish_wfn_restructure(tmp_path: Path) -> None:
    """Split Polish WFN into records and derivation relations TSVs."""
    native = tmp_path / "words"
    src = native / "polish_wfn"
    src.mkdir(parents=True)
    header = "node_id\tword\tparent_id\tdataset\n"
    (src / "records.tsv").write_text(
        header
        + "0\t+kroć\t\tpolish_wfn\n"
        + "1\tdom\t\tpolish_wfn\n"
        + "2\tdomek\t1\tpolish_wfn\n"
        + "3\t-krotny\t\tpolish_wfn\n",
        encoding="utf-8",
    )
    tree: dict[str, object] = {
        "polish_wfn": {
            "polish-wfn-0.5.zip": {
                "records": {
                    "path": "polish_wfn/records.tsv",
                    "storage": "local",
                    "rows": 4,
                }
            }
        }
    }
    output, summary = _run_parse(tmp_path, native, tree)
    dst = output / "polish_wfn"
    assert sorted(p.name for p in dst.iterdir()) == [
        "affixes.tsv",
        "records.tsv",
        "relations.tsv",
    ]
    rec = (dst / "records.tsv").read_text(encoding="utf-8").splitlines()
    assert rec == [
        "lemma",
        "dom",
        "domek",
    ]
    aff = (dst / "affixes.tsv").read_text(encoding="utf-8").splitlines()
    assert aff == [
        "affix\taffix_type",
        "kroć\tsufiks",
        "krotny\tsufiks",
    ]
    rel = (dst / "relations.tsv").read_text(encoding="utf-8").splitlines()
    assert rel == [
        "source\ttarget\trelation_type",
        "dom\tdomek\tderywacja",
    ]
    _assert_canonical_headers(output)
    tables = summary["tables"]
    assert isinstance(tables, dict)
    meta = tables["polish_wfn"]["polish-wfn-0.5.zip"]
    assert list(meta) == ["records", "affixes", "relations"]
    assert meta["records"]["storage"] == "local"
    assert meta["affixes"]["storage"] == "local"
    assert meta["relations"]["storage"] == "local"
    assert summary["stats"] == {
        "per_source": {"polish_wfn": 5},
        "total_records": 5,
    }
    (src / "records.tsv").write_text(
        header + "0\tdomek\t99\tpolish_wfn\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Unknown parent_id"):
        _run_parse(tmp_path / "bad_parent", native, tree)
    (src / "records.tsv").write_text(
        header + "0\tdom\t\tpolish_wfn\n0\tdomek\t\tpolish_wfn\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Conflicting node_id"):
        _run_parse(tmp_path / "bad_id", native, tree)


def test_wiktionary_affixes_normalization_and_merge(tmp_path: Path) -> None:
    """Normalize prefixes and merge suffixes + suffix_forms in 00c."""
    native = tmp_path / "words"
    for dname in ("wiktionary_prefixes", "wiktionary_suffixes"):
        (native / dname).mkdir(parents=True)
    (native / "wiktionary_prefixes" / "records.tsv").write_text(
        "prefix\tmeaning_en\tsource_languages\texamples\n"
        "aktyno\tactino-\tgrc\taktynomikoza, aktynometria\n",
        encoding="utf-8",
    )
    (native / "wiktionary_prefixes" / "sample_records.tsv").write_text(
        "prefix\tmeaning_en\tsource_languages\texamples\tsources\n"
        "aktyno\tactino-\tgrc\taktynomikoza, aktynometria\t"
        "wiktionary_prefixes\n",
        encoding="utf-8",
    )
    (native / "wiktionary_suffixes" / "records.tsv").write_text(
        "suffix\tkind\tmeaning_en\tsource_languages\texamples\n"
        "aczka\tsuffix\tdesc\t\tpływaczka,obieraczka\n",
        encoding="utf-8",
    )
    (native / "wiktionary_suffixes" / "sample_records.tsv").write_text(
        "suffix\tkind\tmeaning_en\tsource_languages\texamples\tsources\n"
        "aczka\tsuffix\tdesc\t\tpływaczka,obieraczka\twiktionary_suffixes\n",
        encoding="utf-8",
    )
    (native / "wiktionary_suffixes" / "suffix_forms.tsv").write_text(
        "suffix\tmeaning_en\n"
        "ach\tnoun form of -um; noun form of -a\n"
        "ego\tforms personal masculine genitive singular adjectives\n"
        "elu\tinfl of -el loc//voc s\n"
        "era\tinfl of -er gen//acc s\n"
        "ery\tinfl of -er nom//acc//voc p; noun form of -er\n"
        "grafij\t(archaic) infl of -grafia gen p\n"
        "li\tinterrogative particle; emphatic particle; "
        "adjective form of -ły\n"
        "owu\t(archaic, only after ku) infl of -ów dat s; noun form of -owo\n",
        encoding="utf-8",
    )
    (native / "wiktionary_suffixes" / "sample_suffix_forms.tsv").write_text(
        "suffix\tmeaning_en\tsources\n"
        "ach\tnoun form of -um; noun form of -a\twiktionary_suffixes\n",
        encoding="utf-8",
    )
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "wiktionary_prefixes": {
                "prefixes.tsv": {
                    "records": {
                        "path": "wiktionary_prefixes/records.tsv",
                        "rows": 1,
                        "sample_file": {
                            "path": "wiktionary_prefixes/sample_records.tsv",
                            "storage": "git",
                            "rows": 1,
                        },
                    }
                }
            },
            "wiktionary_suffixes": {
                "suffixes.tsv": {
                    "records": {
                        "path": "wiktionary_suffixes/records.tsv",
                        "rows": 1,
                        "sample_file": {
                            "path": "wiktionary_suffixes/sample_records.tsv",
                            "storage": "git",
                            "rows": 1,
                        },
                    },
                    "suffix_forms": {
                        "path": "wiktionary_suffixes/suffix_forms.tsv",
                        "rows": 8,
                        "sample_file": {
                            "path": (
                                "wiktionary_suffixes/sample_suffix_forms.tsv"
                            ),
                            "storage": "git",
                            "rows": 1,
                        },
                    },
                }
            },
        },
    )
    assert sorted(
        p.name for p in (output / "wiktionary_prefixes").iterdir()
    ) == [
        "affixes.tsv",
        "relations.tsv",
        "sample_affixes.tsv",
        "sample_relations.tsv",
    ]
    pref = (
        (output / "wiktionary_prefixes" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert pref == [
        "affix\taffix_type",
        "aktyno\tprefiks",
    ]
    spref = (
        (output / "wiktionary_prefixes" / "sample_affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert spref == pref
    pref_rel = (
        (output / "wiktionary_prefixes" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert pref_rel == [
        "source\ttarget\trelation_type",
        "aktyno\taktynomikoza\tprzykład afiksu",
        "aktyno\taktynometria\tprzykład afiksu",
    ]
    assert sorted(
        p.name for p in (output / "wiktionary_suffixes").iterdir()
    ) == [
        "affixes.tsv",
        "relations.tsv",
        "sample_affixes.tsv",
        "sample_relations.tsv",
    ]
    suf = (
        (output / "wiktionary_suffixes" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    # Header + 1 base + 16 unique atomic 1NF forms (dup "li" dropped).
    expected_suf_lines = 18
    assert len(suf) == expected_suf_lines
    assert suf[0] == (
        "form\taffix\taffix_type\ttarget_pos\todm.liczba\todm.przypadek\t"
        "odm.rodzaj\todm.żywotność\todm.osobowość"
    )
    assert suf[1] == "\taczka\tsufiks\t\t\t\t\t\t"
    assert suf[2] == "ach\tum\tsufiks\trzeczownik\t\t\t\t\t"
    assert suf[3] == "ach\ta\tsufiks\trzeczownik\t\t\t\t\t"
    assert suf[4] == (
        "\tego\tsufiks\tprzymiotnik\tpojedyncza\tdopełniacz\t"
        "męski\tżywotny\tosobowy"
    )
    assert suf[5] == "elu\tel\tsufiks\t\tpojedyncza\tmiejscownik\t\t\t"
    assert suf[6] == "elu\tel\tsufiks\t\tpojedyncza\twołacz\t\t\t"
    assert suf[13] == "grafij\tgrafia\tsufiks\t\tmnoga\tdopełniacz\t\t\t"
    assert suf[15] == "li\tły\tsufiks\tprzymiotnik\t\t\t\t\t"
    assert suf[17] == "owu\towo\tsufiks\trzeczownik\t\t\t\t\t"
    assert all(", " not in ln for ln in suf)
    suf_rel = (
        (output / "wiktionary_suffixes" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert suf_rel == [
        "source\ttarget\trelation_type",
        "aczka\tpływaczka\tprzykład afiksu",
        "aczka\tobieraczka\tprzykład afiksu",
    ]
    _assert_canonical_headers(output)
    ssuf = (
        (output / "wiktionary_suffixes" / "sample_affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert ssuf == [suf[0], suf[1], suf[2], suf[3]]
    tables = summary["tables"]
    assert isinstance(tables, dict)
    assert list(tables["wiktionary_prefixes"]["prefixes.tsv"]) == [
        "affixes",
        "relations",
    ]
    assert list(tables["wiktionary_suffixes"]["suffixes.tsv"]) == [
        "affixes",
        "relations",
    ]
    stats = summary["stats"]
    assert isinstance(stats, dict)
    expected_suf_total = expected_suf_lines - 1 + 2
    assert stats["per_source"]["wiktionary_suffixes"] == expected_suf_total
    expected_pref_total = 3
    assert stats["per_source"]["wiktionary_prefixes"] == expected_pref_total


def test_parse_divider_rejects_missing_column(tmp_path: Path) -> None:
    """Fail if a table with dividers misses a configured column."""
    native = tmp_path / "words"
    src = native / "ccpl"
    src.mkdir(parents=True)
    (src / "records.tsv").write_text(
        "orth\tlex.base\tns\nno\tno\tfalse\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"lex\.ctag"):
        _run_parse(
            tmp_path,
            native,
            {"ccpl": {"records": {"path": "ccpl/records.tsv", "rows": 1}}},
        )


def test_normalization_helpers_stay_in_canonical_pos() -> None:
    """Ensure direct helper calls emit only canonical POS values."""
    results = [
        normalize_nkjp_ctag("qub"),
        normalize_nkjp_ctag("burk"),
        normalize_nkjp_ctag("numcol:pl:acc:m1:rec"),
        normalize_ud_row(
            "kota",
            "NOUN",
            UdFeatures(gender="Masc.Anim", case="Gen", number="Sing"),
        ),
        normalize_enwikt_tags("adj", ["comparative"]),
        normalize_enwikt_record_ctag("verb", "pl"),
        normalize_plwikt_ctag(
            "rzeczownik", ["feminine"], ["genitive", "singular"]
        ),
        normalize_plwikt_related(["verb", "perfective"]),
    ]
    for pos, _ctag in results:
        assert pos in CANONICAL_POS
    with pytest.raises(DeferRowError, match="corrupted_ctag"):
        normalize_ccpl_ctag("prep:co")
    with pytest.raises(DeferRowError, match="error_lua_exec"):
        normalize_enwikt_tags("verb", ["error-lua-exec", "future"])
    assert normalize_nkjp_ctag("xxx") == ("", "xxx")
    assert normalize_nkjp_ctag("xxs:nom") == ("", "xxs:nom")
    assert expand_suffix_forms_meaning("infl of -el loc//voc s") == [
        ("el", "")
    ]
    assert split_ctag_columns("") == ("\t" * 21,)
    assert split_ctag_columns("f")[0].split("\t")[3:6] == [
        "żeński",
        "",
        "",
    ]
    assert split_ctag_columns("perf")[0].split("\t")[7] == "dokonany"
    assert split_ctag_columns("impt:sg:sec")[0].split("\t")[1:7] == [
        "pojedyncza",
        "",
        "",
        "",
        "",
        "rozkazujący",
    ]
    assert split_ctag_columns("praet:sg:m1:cond")[0].split("\t")[0] == (
        "czas przeszły"
    )
    assert split_ctag_columns("praet:sg:m1:cond")[0].split("\t")[6] == (
        "przypuszczający"
    )
    assert split_ctag_columns("fin:sg:ter:imperf")[0].split("\t")[0] == (
        "czas nieprzeszły"
    )
    assert split_ctag_columns("fin:sg:ter:imperf")[0].split("\t")[6] == (
        "oznajmujący"
    )
    assert normalize_nkjp_ctag("cond:sg:m1.m2.m3:pri:imperf") == (
        "czasownik",
        "cond:sg:m1.m2.m3:pri:imperf",
    )
    cond_rows = split_ctag_columns("cond:sg:m1.m2.m3:pri:imperf")
    assert len(cond_rows) == 1
    cond_cols = cond_rows[0].split("\t")
    assert cond_cols[3:7] == ["męski", "", "", "przypuszczający"]
    assert cond_cols[11] == "pierwsza"
    praet_rows = split_ctag_columns("praet:sg:m1.m2.m3:pri:imperf")
    assert len(praet_rows) == 1
    praet_cols = praet_rows[0].split("\t")
    assert praet_cols[3:7] == ["męski", "", "", "oznajmujący"]
    assert praet_cols[11] == "pierwsza"
    # Cartesian 1NF expansion with masculine gender tree reduction.
    subst_rows = split_ctag_columns("subst:sg:nom.acc:m2.m3")
    expected_subst_rows = 2
    assert len(subst_rows) == expected_subst_rows
    assert {tuple(r.split("\t")[2:6]) for r in subst_rows} == {
        ("mianownik", "męski", "", "nieosobowy"),
        ("biernik", "męski", "", "nieosobowy"),
    }
    adj_rows = split_ctag_columns("adj:sg:nom.voc:m1.m2.m3:pos")
    expected_adj_rows = 2
    assert len(adj_rows) == expected_adj_rows
    assert all(", " not in r for r in adj_rows)
    with pytest.raises(ValueError, match="Unknown NKJP/SGJP feature token"):
        split_ctag_columns("subst:bogus")


def test_gender_reduction_and_extract_genders() -> None:
    """Verify hierarchical gender reduction and Wiktionary decoding."""
    from polmorfex.pipeline.parsed_sources.normalization import (  # noqa: PLC0415
        _extract_genders,
    )

    def _triples(ctag: str) -> set[tuple[str, str, str]]:
        return {tuple(r.split("\t")[3:6]) for r in split_ctag_columns(ctag)}  # type: ignore[misc]

    def _num_triples(ctag: str) -> set[tuple[str, str, str, str]]:
        return {
            (c[1], c[3], c[4], c[5])
            for c in (r.split("\t") for r in split_ctag_columns(ctag))
        }

    assert _triples("adj:sg:dat:m1.m2.m3.n:pos") == {
        ("męski", "", ""),
        ("nijaki", "", ""),
    }
    assert _triples("adj:sg:acc:m1.m2:pos") == {("męski", "żywotny", "")}
    assert _triples("adj:pl:dat:m1.m2.m3.f.n:pos") == {
        ("męskoosobowy", "", ""),
        ("niemęskoosobowy", "", ""),
    }
    assert _triples("praet:pl:m2.m3.f.n:imperf") == {
        ("niemęskoosobowy", "", "")
    }
    assert _triples("subst:pl:nom:m3") == {("męski", "nieżywotny", "")}
    assert _triples("subst:pl:nom:m1") == {("męski", "żywotny", "osobowy")}
    assert _triples("ger:pl:gen:n:perf") == {("nijaki", "", "")}
    assert _triples("num:pl:nom:f:congr") == {("żeński", "", "")}
    assert _triples("num:pl:nom:m2.m3.n:congr") == {
        ("męski", "", "nieosobowy"),
        ("nijaki", "", ""),
    }
    assert _num_triples("adj:sg.pl:nom:m1.m2.m3.f.n:pos") == {
        ("pojedyncza", "męski", "", ""),
        ("pojedyncza", "żeński", "", ""),
        ("pojedyncza", "nijaki", "", ""),
        ("mnoga", "męskoosobowy", "", ""),
        ("mnoga", "niemęskoosobowy", "", ""),
    }
    assert _triples("subst:pl:nvir") == {("niemęskoosobowy", "", "")}

    assert _extract_genders({"masculine"}) == "m"
    assert (
        _extract_genders(
            {"dative", "plural", "masculine", "nonvirile"},
            plwikt_form_table=True,
        )
        == "vir.nvir"
    )
    assert (
        _extract_genders(
            {"nominative", "plural", "masculine"},
            plwikt_form_table=True,
        )
        == "vir"
    )
    assert (
        _extract_genders(
            {"genitive", "singular", "masculine", "animate", "inanimate"},
            plwikt_form_table=True,
        )
        == "m"
    )
    assert (
        _extract_genders(
            {"accusative", "singular", "masculine", "animate"},
            plwikt_form_table=True,
        )
        == "ma"
    )
    assert _extract_genders({"masculine", "animal-not-person"}) == "m2"
    assert _extract_genders({"masculine", "personal"}) == "m1"
    assert _extract_genders({"nonvirile"}) == "nvir"
    assert normalize_enwikt_record_ctag("noun", "nv-p") == (
        "rzeczownik",
        "subst:pl:nvir",
    )


def test_parse_deduplicates_identical_output_rows(tmp_path: Path) -> None:
    """Drop exact duplicates including rows differing only in ``ns``."""
    native = tmp_path / "words"
    src = native / "ccpl"
    src.mkdir(parents=True)
    raw = (
        "orth\tlex.base\tlex.ctag\tns\tdataset\n"
        '"no"\t"no"\t"qub"\tfalse\tccpl\n'
        '"no"\t"no"\t"qub"\tfalse\tccpl\n'
        '"no"\t"no"\t"qub"\ttrue\tccpl\n'
    )
    (src / "records.tsv").write_text(raw, encoding="utf-8")
    output, summary = _run_parse(
        tmp_path,
        native,
        {"ccpl": {"records": {"path": "ccpl/records.tsv", "rows": 3}}},
    )
    lines = (
        (output / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    expected_lines = 2
    assert len(lines) == expected_lines
    assert lines[0] == "form\tlemma\tpos"
    assert lines[1] == "no\tno\tpartykuła"
    assert summary["stats"] == {"per_source": {"ccpl": 1}, "total_records": 1}
    _assert_canonical_headers(output)


def _write_uw_fixture(native: Path) -> dict[str, object]:
    src = native / "obserwatorium_uw"
    src.mkdir(parents=True)
    (src / "tags_labels.tsv").write_text(
        'label_id\tlabel\n1\t"Jednostka ciągła"\n2\t"Derywat prosty"\n'
        '3\t"Fraza"\n',
        encoding="utf-8",
    )
    (src / "records.tsv").write_text(
        "headword\tregistered_year\ttags.label\n"
        '"smartfonistka"\t2021\t[1,2]\n'
        '"dać radę"\t2021\t[1,3]\n',
        encoding="utf-8",
    )
    (src / "attested_forms.tsv").write_text(
        "record_row\texample_index\tform\n"
        '1\t1\t"smartfonistki"\n'
        '1\t2\t"smartfonistki"\n'
        '1\t3\t"smartfonistek"\n',
        encoding="utf-8",
    )
    (src / "redirects.tsv").write_text(
        "headword\ttarget\ttags.label\n"
        '"prepers"\t"preppers"\t[1]\n'
        '"pusty"\t""\t[1]\n',
        encoding="utf-8",
    )
    (src / "references.tsv").write_text(
        "record_row\tlevel\ttarget\n"
        '1\tsense\t"smartfonista"\n'
        '1\tsense\t"smartfonistka"\n'
        '1\tsense\t"smartfonista"\n',
        encoding="utf-8",
    )
    (src / "variants.tsv").write_text(
        'record_row\tvariant\n1\t"smarfonistka"\n1\t"smarfonistka"\n',
        encoding="utf-8",
    )
    return {
        "obserwatorium_uw": {
            "entries.jsonl": {
                "records": {
                    "path": "obserwatorium_uw/records.tsv",
                    "storage": "local",
                    "rows": 1,
                    "dictionary_columns": {
                        "tags.label": {
                            "path": "obserwatorium_uw/tags_labels.tsv",
                            "storage": "local",
                            "rows": 2,
                        }
                    },
                    "uw_cleanup": {
                        "tables": {
                            "attested_forms": {
                                "path": "obserwatorium_uw/attested_forms.tsv",
                                "storage": "local",
                                "rows": 3,
                            },
                            "references": {
                                "path": "obserwatorium_uw/references.tsv",
                                "storage": "local",
                                "rows": 3,
                            },
                            "variants": {
                                "path": "obserwatorium_uw/variants.tsv",
                                "storage": "local",
                                "rows": 2,
                            },
                        }
                    },
                },
                "redirects": {
                    "path": "obserwatorium_uw/redirects.tsv",
                    "storage": "local",
                    "rows": 2,
                },
            }
        }
    }


def test_obserwatorium_uw_restructure(tmp_path: Path) -> None:
    """Merge 5 UW tables into deduplicated records and relations."""
    native = tmp_path / "words"
    uw_tree = _write_uw_fixture(native)
    output, summary = _run_parse(tmp_path, native, uw_tree)
    dst = output / "obserwatorium_uw"
    assert sorted(p.name for p in dst.iterdir()) == [
        "records.tsv",
        "relations.tsv",
    ]
    rec_lines = (dst / "records.tsv").read_text(encoding="utf-8").splitlines()
    assert rec_lines == [
        "form\tlemma\tslowotw.typ",
        "\tsmartfonistka\tderywat prosty",
        "smartfonistki\tsmartfonistka\t",
        "smartfonistek\tsmartfonistka\t",
        "\tprepers\t",
        "\tpusty\t",
        "\tpreppers\t",
        "\tsmartfonista\t",
        "\tsmarfonistka\t",
    ]
    rel_lines = (
        (dst / "relations.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert rel_lines == [
        "source\ttarget\trelation_type",
        "prepers\tpreppers\tprzekierowanie",
        "pusty\t\tprzekierowanie",
        "smartfonistka\tsmartfonista\todsyłacz",
        "smartfonistka\tsmarfonistka\twariant",
    ]
    _assert_canonical_headers(output)
    tables = summary["tables"]
    assert isinstance(tables, dict)
    entries = tables["obserwatorium_uw"]["entries.jsonl"]
    assert list(entries) == ["records", "relations"]
    assert entries["records"]["storage"] == "local"
    assert entries["relations"]["storage"] == "local"
    assert summary["stats"] == {
        "per_source": {"obserwatorium_uw": 12},
        "total_records": 12,
        "total_deferred": 1,
        "total_removed": 1,
        "total_raw_deferred": 0,
    }


def test_obserwatorium_uw_rejects_bad_fk(tmp_path: Path) -> None:
    """Raise ValueError on unknown label_id or invalid record_row."""
    native = tmp_path / "words"
    uw_tree = _write_uw_fixture(native)
    (native / "obserwatorium_uw" / "records.tsv").write_text(
        'headword\ttags.label\n"smartfonistka"\t[99]\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Unknown label_id"):
        _run_parse(tmp_path, native, uw_tree)
    (native / "obserwatorium_uw" / "records.tsv").write_text(
        'headword\ttags.label\n"smartfonistka"\t[1]\n', encoding="utf-8"
    )
    (native / "obserwatorium_uw" / "references.tsv").write_text(
        'record_row\ttarget\n99\t"x"\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Invalid record_row 99"):
        _run_parse(tmp_path, native, uw_tree)


def test_sgjp_polimorf_derived_row_families(tmp_path: Path) -> None:
    """Expand derived_row_families and drop exceptions file in 00c."""
    native = tmp_path / "words"
    src = native / "polimorf"
    src.mkdir(parents=True)
    (src / "lexemes.tsv").write_text(
        "lemma\nładny\nkot\nczytać\n", encoding="utf-8"
    )
    (src / "tags_schemas.tsv").write_text(
        "tag_id\ttag\n"
        "1\tadj:sg:nom:m1.m2.m3:pos:aff\n"
        "2\tpraet:sg:m1.m2.m3:imperf\n"
        "3\tsubst:sg:nom:m2\n",
        encoding="utf-8",
    )
    (src / "records.tsv").write_text(
        "form\tlexeme_row\ttag\nładny\t1\t1\nkot\t2\t3\nczytał\t3\t2\n",
        encoding="utf-8",
    )
    (src / "sample_records.tsv").write_text(
        "form\tlexeme_row\ttag\tsources\nczytał\t3\t2\tpolimorf\n",
        encoding="utf-8",
    )
    (src / "derived_rows_exceptions.tsv").write_text(
        "record_row\ttag\n3\tcond:sg:m1.m2.m3:sec:imperf\n",
        encoding="utf-8",
    )
    (src / "sample_derived_rows_exceptions.tsv").write_text(
        "record_row\ttag\n3\tcond:sg:m1.m2.m3:sec:imperf\n",
        encoding="utf-8",
    )
    drf: dict[str, object] = {
        "form_column": "form",
        "tag_column": "tag",
        "rows": 7,
        "families": {
            "negation": {
                "rules": [
                    {
                        "pattern": "(.+):aff",
                        "rows": [{"tag": r"\1:neg", "prefix": "nie"}],
                    }
                ]
            },
            "personal_past": {
                "rules": [
                    {
                        "pattern": (
                            r"praet:(sg|pl):([^:]+):(perf|imperf|imperf\.perf)"
                            r"(?::nagl)?"
                        ),
                        "rows": [
                            {"tag": r"praet:\1:\2:ter:\3"},
                            {"tag": r"cond:\1:\2:ter:\3", "suffix": "by"},
                        ],
                    },
                    {
                        "pattern": (
                            r"praet:(sg):([^:]+):(perf|imperf|imperf\.perf)"
                            r"(?::nagl)?"
                        ),
                        "rows": [
                            {"tag": r"cond:\1:\2:pri:\3", "suffix": "bym"},
                            {"tag": r"cond:\1:\2:sec:\3", "suffix": "byś"},
                        ],
                    },
                    {
                        "pattern": (
                            r"praet:(sg):(m1\.m2\.m3):"
                            r"(perf|imperf|imperf\.perf)(?::agl)?"
                        ),
                        "rows": [
                            {"tag": r"praet:\1:\2:pri:\3", "suffix": "em"},
                            {"tag": r"praet:\1:\2:sec:\3", "suffix": "eś"},
                        ],
                    },
                ]
            },
        },
        "exceptions_file": {
            "path": "polimorf/derived_rows_exceptions.tsv",
            "rows": 1,
            "sample_file": {
                "path": "polimorf/sample_derived_rows_exceptions.tsv",
                "rows": 1,
            },
        },
    }
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "polimorf": {
                "polimorf.tab.gz": {
                    "records": {
                        "path": "polimorf/records.tsv",
                        "rows": 2,
                        "sample_file": {
                            "path": "polimorf/sample_records.tsv",
                            "rows": 1,
                        },
                        "derived_row_families": drf,
                    }
                }
            }
        },
    )
    dst = output / "polimorf"
    assert sorted(p.name for p in dst.iterdir()) == [
        "records.tsv",
        "sample_records.tsv",
    ]
    lines = (dst / "records.tsv").read_text(encoding="utf-8").splitlines()
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert all(", " not in ln for ln in lines)
    expected_total_rows = 9
    assert len(rows) == expected_total_rows
    by_form = {
        f: [r for r in rows if r["form"] == f]
        for f in {r["form"] for r in rows}
    }
    assert len(by_form["ładny"]) == 1
    assert by_form["ładny"][0]["odm.rodzaj"] == "męski"
    assert len(by_form["nieładny"]) == 1
    assert all(
        r["czas.zaprzeczenie"] == "przecząca" for r in by_form["nieładny"]
    )
    assert len(by_form["kot"]) == 1
    assert any(
        r["czas.tryb"] == "oznajmujący" and r["czas_zaim.osoba"] == "trzecia"
        for r in by_form["czytał"]
    )
    assert any(
        r["czas.tryb"] == "przypuszczający" for r in by_form["czytałby"]
    )
    assert all(
        r["czas_zaim.osoba"] == "pierwsza" for r in by_form["czytałbym"]
    )
    assert all(r["czas_zaim.osoba"] == "pierwsza" for r in by_form["czytałem"])
    assert all(r["czas_zaim.osoba"] == "druga" for r in by_form["czytałeś"])
    # Sample resolves exception against full records.tsv too.
    s_lines = (
        (dst / "sample_records.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert "czytałbyś" not in "\n".join(s_lines)
    assert "czytałbym" in "\n".join(s_lines)
    tables = summary["tables"]
    assert isinstance(tables, dict)
    rec_meta = tables["polimorf"]["polimorf.tab.gz"]["records"]
    assert "derived_row_families" not in rec_meta
    assert "exceptions_file" not in rec_meta
    assert summary["stats"] == {
        "per_source": {"polimorf": expected_total_rows},
        "total_records": expected_total_rows,
    }


def test_sgjp_polimorf_1nf_dedup_same_and_non_contiguous_blocks(
    tmp_path: Path,
) -> None:
    """Deduplicate overlapping atomic rows within and across blocks."""
    native = tmp_path / "words"
    src = native / "sgjp"
    src.mkdir(parents=True)
    (src / "lexemes.tsv").write_text("lemma\nauto\nbaba\n", encoding="utf-8")
    (src / "tags_schemas.tsv").write_text(
        "tag_id\ttag\n"
        "1\tsubst:sg:nom.acc:m3\n"
        "2\tsubst:sg:nom.gen.dat.acc.inst.loc.voc:m3\n"
        "3\tsubst:sg:nom:f\n",
        encoding="utf-8",
    )
    # "auto" appears twice in non-contiguous blocks separated by "baba".
    (src / "records.tsv").write_text(
        "form\tlexeme_row\ttag\n"
        "auto\t1\t1\n"
        "auto\t1\t2\n"
        "baba\t2\t3\n"
        "auto\t1\t1\n",
        encoding="utf-8",
    )
    output, summary = _run_parse(
        tmp_path,
        native,
        {"sgjp": {"records": {"path": "sgjp/records.tsv", "rows": 4}}},
    )
    lines = (
        (output / "sgjp" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    # Header + 7 unique cases for "auto" + 1 row for "baba".
    expected_lines = 9
    assert len(lines) == expected_lines
    assert len(lines[1:]) == len(set(lines[1:]))
    assert all(", " not in ln for ln in lines)
    assert summary["stats"] == {
        "per_source": {"sgjp": 8},
        "total_records": 8,
    }


def test_affix_uw_and_relation_contract_helpers() -> None:
    """Verify affix normalization, UW phrase POS, and rel labels."""
    assert normalize_affix_text("-owny") == "owny"
    assert normalize_affix_text("+kroć") == "kroć"
    assert normalize_affix_text("prawo-") == "prawo"
    assert normalize_affix_text("naj-owniejszy") == "naj-owniejszy"
    assert infer_affix_type("+kroć") == "sufiks"
    assert infer_affix_type("-krotny") == "sufiks"
    assert infer_affix_type("pseudo-") == "prefiks"
    for label in (
        "Wyrażenie rzeczownikowe",
        "Zwrot",
        "Wyrażenie określające",
        "Fraza",
    ):
        assert infer_uw_pos(f"Jednostka ciągła, {label}") == "fraza"
    assert infer_uw_pos("Derywat od wyrażenia przyimkowego") == ""
    assert "derywacja" in CANONICAL_RELATION_TYPES
    assert "etymologia" in CANONICAL_RELATION_TYPES
    assert "przykład afiksu" in CANONICAL_RELATION_TYPES


def test_plwordnet_morphological_relations_recovery(tmp_path: Path) -> None:
    """Recover 9 morphological sense relations with clean directions."""
    native = tmp_path / "words"
    src = native / "plwordnet"
    src.mkdir(parents=True)
    (src / "lexical_entries.tsv").write_text(
        "written_form\tpart_of_speech\n"
        "dom\tn\ndomek\tn\npomocnik\tn\npomocniczka\tn\n"
        "kura\tn\nkurczę\tn\nzrobić\tv\nrobić\tv\n",
        encoding="utf-8",
    )
    (src / "senses.tsv").write_text(
        "entry_row\n1\n2\n3\n4\n5\n6\n7\n8\n", encoding="utf-8"
    )
    (src / "relation_types.tsv").write_text(
        "relation\n"
        "derivation\ndiminutive:plwn:56\nfeminine\nyoung\n"
        "simple_aspect_pi\nanto_gradable\n",
        encoding="utf-8",
    )
    (src / "sense_relations.tsv").write_text(
        "sense_row\trelation_row\ttarget_row\n"
        "1\t1\t1\n1\t1\t2\n2\t2\t1\n4\t3\t3\n6\t4\t5\n7\t5\t8\n1\t6\t2\n",
        encoding="utf-8",
    )
    (src / "sample_sense_relations.tsv").write_text(
        "sense_row\trelation_row\ttarget_row\tsources\n2\t2\t1\tplwordnet\n",
        encoding="utf-8",
    )
    output, summary = _run_parse(
        tmp_path,
        native,
        {
            "plwordnet": {
                "wn.xml.gz": {
                    "lexical_entries": {
                        "path": "plwordnet/lexical_entries.tsv",
                        "storage": "local",
                        "rows": 8,
                    }
                }
            }
        },
    )
    rel_lines = (
        (output / "plwordnet" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert rel_lines == [
        "source\ttarget\trelation_type\tsource_pos\ttarget_pos",
        "dom\tdomek\tderywacja nieskierowana\trzeczownik\trzeczownik",
        "dom\tdomek\tzdrobnienie\trzeczownik\trzeczownik",
        "pomocnik\tpomocniczka\tforma żeńska\trzeczownik\trzeczownik",
        "kura\tkurczę\tnazwa istoty młodej\trzeczownik\trzeczownik",
        "zrobić\trobić\tpara aspektowa prosta\tczasownik\tczasownik",
    ]
    srel_lines = (
        (output / "plwordnet" / "sample_relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert srel_lines == [rel_lines[0], rel_lines[2]]
    _assert_canonical_headers(output)
    assert summary["stats"] == {
        "per_source": {"plwordnet": 13},
        "total_records": 13,
    }


def test_kaikki_pl_recovery_tags_gerund_etym_and_reltypes(
    tmp_path: Path,
) -> None:
    """Normalize plWiktionary lexical tags, subtypes, and affixes."""
    native = tmp_path / "words"
    src = native / "kaikki_plwiktionary"
    src.mkdir(parents=True)
    (src / "pos_titles.tsv").write_text(
        'pos_title_id\tpos_title\n1\t"rzeczownik"\n2\t"przymiotnik"\n'
        '3\t"imiesłów"\n4\t"słowotwórczy"\n',
        encoding="utf-8",
    )
    (src / "tags_schemas.tsv").write_text(
        'schema_id\ttags\n1\t["masculine"]\n2\t["neuter"]\n'
        '3\t["relational"]\n4\t["qualitative"]\n5\t["possessive"]\n'
        '6\t["participle"]\n7\t["gerund","neuter","participle"]\n'
        '8\t["morpheme","stem"]\n',
        encoding="utf-8",
    )
    (src / "forms_endings.tsv").write_text(
        'pattern_id\tcut\tendings\n1\t0\t["y"]\n', encoding="utf-8"
    )
    (src / "forms_tags_schemas.tsv").write_text(
        'schema_id\tforms.tags\n1\t[["nominative","plural","depreciative"]]\n',
        encoding="utf-8",
    )
    (src / "related_tags_schemas.tsv").write_text(
        'schema_id\ttags\n1\t["noun","diminutive"]\n'
        '2\t["no-singulative"]\n'
        '3\t["augmentative"]\n4\t["variant"]\n5\t["word-forming"]\n'
        '6\t["cardinal"]\n7\t["ordinal"]\n',
        encoding="utf-8",
    )
    (src / "records_categories.tsv").write_text(
        "record_row\tcategory\n"
        '2\t"Język polski - rzeczowniki odczasownikowe"\n'
        '7\t"Język polski - rzeczowniki odczasownikowe"\n',
        encoding="utf-8",
    )
    (src / "etymology.tsv").write_text(
        'record_row\ttext\n1\t"od rzeczownika kot"\n', encoding="utf-8"
    )
    (src / "records.tsv").write_text(
        "forms.form\tforms.tags\tpos_title\tsenses.glosses\t"
        "senses.id.hash\ttags\tword\n"
        '1\t1\t1\t"g"\t"h1"\t1\t"pan"\n'
        '\t\t1\t"g"\t"h2"\t2\t"skinienie"\n'
        '\t\t2\t"g"\t"h3"\t3\t"szkolny"\n'
        '\t\t2\t"g"\t"h4"\t4\t"dobry"\n'
        '\t\t2\t"g"\t"h5"\t5\t"matczyn"\n'
        '\t\t3\t"g"\t"h6"\t6\t"pisany"\n'
        '\t\t1\t"g"\t"h7"\t7\t"tkanie"\n'
        '\t\t4\t"g"\t"h8"\t8\t"-ksen-"\n',
        encoding="utf-8",
    )
    (src / "related.tsv").write_text(
        "record_row\tword\ttags_id\n"
        '1\t"panek"\t1\n1\t"bucięta"\t2\n1\t"panisko"\t3\n'
        '1\t"panw"\t4\n1\t"-fil"\t5\n1\t"jeden"\t6\n1\t"pierwszy"\t7\n',
        encoding="utf-8",
    )
    output, _ = _run_parse(
        tmp_path,
        native,
        {
            "kaikki_plwiktionary": {
                "pl.jsonl.gz": {
                    "records": {
                        "path": "kaikki_plwiktionary/records.tsv",
                        "rows": 8,
                        "related_table": {
                            "path": "kaikki_plwiktionary/related.tsv",
                            "rows": 7,
                        },
                    }
                }
            }
        },
    )
    recs = (
        (output / "kaikki_plwiktionary" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert DIVIDER_COLUMN not in recs[0]
    assert any("forma deprecjatywna" in ln for ln in recs)
    assert all("od rzeczownika kot" not in ln for ln in recs)
    assert all("relational" not in ln for ln in recs)
    assert any(
        "\tskinienie\tczasownik\trzeczownik odsłowny\t" in ln for ln in recs
    )
    assert any("\tszkolny\tprzymiotnik\trelacyjny\t" in ln for ln in recs)
    assert any("\tdobry\tprzymiotnik\tjakościowy\t" in ln for ln in recs)
    assert any("\tmatczyn\tprzymiotnik\tdzierżawczy\t" in ln for ln in recs)
    assert any("\tpisany\tczasownik\timiesłów\t" in ln for ln in recs)
    assert any(
        "\ttkanie\tczasownik\trzeczownik odsłowny\t" in ln for ln in recs
    )
    assert any(
        "\tpanek\trzeczownik\t" in ln and "zdrobnienie" in ln for ln in recs
    )
    assert any("bucięta" in ln and "plurale tantum" in ln for ln in recs)
    assert any("panisko" in ln and "zgrubienie" in ln for ln in recs)
    assert any("panw" in ln and "wariant" in ln for ln in recs)
    assert any("jeden" in ln and "\tgłówny\t" in ln for ln in recs)
    assert any("pierwszy" in ln and "\tporządkowy\t" in ln for ln in recs)
    affs = (
        (output / "kaikki_plwiktionary" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert affs == [
        "affix\taffix_type",
        "fil\tsufiks",
    ]
    def_aff = (
        (output / "deferred" / "kaikki_plwiktionary" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert any(
        "ksen\tksen\t\ttemat" in ln and "unknown_affix_type" in ln
        for ln in def_aff
    )
    rels = (
        (output / "kaikki_plwiktionary" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert rels == [
        "source\ttarget\trelation_type",
        "pan\tpanek\tzdrobnienie",
        "pan\tbucięta\tpokrewne",
        "pan\tpanisko\tzgrubienie",
        "pan\tpanw\twariant",
        "pan\tjeden\tpokrewne",
        "pan\tpierwszy\tpokrewne",
    ]
    _assert_canonical_headers(output)


def test_kaikki_en_recovery_aspect_depr_pt_and_relations(
    tmp_path: Path,
) -> None:
    """Normalize morph categories, etym templates, and relations."""
    native = tmp_path / "words"
    src = native / "kaikki_enwiktionary"
    src.mkdir(parents=True)
    (src / "records_head_name_exceptions.tsv").write_text(
        "record_row\thead_templates.name\n", encoding="utf-8"
    )
    (src / "records_tags_schemas.tsv").write_text(
        "schema_id\tsenses.tags\n1\t[]\n", encoding="utf-8"
    )
    (src / "records_categories.tsv").write_text(
        "record_row\tcategory\n"
        '1\t"Polish pluralia tantum"\n'
        '1\t"Polish terms prefixed with od-"\n'
        '1\t"Polish deverbals"\n'
        '2\t"Polish diminutives of female given names"\n'
        '2\t"Polish back-formations"\n',
        encoding="utf-8",
    )
    (src / "etymology_templates.tsv").write_text(
        'record_row\tname\n1\t"deverbal"\n3\t"intnat"\n', encoding="utf-8"
    )
    (src / "etymology_links.tsv").write_text(
        'record_row\tdisplay\tlang\n1\t"brać"\t"Polish"\n'
        '1\t"*bьrati"\t"sla-pro"\n',
        encoding="utf-8",
    )
    (src / "etymology_nodes.tsv").write_text(
        "record_row\trelation\tlang\tterm\n"
        '1\t"der"\t"sla-pro"\t"*bьrati"\n'
        '1\t"bor"\t"de"\t"A"\n'
        '1\t"inh"\t"sla-pro"\t"B"\n'
        '1\t"lbor"\t"la"\t"C"\n'
        '1\t"ubor"\t"en"\t"D"\n'
        '1\t"calque"\t"fr"\t"E"\n',
        encoding="utf-8",
    )
    (src / "records.tsv").write_text(
        "head_templates.args.1\tpos\tsenses.tags\tsenses.id.hash\tword\n"
        '"nv-p"\t"noun"\t1\t"r1"\t"odbierki"\n'
        '"f"\t"name"\t1\t"r2"\t"Aguś"\n'
        '"pl"\t"prefix"\t1\t"r3"\t"indo-"\n',
        encoding="utf-8",
    )
    (src / "inflected_forms_tags_schemas.tsv").write_text(
        "schema_id\tsenses.tags\n"
        '1\t["derogatory","nominative","plural"]\n'
        '2\t["future","first-person","singular"]\n'
        '3\t["future","present","first-person","singular"]\n'
        '4\t["present","third-person","singular"]\n',
        encoding="utf-8",
    )
    (src / "inflected_forms_alternatives.tsv").write_text(
        "inflected_row\tform\n", encoding="utf-8"
    )
    (src / "inflected_forms_head_args2_exceptions.tsv").write_text(
        "inflected_row\thead_templates.args.2\n", encoding="utf-8"
    )
    (src / "inflected_forms_categories.tsv").write_text(
        'inflected_row\tcategory\n1\t"Polish pluralia tantum"\n'
        '5\t"Polish singularia tantum"\n',
        encoding="utf-8",
    )
    (src / "inflected_forms.tsv").write_text(
        "word\tpos\tsenses.form_of.word\tsenses.tags\tsenses.id.hash\n"
        '"pany"\t"noun"\t"pan"\t1\t"h1"\n'
        '"będę"\t"verb"\t"być"\t2\t"h2"\n'
        '"zrobię"\t"verb"\t"zrobić"\t2\t"h3"\n'
        '"pochodzę"\t"verb"\t"pochodzić"\t3\t"h4"\n'
        '"robi"\t"verb"\t"robić"\t4\t"h5"\n',
        encoding="utf-8",
    )
    output, _ = _run_parse(
        tmp_path,
        native,
        {
            "kaikki_enwiktionary": {
                "records": {
                    "path": "kaikki_enwiktionary/records.tsv",
                    "rows": 3,
                },
                "inflected_forms": {
                    "path": "kaikki_enwiktionary/inflected_forms.tsv",
                    "rows": 5,
                },
            }
        },
    )
    recs = (
        (output / "kaikki_enwiktionary" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert recs[0].endswith(f"{DIVIDER_COLUMN}\tsenses.tags")
    assert all(", " not in ln.split(f"\t{DIVIDER_VALUE}")[0] for ln in recs)
    odbierki = [ln for ln in recs if "\todbierki\trzeczownik\t" in ln]
    assert len(odbierki) == 1
    assert "niemęskoosobowy" in odbierki[0]
    assert all(
        "plurale tantum" in ln and "derywat odczasownikowy" in ln
        for ln in odbierki
    )
    agus = [ln for ln in recs if "\tAguś\trzeczownik\t" in ln]
    expected_agus = 2
    assert len(agus) == expected_agus
    assert any("zdrobnienie" in ln for ln in agus)
    assert any("derywacja wsteczna" in ln for ln in agus)
    assert any(
        "pany\tpan\trzeczownik\tforma deprecjatywna\t" in ln
        and "plurale tantum" in ln
        for ln in recs
    )
    assert any(
        "będę\tbyć\tczasownik\tczas przyszły być\t" in ln
        and "niedokonany" in ln
        for ln in recs
    )
    assert any(
        "zrobię\tzrobić\tczasownik\tczas nieprzeszły\t" in ln
        and "dokonany" in ln
        for ln in recs
    )
    assert any(
        "pochodzę\tpochodzić\tczasownik\tczas nieprzeszły\t" in ln
        and "dokonany" not in ln
        and "niedokonany" not in ln
        for ln in recs
    )
    assert any(
        "robi\trobić\tczasownik\tczas nieprzeszły\t" in ln
        and "niedokonany" in ln
        and "singulare tantum" not in ln
        for ln in recs
    )
    affs = (
        (output / "kaikki_enwiktionary" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert affs == [
        f"affix\taffix_type\tslowotw.typ\t{DIVIDER_COLUMN}\tsenses.tags",
        f"indo\tprefiks\tinternacjonalizm\t{DIVIDER_VALUE}\t",
    ]
    rels = (
        (output / "kaikki_enwiktionary" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert rels == [
        "source\ttarget\trelation_type",
        "odbierki\tB\tetymologia: wyraz rodzimy",
        "odbierki\tbrać\tetymologia",
        "od\todbierki\tprzykład afiksu",
    ]
    _assert_canonical_headers(output)
    (src / "etymology_templates.tsv").write_text(
        'record_row\tname\n1\t"unknown_tmpl"\n', encoding="utf-8"
    )
    en_tree: dict[str, object] = {
        "kaikki_enwiktionary": {
            "records": {
                "path": "kaikki_enwiktionary/records.tsv",
                "rows": 3,
            },
            "inflected_forms": {
                "path": "kaikki_enwiktionary/inflected_forms.tsv",
                "rows": 5,
            },
        }
    }
    with pytest.raises(ValueError, match="Unknown enWiktionary etymology"):
        _run_parse(tmp_path / "bad_tmpl", native, en_tree)
    (src / "etymology_templates.tsv").write_text(
        'record_row\tname\n1\t"deverbal"\n3\t"intnat"\n', encoding="utf-8"
    )
    (src / "etymology_nodes.tsv").write_text(
        'record_row\trelation\tlang\tterm\n1\t"bogus"\t"la"\t"X"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Unknown enWiktionary etymology"):
        _run_parse(tmp_path / "bad_rel", native, en_tree)


def test_wiktionary_suffixes_dual_infl_and_variants(tmp_path: Path) -> None:
    """Expand dual suffix_form rows, infl specs, and variant edges."""
    native = tmp_path / "words"
    src = native / "wiktionary_suffixes"
    src.mkdir(parents=True)
    (src / "records.tsv").write_text(
        "suffix\tkind\tmeaning_en\tsource_languages\texamples\n"
        "ce\tsuffix,suffix_form\t"
        "forms neuter nouns; infl of -ca deprecative nom p; "
        "infl of -ka dat//loc s\t\t\n"
        "en\tsuffix,suffix_form\tinfl of -ny short form\t\t\n"
        "ewicz\tsuffix\talternative form of -owicz, forms surnames\t"
        "sla-pro\t\n",
        encoding="utf-8",
    )
    output, _ = _run_parse(
        tmp_path,
        native,
        {
            "wiktionary_suffixes": {
                "suffixes.tsv": {
                    "records": {
                        "path": "wiktionary_suffixes/records.tsv",
                        "rows": 3,
                    }
                }
            }
        },
    )
    aff = (
        (output / "wiktionary_suffixes" / "affixes.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert any(
        "ce\tca\tsufiks\trzeczownik\tforma deprecjatywna\tmnoga\tmianownik"
        in ln
        for ln in aff
    )
    assert any("ce\tka\tsufiks\t\t\tpojedyncza\tcelownik" in ln for ln in aff)
    assert any(
        "ce\tka\tsufiks\t\t\tpojedyncza\tmiejscownik" in ln for ln in aff
    )
    assert all(", " not in ln for ln in aff)
    assert any("en\tny\tsufiks\t\tforma orzecznikowa" in ln for ln in aff)
    assert any("\tewicz\tsufiks\trzeczownik" in ln for ln in aff)
    assert all("sla-pro" not in ln for ln in aff)
    rels = (
        (output / "wiktionary_suffixes" / "relations.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert rels == [
        "source\ttarget\trelation_type",
        "ewicz\towicz\twariant",
    ]
    _assert_canonical_headers(output)
