"""Tests for the Stage 00d merged_sources stage."""

from contextlib import ExitStack
from typing import TYPE_CHECKING, Any, cast

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.paths import MERGED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.pipeline.merged_sources import (
    MergedSources,
    MergedSourcesOptions,
)
from polmorfex.pipeline.merged_sources.merged_sources import _MergedTsvWriter
from polmorfex.pipeline.parsed_sources import DIVIDER_COLUMN, DIVIDER_VALUE
from tests.helpers import write_manifest

if TYPE_CHECKING:
    from pathlib import Path


def _write_tsv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["\t".join(header), *("\t".join(row) for row in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _read_tsv(path: Path) -> tuple[list[str], list[list[str]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return lines[0].split("\t"), [line.split("\t") for line in lines[1:]]


def _write_sources(
    root: Path, public_ids: set[str], all_ids: set[str]
) -> Path:
    sources_dir = root / "sources"
    for source_id in sorted(all_ids):
        directory = sources_dir / "lexical" / source_id
        license_spdx = (
            "CC-BY-4.0" if source_id in public_ids else "LicenseRef-Closed"
        )
        write_manifest(directory, ["dummy.tsv"], "git")
        manifest = directory / "SOURCE.yaml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8")
            + f"license:\n  spdx: {license_spdx}\n",
            encoding="utf-8",
        )
    return sources_dir


def _build_00c_fixture(
    tmp_path: Path,
) -> tuple[Path, Path, Path]:
    sources_dir = _write_sources(
        tmp_path,
        public_ids={"kaikki_enwiktionary", "morphynet"},
        all_ids={"kaikki_enwiktionary", "morphynet", "polish_wfn", "sgjp"},
    )
    in_dir = tmp_path / "00c"
    out_dir = tmp_path / "00d"

    _write_tsv(
        in_dir / "kaikki_enwiktionary" / "records.tsv",
        ["form", "lemma", "pos", DIVIDER_COLUMN, "senses.tags"],
        [
            ["domu", "dom", "rzeczownik", DIVIDER_VALUE, "rare"],
            ["", "kot", "rzeczownik", DIVIDER_VALUE, ""],
        ],
    )
    _write_tsv(
        in_dir / "kaikki_enwiktionary" / "affixes.tsv",
        ["form", "affix", "affix_type", DIVIDER_COLUMN, "senses.tags"],
        [["", "nie", "prefiks", DIVIDER_VALUE, "colloquial"]],
    )
    _write_tsv(
        in_dir / "morphynet" / "records.tsv",
        ["lemma", "pos"],
        [["pisać", "czasownik"]],
    )
    _write_tsv(
        in_dir / "morphynet" / "relations.tsv",
        [
            "source",
            "target",
            "relation_type",
            "source_pos",
            "target_pos",
            "affix",
        ],
        [
            [
                "pisać",
                "pisanie",
                "derywacja sufiksalna",
                "czasownik",
                "rzeczownik",
                "nie",
            ]
        ],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "records.tsv",
        ["lemma"],
        [["tajnesłowo"]],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "affixes.tsv",
        ["affix", "affix_type"],
        [["krotny", "sufiks"]],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "relations.tsv",
        ["source", "target", "relation_type"],
        [["tajnebaza", "tajnesłowo", "derywacja"]],
    )
    summary: dict[str, Any] = {
        "stage": "00c_normalized_sources",
        "tables": {
            "kaikki_enwiktionary": {
                "enwiktionary-pl.jsonl.gz": {
                    "records": {"path": "kaikki_enwiktionary/records.tsv"},
                    "affixes": {"path": "kaikki_enwiktionary/affixes.tsv"},
                }
            },
            "morphynet": {
                "pol.derivational.v1.tsv": {
                    "records": {"path": "morphynet/records.tsv"},
                    "relations": {"path": "morphynet/relations.tsv"},
                }
            },
            "polish_wfn": {
                "polish-wfn-0.5.zip": {
                    "records": {"path": "polish_wfn/records.tsv"},
                    "affixes": {"path": "polish_wfn/affixes.tsv"},
                    "relations": {"path": "polish_wfn/relations.tsv"},
                }
            },
        },
        "stats": {"total_records": 7},
    }
    in_dir.mkdir(parents=True, exist_ok=True)
    (in_dir / SUMMARY_FILENAME).write_text(
        dump_yaml(summary), encoding="utf-8"
    )
    return sources_dir, in_dir, out_dir


def test_merge_combines_types_divider_and_license_isolation(
    tmp_path: Path,
) -> None:
    """Merge 3 types, emit DIVIDER only with RAW, isolate samples."""
    sources_dir, in_dir, out_dir = _build_00c_fixture(tmp_path)

    result = MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_dir,
        )
    )

    assert (result.tables, result.sources, result.records) == (3, 3, 8)

    rec_hdr, rec_rows = _read_tsv(out_dir / "records.tsv")
    assert rec_hdr == [
        "dataset",
        "form",
        "lemma",
        "pos",
        DIVIDER_COLUMN,
        "senses.tags",
    ]
    assert rec_rows == [
        [
            "kaikki_enwiktionary",
            "domu",
            "dom",
            "rzeczownik",
            DIVIDER_VALUE,
            "rare",
        ],
        ["kaikki_enwiktionary", "", "kot", "rzeczownik", DIVIDER_VALUE, ""],
        ["morphynet", "", "pisać", "czasownik", DIVIDER_VALUE, ""],
        ["polish_wfn", "", "tajnesłowo", "", DIVIDER_VALUE, ""],
    ]

    aff_hdr, aff_rows = _read_tsv(out_dir / "affixes.tsv")
    assert aff_hdr == [
        "dataset",
        "form",
        "affix",
        "affix_type",
        DIVIDER_COLUMN,
        "senses.tags",
    ]
    assert aff_rows == [
        [
            "kaikki_enwiktionary",
            "",
            "nie",
            "prefiks",
            DIVIDER_VALUE,
            "colloquial",
        ],
        ["polish_wfn", "", "krotny", "sufiks", DIVIDER_VALUE, ""],
    ]

    rel_hdr, rel_rows = _read_tsv(out_dir / "relations.tsv")
    assert rel_hdr == [
        "dataset",
        "source",
        "target",
        "relation_type",
        "source_pos",
        "target_pos",
        "affix",
    ]
    assert DIVIDER_COLUMN not in rel_hdr
    assert rel_rows == [
        [
            "morphynet",
            "pisać",
            "pisanie",
            "derywacja sufiksalna",
            "czasownik",
            "rzeczownik",
            "nie",
        ],
        ["polish_wfn", "tajnebaza", "tajnesłowo", "derywacja", "", "", ""],
    ]

    # Sample isolation: no non-public rows, no extra ``sources`` column.
    for name, expected_hdr in (
        ("records", rec_hdr),
        ("affixes", aff_hdr),
        ("relations", rel_hdr),
    ):
        sample_hdr, sample_rows = _read_tsv(out_dir / f"sample_{name}.tsv")
        assert sample_hdr == expected_hdr
        assert "sources" not in sample_hdr
        assert all(row[0] != "polish_wfn" for row in sample_rows)
        assert len(sample_rows) >= 1

    summary = load_yaml(
        (out_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    assert isinstance(summary, dict)
    assert summary["stage"] == MERGED_SOURCES_DIRNAME
    assert summary["stats"] == {
        "per_table": {"records": 4, "affixes": 2, "relations": 2},
        "per_dataset": {
            "kaikki_enwiktionary": 3,
            "morphynet": 2,
            "polish_wfn": 3,
        },
        "total_records": 8,
    }
    sample_summary = load_yaml(
        (out_dir / f"sample_{SUMMARY_FILENAME}").read_text(encoding="utf-8")
    )
    assert isinstance(sample_summary, dict)
    assert sample_summary["stats"] == summary["stats"]


def test_merge_subset_skips_missing_table_types(tmp_path: Path) -> None:
    """Skip affixes.tsv when selected sources contain no affixes."""
    sources_dir, in_dir, out_dir = _build_00c_fixture(tmp_path)

    result = MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_dir,
            source_ids=frozenset({"morphynet"}),
        )
    )

    assert (result.tables, result.sources, result.records) == (2, 1, 2)
    assert (out_dir / "records.tsv").is_file()
    assert (out_dir / "relations.tsv").is_file()
    assert not (out_dir / "affixes.tsv").exists()
    rec_hdr, _ = _read_tsv(out_dir / "records.tsv")
    assert DIVIDER_COLUMN not in rec_hdr


def test_merge_thinning_uses_lexical_key_not_dataset(tmp_path: Path) -> None:
    """Thinning hashes lemma or form instead of the dataset column."""
    target = tmp_path / "records.tsv"
    with ExitStack() as stack:
        writer = _MergedTsvWriter.open_merged(
            stack,
            target,
            ["dataset", "form", "lemma"],
            key_indices=(2, 1),
        )
        hash_lemma = writer._line_hash("polimorf\tdomu\tdom\n")  # noqa: SLF001
        hash_form = writer._line_hash("sgjp\tdomu\t\n")  # noqa: SLF001
        assert hash_lemma == thinning_hash("dom")
        assert hash_form == thinning_hash("domu")
        assert hash_lemma != thinning_hash("polimorf")


def test_merge_rejects_unknown_column_table_and_missing_source(
    tmp_path: Path,
) -> None:
    """Fail fast on unknown column, table type, or missing source."""
    sources_dir, in_dir, out_dir = _build_00c_fixture(tmp_path)

    with pytest.raises(ValueError, match="Missing Stage 00c sources: sgjp"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
                source_ids=frozenset({"sgjp"}),
            )
        )

    # Unknown normalized column.
    _write_tsv(
        in_dir / "morphynet" / "records.tsv",
        ["lemma", "słowotwórstwo"],
        [["dom", "derywat"]],
    )
    with pytest.raises(ValueError, match="Unknown normalized column"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
                source_ids=frozenset({"morphynet"}),
            )
        )

    # Unknown table type in SUMMARY.yaml.
    summary_path = in_dir / SUMMARY_FILENAME
    summary = cast(
        "dict[str, Any]", load_yaml(summary_path.read_text(encoding="utf-8"))
    )
    summary["tables"]["morphynet"]["pol.derivational.v1.tsv"]["extra"] = {
        "path": "morphynet/extra.tsv"
    }
    summary_path.write_text(dump_yaml(summary), encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown Stage 00c table type"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
                source_ids=frozenset({"morphynet"}),
            )
        )
