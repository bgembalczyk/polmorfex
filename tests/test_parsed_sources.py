"""Tests for the Stage 00c source exports."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

import pyarrow.parquet as pq

from polmorfex.core.io import dump_yaml, sample_path_of, thinning_hash
from polmorfex.core.io.sampled_line_writer import LineSampler
from polmorfex.core.types import Inflection
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import ADAPTERS, Normalized
from polmorfex.pipeline.parsed_parquet import (
    PARQUET_FILENAME,
    PROVENANCE,
    Written,
)
from polmorfex.pipeline.parsed_parquet import written as written_module
from polmorfex.pipeline.parsed_sources import (
    COPIED_SOURCES,
    ParsedSources,
    ParsedSourcesOptions,
)
from polmorfex.pipeline.parsed_sources import (
    parsed_sources as parsed_sources_module,
)
from polmorfex.pipeline.parsed_sources.constants import COLUMNS
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.readers import Entry
from tests.helpers import load_yaml_mapping, read_entries

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_entry_export_round_trips_source_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tabs, quotes, line breaks and grouped lemmas stay lossless."""
    entry = Entry(
        'słowo\n"\\',
        "lemat",
        "subst",
        qualifiers="a\tb",
        token=True,
        links=(("kot", "kotek", "family"),),
        inflection=Inflection(("lemat", "inny"), 2, "subst"),
    )
    row = "\t".join(entry.encode("sgjp"))
    assert "\n" not in row

    origin = Row(
        {
            "source_file": "words.tsv",
            "source_table": "records",
            "source_row": "1",
            "source_field": "form",
        }
    )
    other = Entry("drugi", homonym="2")
    path = tmp_path / PARQUET_FILENAME
    monkeypatch.setattr(written_module, "ROW_GROUP_SIZE", 1)
    records = [
        Normalized(entry, origin),
        Normalized(other, origin),
    ]
    written = Written.write_parquet(path, "sgjp", records)
    assert written.rows == len(records)
    assert not list(tmp_path.glob("*.full"))
    assert read_entries(path) == [entry, other]


def test_normalization_keeps_source_record_provenance(tmp_path: Path) -> None:
    """Both entries from one derivation identify the original fields."""
    native = tmp_path / "words"
    source = native / "morphynet"
    source.mkdir(parents=True)
    columns = [
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
        "dataset",
    ]
    (source / "records.tsv").write_text(
        "\t".join(columns) + "\nkot\tkotek\tN\tN\tek\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )
    table = {
        "records": {
            "path": "morphynet/records.tsv",
            "columns": columns,
            "json_columns": [],
        }
    }
    output = tmp_path / "normalized"
    path = output / "morphynet" / PARQUET_FILENAME
    path.parent.mkdir(parents=True)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    raw_source = RawSource(native, "morphynet", {"words.tsv": table})
    with ExitStack() as stack:
        sampler = LineSampler(
            stack,
            sample_path_of(path).with_suffix(".tsv"),
            (*COLUMNS, *PROVENANCE),
            lambda line: thinning_hash(line.split("\t", 1)[0]),
        )
        sampler.write_header()
        items = Normalized.normalize_words(
            "morphynet", Row.read(raw_source.extract_words(scratch))
        )
        written = Written.write_parquet(
            path,
            "morphynet",
            sampler.sample_items(
                items,
                word_of=lambda item: item.entry.sample_key(),
                line_of=lambda item: item.sample_line("morphynet"),
            ),
        )
    sampler.keep_columns(written.columns)
    sample_summary = sampler.sample_summary(output)
    rows = pq.read_table(path).to_pylist()
    assert [row["source_field"] for row in rows] == [
        "source_word",
        "target_word",
    ]
    assert {row["source_table"] for row in rows} == {"records"}
    assert "source_row" not in rows[0]
    assert "source_file" not in rows[0]
    assert [row["form"] for row in rows] == ["kot", "kotek"]
    # Only the columns with a value are in the table and its sample.
    kept = list(written.columns)
    assert pq.read_schema(path).names == kept
    assert {"form", "token", "form_key", "sources"} <= set(kept)
    assert {"affix", "pos", "links"} <= set(kept)
    assert not {"name_type", "inflection", "homonym"} & set(kept)
    sample = path.with_name("sample_entries.tsv")
    header = sample.read_text(encoding="utf-8").split("\n", 1)[0]
    assert header.split("\t") == kept
    assert sample_summary is not None
    assert sample_summary["columns"] == kept


def test_parse_copies_only_configured_00b_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Copy only ``COPIED_SOURCES`` verbatim, without ``deferred``."""
    native = tmp_path / "words"
    (native / "ccpl").mkdir(parents=True)
    (native / "wiktionary_prefixes").mkdir(parents=True)
    (native / "deferred" / "ccpl").mkdir(parents=True)
    ccpl_data = "orth\tlex.base\nno\tno\n"
    sample_data = "orth\tlex.base\nno\tno\n"
    (native / "ccpl" / "records.tsv").write_text(ccpl_data, encoding="utf-8")
    (native / "ccpl" / "sample_records.tsv").write_text(
        sample_data, encoding="utf-8"
    )
    (native / "deferred" / "ccpl" / "records.tsv").write_text(
        "orth\nignored\n", encoding="utf-8"
    )
    (native / "wiktionary_prefixes" / "records.tsv").write_text(
        "prefix\nnie\n", encoding="utf-8"
    )
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "ccpl": {
                        "records": {
                            "path": "ccpl/records.tsv",
                            "rows": 1,
                            "sample_file": {
                                "path": "ccpl/sample_records.tsv",
                                "rows": 1,
                            },
                            "deferred_file": {
                                "path": "deferred/ccpl/records.tsv",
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
        parsed_sources_module, "COPIED_SOURCES", frozenset({"ccpl"})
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
    assert result.sources == 1
    assert result.records == 1
    assert (output / "ccpl" / "records.tsv").read_text(
        encoding="utf-8"
    ) == ccpl_data
    assert (output / "ccpl" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ) == sample_data
    assert not (output / "deferred").exists()
    assert not (output / "wiktionary_prefixes").exists()
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    assert list(summary["tables"]) == ["ccpl"]
    assert "deferred_file" not in summary["tables"]["ccpl"]["records"]
    assert summary["stats"] == {
        "per_source": {"ccpl": 1},
        "total_records": 1,
    }


def test_parse_copies_only_selected_tables_for_kaikki(tmp_path: Path) -> None:
    """Copy only listed files and skip deferred and empty dicts."""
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
    tmp_path: Path,
) -> None:
    """Keep allowed nested files when their parent file is omitted."""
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


def test_parse_drops_configured_columns_when_copying(tmp_path: Path) -> None:
    """Drop configured columns from copied TSV tables and samples."""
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


def test_every_extractor_has_a_native_normalization_adapter() -> None:
    """No registered source can accidentally bypass Stage 00b."""
    assert ADAPTERS.keys() == SOURCE_READERS.keys()


def test_a_column_without_values_is_not_written(tmp_path: Path) -> None:
    """Optional columns with only empty cells are not written."""
    origin = Row({"source_table": "records", "source_field": "form"})
    records = [
        Normalized(Entry("kot", "kot", token=True), origin),
        Normalized(Entry("pies", "pies", token=True), origin),
    ]
    path = tmp_path / PARQUET_FILENAME
    written = Written.write_parquet(path, "x", records)
    assert written.columns == (
        "form",
        "lemma",
        "token",
        "form_key",
        "lemma_key",
        "sources",
        "source_table",
        "source_field",
    )
    assert pq.read_schema(path).names == list(written.columns)
    assert read_entries(path) == [
        Entry("kot", "kot", token=True),
        Entry("pies", "pies", token=True),
    ]


def test_required_columns_stay_when_they_are_empty(tmp_path: Path) -> None:
    """A source with no form still has the six columns."""
    origin = Row({"source_table": "records", "source_field": "form"})
    path = tmp_path / PARQUET_FILENAME
    written = Written.write_parquet(path, "x", [Normalized(Entry(""), origin)])
    assert written.columns == (
        "form",
        "token",
        "form_key",
        "sources",
        "source_table",
        "source_field",
    )


def test_a_column_with_one_value_is_kept(tmp_path: Path) -> None:
    """One row of a source is enough to have the column."""
    origin = Row({"source_table": "records", "source_field": "form"})
    path = tmp_path / PARQUET_FILENAME
    records = [
        Normalized(Entry("a"), origin),
        Normalized(
            Entry(
                "b",
                inflection=Inflection(("b",), 1, "x"),
                links=(("b", "c", "r"),),
            ),
            origin,
        ),
    ]
    written = Written.write_parquet(path, "x", records)
    assert {"inflection", "links"} <= set(written.columns)
    assert read_entries(path) == [
        Entry("a"),
        Entry(
            "b",
            inflection=Inflection(("b",), 1, "x"),
            links=(("b", "c", "r"),),
        ),
    ]
