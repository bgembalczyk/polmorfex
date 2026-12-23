"""Tests of the nkjp1m source package."""

import gzip
import json
from typing import TYPE_CHECKING

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_helpers import (
    load_yaml_mapping,
    read_jsonl,
    write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_nkjp1m_splits_become_one_table_with_a_split_column(
    tmp_path: Path,
) -> None:
    """The train, validation and test files share one records table."""
    sources = tmp_path / "sources"
    nkjp = sources / "lexical" / "nkjp1m"
    names = ["nkjp1m_train.jsonl.gz", "nkjp1m_dev.jsonl.gz"]
    write_manifest(nkjp, names, "git")
    manifest = load_yaml_mapping((nkjp / "SOURCE.yaml").read_text("utf-8"))
    for entry, split in zip(
        manifest["files"], ("train", "validation"), strict=True
    ):
        entry["split"] = split
    (nkjp / "SOURCE.yaml").write_text(dump_yaml(manifest), "utf-8")
    for name, word in zip(names, ("ala", "kot"), strict=True):
        with gzip.open(nkjp / name, "wt", encoding="utf-8") as handle:
            handle.write(json.dumps({"tokens": [word]}) + "\n")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    directory = result.summary_path.parent / "nkjp1m"
    assert sorted(path.name for path in directory.iterdir()) == [
        "records.jsonl",
        "sample_records.jsonl",
    ]
    rows = read_jsonl(directory / "records.jsonl")
    assert [(row["split"], row["tokens"]) for row in rows] == [
        ("train", ["ala"]),
        ("validation", ["kot"]),
    ]
    summary = load_yaml_mapping(result.summary_path.read_text("utf-8"))
    assert list(summary["tables"]["nkjp1m"]) == ["nkjp1m"]
    assert sorted(summary["input_files"]["nkjp1m"]) == sorted(names)
