"""Tests for the Stage 00c source exports."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.parsed_sources import (
    COPIED_SOURCES,
    ParsedSources,
    ParsedSourcesOptions,
)
from polmorfex.pipeline.parsed_sources import (
    parsed_sources as parsed_sources_module,
)
from tests.helpers import load_yaml_mapping

if TYPE_CHECKING:
    from pathlib import Path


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
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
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
                }
            }
        ),
        encoding="utf-8",
    )
    assert (
        frozenset(
            {
                "ccpl",
                "morphynet",
                "nkjp1m",
                "polimorf",
                "polish_wfn",
                "sgjp",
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
    output = tmp_path / "normalized"
    result = ParsedSources.parse(
        ParsedSourcesOptions(
            sources_dir=tmp_path / "sources",
            source_words_dir=native,
            output_dir=output,
            workers=1,
        )
    )
    assert result.sources == 1
    assert result.records == 1
    assert (output / "morphynet" / "records.tsv").read_text(
        encoding="utf-8"
    ) == row_data
    assert (output / "morphynet" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == sample_data
    assert not (output / "deferred").exists()
    assert not (output / "wiktionary_prefixes").exists()
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    assert list(summary["tables"]) == ["morphynet"]
    assert "deferred_file" not in summary["tables"]["morphynet"]["records"]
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
        (src / name).write_text(f"{name}\n", encoding="utf-8")
    (native / "deferred" / "kaikki_enwiktionary").mkdir(parents=True)
    (
        native / "deferred" / "kaikki_enwiktionary" / "etymology_links.tsv"
    ).write_text("deferred\n", encoding="utf-8")
    record_rows = 5
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "kaikki_enwiktionary": {
                        "enwiktionary-pl.jsonl.gz": {
                            "records": {
                                "path": "kaikki_enwiktionary/records.tsv",
                                "rows": record_rows,
                                "sample_file": {
                                    "path": (
                                        "kaikki_enwiktionary/"
                                        "sample_records.tsv"
                                    ),
                                    "rows": record_rows,
                                },
                                "companion_tables": {
                                    "records_categories": {
                                        "path": (
                                            "kaikki_enwiktionary/"
                                            "records_categories.tsv"
                                        ),
                                        "rows": 2,
                                        "sample_file": {
                                            "path": (
                                                "kaikki_enwiktionary/"
                                                "sample_records_categories.tsv"
                                            ),
                                            "rows": 2,
                                        },
                                    }
                                },
                                "etymology_nodes_file": {
                                    "path": (
                                        "kaikki_enwiktionary/"
                                        "etymology_nodes.tsv"
                                    ),
                                    "rows": 1,
                                    "sample_file": {
                                        "path": (
                                            "kaikki_enwiktionary/"
                                            "sample_etymology_nodes.tsv"
                                        ),
                                        "rows": 1,
                                    },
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
                                                "sample_records_"
                                                "head_name_exceptions.tsv"
                                            ),
                                            "rows": 1,
                                        },
                                    }
                                },
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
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
    dst = output / "kaikki_enwiktionary"
    assert sorted(p.name for p in dst.iterdir()) == [
        "records.tsv",
        "records_head_name_exceptions.tsv",
        "sample_records.tsv",
        "sample_records_head_name_exceptions.tsv",
    ]
    assert not (output / "deferred").exists()
    assert result.records == record_rows
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    rec = summary["tables"]["kaikki_enwiktionary"]["enwiktionary-pl.jsonl.gz"][
        "records"
    ]
    assert "companion_tables" not in rec
    assert "etymology_nodes_file" not in rec
    assert "deferred_etymology_links_file" not in rec
    assert "exceptions_file" in rec["derived_head_name"]
    assert summary["stats"] == {
        "per_source": {"kaikki_enwiktionary": record_rows},
        "total_records": record_rows,
    }


def test_parse_copies_selected_child_under_skipped_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep allowed nested files when their parent file is omitted."""
    monkeypatch.setattr(parsed_sources_module, "TABLE_DIVIDERS", {})
    native = tmp_path / "words"
    src = native / "plwordnet"
    src.mkdir(parents=True)
    for name in (
        "lexical_entries.tsv",
        "sample_lexical_entries.tsv",
        "synsets.tsv",
        "sample_synsets.tsv",
        "synset_pos_exceptions.tsv",
        "sample_synset_pos_exceptions.tsv",
    ):
        (src / name).write_text(f"{name}\n", encoding="utf-8")
    entry_rows = 3
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "plwordnet": {
                        "wn.xml.gz": {
                            "lexical_entries": {
                                "path": "plwordnet/lexical_entries.tsv",
                                "rows": entry_rows,
                                "sample_file": {
                                    "path": (
                                        "plwordnet/sample_lexical_entries.tsv"
                                    ),
                                    "rows": entry_rows,
                                },
                            },
                            "synsets": {
                                "path": "plwordnet/synsets.tsv",
                                "rows": 2,
                                "sample_file": {
                                    "path": "plwordnet/sample_synsets.tsv",
                                    "rows": 2,
                                },
                                "plwordnet_synsets": {
                                    "pos_exceptions_file": {
                                        "path": (
                                            "plwordnet/"
                                            "synset_pos_exceptions.tsv"
                                        ),
                                        "rows": 1,
                                        "sample_file": {
                                            "path": (
                                                "plwordnet/sample_"
                                                "synset_pos_exceptions.tsv"
                                            ),
                                            "rows": 1,
                                        },
                                    }
                                },
                            },
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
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
    dst = output / "plwordnet"
    assert sorted(p.name for p in dst.iterdir()) == [
        "lexical_entries.tsv",
        "sample_lexical_entries.tsv",
        "sample_synset_pos_exceptions.tsv",
        "synset_pos_exceptions.tsv",
    ]
    assert result.records == entry_rows
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    synsets = summary["tables"]["plwordnet"]["wn.xml.gz"]["synsets"]
    assert "path" not in synsets
    assert "sample_file" not in synsets
    assert "pos_exceptions_file" in synsets["plwordnet_synsets"]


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
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "kaikki_plwiktionary": {
                        "pl.jsonl.gz": {
                            "records": {
                                "path": "kaikki_plwiktionary/records.tsv",
                                "rows": 1,
                                "bytes": 46,
                                "columns": [
                                    "forms.form",
                                    "senses.glosses",
                                    "word",
                                ],
                                "json_columns": ["senses.glosses", "word"],
                                "sample_file": {
                                    "path": (
                                        "kaikki_plwiktionary/"
                                        "sample_records.tsv"
                                    ),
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
                }
            }
        ),
        encoding="utf-8",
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
    assert (output / "kaikki_plwiktionary" / "records.tsv").read_text(
        encoding="utf-8"
    ) == 'forms.form\tword\n1\t"kot"\n'
    assert (output / "kaikki_plwiktionary" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == 'forms.form\tword\tsources\n1\t"kot"\tkaikki_plwiktionary\n'
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    rec = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert rec["columns"] == ["forms.form", "word"]
    assert rec["json_columns"] == ["word"]
    assert rec["sample_file"]["columns"] == ["forms.form", "word", "sources"]
    assert (
        rec["bytes"]
        == (output / "kaikki_plwiktionary" / "records.tsv").stat().st_size
    )
    assert (
        rec["sample_file"]["bytes"]
        == (output / "kaikki_plwiktionary" / "sample_records.tsv")
        .stat()
        .st_size
    )


def test_parse_inserts_divider_column_for_ccpl(tmp_path: Path) -> None:
    """Insert ``DIVIDER`` between ``lex.ctag`` and ``ns`` in ccpl."""
    native = tmp_path / "words"
    src = native / "ccpl"
    src.mkdir(parents=True)
    raw = (
        "orth\tlex.base\tlex.ctag\tns\tdataset\n"
        '"no"\t"no"\t"qub"\tfalse\tccpl\n'
    )
    (src / "records.tsv").write_text(raw, encoding="utf-8")
    (src / "sample_records.tsv").write_text(raw, encoding="utf-8")
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "ccpl": {
                        "ccpl": {
                            "records": {
                                "path": "ccpl/records.tsv",
                                "rows": 1,
                                "bytes": len(raw),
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
                                    "rows": 1,
                                    "bytes": len(raw),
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
                    }
                }
            }
        ),
        encoding="utf-8",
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
    expected = (
        "orth\tlex.base\tlex.ctag\tDIVIDER\tns\tdataset\n"
        '"no"\t"no"\t"qub"\t<-- TO BE NORMALIZED | RAW -->\tfalse\tccpl\n'
    )
    expected_cols = [
        "orth",
        "lex.base",
        "lex.ctag",
        "DIVIDER",
        "ns",
        "dataset",
    ]
    assert (output / "ccpl" / "records.tsv").read_text(
        encoding="utf-8"
    ) == expected
    assert (output / "ccpl" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == expected
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    rec = summary["tables"]["ccpl"]["ccpl"]["records"]
    assert rec["columns"] == expected_cols
    assert rec["json_columns"] == ["orth"]
    assert rec["sample_file"]["columns"] == expected_cols
    assert rec["bytes"] == (output / "ccpl" / "records.tsv").stat().st_size
    assert (
        rec["sample_file"]["bytes"]
        == (output / "ccpl" / "sample_records.tsv").stat().st_size
    )


def test_parse_reorders_columns_around_divider(tmp_path: Path) -> None:
    """Reorder columns before ``DIVIDER`` and keep remaining order."""
    native = tmp_path / "words"
    src = native / "unisegments_metamorphosis"
    src.mkdir(parents=True)
    raw = (
        "form\tlemma\tupos\tsegmentation\tgender\taspect\tcase\tdegree\tnumber\n"
        "kota\tkot\tNOUN\tkot-a\tMasc\t\tGen\t\tSing\n"
    )
    (src / "records.tsv").write_text(raw, encoding="utf-8")
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "unisegments_metamorphosis": {
                        "records": {
                            "path": "unisegments_metamorphosis/records.tsv",
                            "rows": 1,
                            "bytes": len(raw),
                            "columns": [
                                "form",
                                "lemma",
                                "upos",
                                "segmentation",
                                "gender",
                                "aspect",
                                "case",
                                "degree",
                                "number",
                            ],
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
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
    expected = (
        "form\tlemma\tupos\tgender\taspect\tcase\tdegree\tnumber\t"
        "DIVIDER\tsegmentation\n"
        "kota\tkot\tNOUN\tMasc\t\tGen\t\tSing\t"
        "<-- TO BE NORMALIZED | RAW -->\tkot-a\n"
    )
    assert (output / "unisegments_metamorphosis" / "records.tsv").read_text(
        encoding="utf-8"
    ) == expected
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    rec = summary["tables"]["unisegments_metamorphosis"]["records"]
    assert rec["columns"] == [
        "form",
        "lemma",
        "upos",
        "gender",
        "aspect",
        "case",
        "degree",
        "number",
        "DIVIDER",
        "segmentation",
    ]


def test_parse_divider_rejects_missing_column(tmp_path: Path) -> None:
    """Fail if a table with ``DIVIDER`` misses a configured column."""
    native = tmp_path / "words"
    src = native / "ccpl"
    src.mkdir(parents=True)
    (src / "records.tsv").write_text(
        "orth\tlex.base\tns\nno\tno\tfalse\n", encoding="utf-8"
    )
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "ccpl": {
                        "records": {
                            "path": "ccpl/records.tsv",
                            "rows": 1,
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"lex\.ctag"):
        ParsedSources.parse(
            ParsedSourcesOptions(
                sources_dir=tmp_path / "sources",
                source_words_dir=native,
                output_dir=tmp_path / "normalized",
                workers=1,
            )
        )
