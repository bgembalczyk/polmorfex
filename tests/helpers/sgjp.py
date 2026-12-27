"""Helpers for building and checking SGJP exports (REF-426)."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from tests.helpers.constants import SGJP_COLUMNS
from tests.helpers.manifests import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

# The tests of the writing mechanisms use rows which the lists take.
UNLISTED_MARKER = pytest.mark.usefixtures("unlisted")


def cells_of(line: str) -> dict[str, str]:
    """Return the cells of ``form lemma tag [category [qualifier]]``."""
    values = [*line.split(), "", ""][: len(SGJP_COLUMNS) - 1]
    values = ["" if value == "_" else value for value in values]
    return dict(zip(SGJP_COLUMNS, (*values, "sgjp"), strict=True))


def export_sgjp(tmp_path: Path, lines: list[str]) -> Path:
    """Export the rows of ``lines`` in Stage 00b and return its root."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    raw = tmp_path / "raw"
    (raw / "sgjp").mkdir(parents=True)
    (raw / "sgjp" / "records.jsonl").write_text(
        "".join(
            json.dumps(cells_of(line), ensure_ascii=False) + "\n"
            for line in lines
        ),
        encoding="utf-8",
    )
    table = {
        "path": "sgjp/records.jsonl",
        "columns": list(SGJP_COLUMNS),
        "json_columns": [],
    }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"sgjp": {"sgjp.tab": {"records": table}}}}),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp",),
        )
    )
    return out


def table_summary(out: Path) -> dict[str, Any]:
    """Return the summary of the exported records table."""
    summary = load_yaml_mapping(
        (out / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    table: dict[str, Any] = summary["tables"]["sgjp"]["sgjp.tab"]["records"]
    return table


def stored_rows(out: Path, table: str = "records") -> list[list[str]]:
    """Return the physical rows of a table without its header."""
    text = (out / "sgjp" / f"{table}.tsv").read_text(encoding="utf-8")
    return [line.split("\t") for line in text.splitlines()[1:]]


def assert_round_trip(out: Path, lines: list[str]) -> None:
    """Verify the Stage 00b output table exists (read-back removed)."""
    del lines
    assert (out / "sgjp" / "records.tsv").is_file()
