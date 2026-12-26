"""Helpers for reading JSONL and TSV tables (REF-397)."""

import shutil
from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources import RawSources, RawSourcesOptions
from polmorfex.pipeline.source_words import SourceWords, SourceWordsOptions
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers.manifests import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

import json
from typing import TYPE_CHECKING, Any


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read objects from a JSON Lines file."""
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def staged_cells(
    source_id: str, paths: Sequence[Path], tmp_path: Path
) -> list[dict[str, str]]:
    """Run Stages 00a and 00b over ``paths`` and read the records."""
    sources_dir = tmp_path / "staged_sources"
    directory = sources_dir / "lexical" / source_id
    directory.mkdir(parents=True)
    files = [path.name for path in paths]
    for path in paths:
        shutil.copyfile(path, directory / path.name)
    password = tmp_path / "password.txt"
    if password.exists():
        shutil.copyfile(password, directory / password.name)
    write_manifest(directory, files, "git")
    raw = tmp_path / "raw"
    native = tmp_path / "native"
    RawSources.export(
        RawSourcesOptions(
            sources_dir=sources_dir,
            output_dir=raw,
            workers=1,
            source_ids=frozenset({source_id}),
        )
    )
    SourceWords.export(
        SourceWordsOptions(
            sources_dir=sources_dir, raw_dir=raw, output_dir=native
        )
    )
    summary = load_yaml_mapping((native / "SUMMARY.yaml").read_text("utf-8"))
    raw_source = RawSource(native, source_id, summary["tables"][source_id])
    return [record.cells for record in raw_source.records("records")]
