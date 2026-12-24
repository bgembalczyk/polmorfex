"""Tests of the polish_youth_slang_classification source package."""

from typing import TYPE_CHECKING

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_helpers import load_yaml_mapping, read_jsonl, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.readers import Entry
from tests.test_helpers import assert_staged, get_reader

if TYPE_CHECKING:
    from pathlib import Path


def test_youth_slang_reads_headwords_and_text(tmp_path: Path) -> None:
    """Meanings, sources and sentiment are metadata."""
    path = tmp_path / "a.parquet"
    row = {"słowo slangowe": "sus/ SUS", "tekst": "To sus", "źródło": "x"}
    pq.write_table(pa.Table.from_pylist([row]), path)
    reader = get_reader("polish_youth_slang_classification")
    assert assert_staged(reader((path,)), tmp_path) == [
        Entry("sus", "sus", qualifiers="slang"),
        Entry("SUS", "SUS", qualifiers="slang"),
        Entry("To", token=True),
        Entry("sus", token=True),
    ]


def test_parquet_exports_records_without_schema_or_metadata(
    tmp_path: Path,
) -> None:
    """The Arrow schema and file metadata are not language data."""
    import pyarrow as pa  # noqa: PLC0415
    import pyarrow.parquet as pq  # noqa: PLC0415

    sources = tmp_path / "sources"
    slang = sources / "texts" / "polish_youth_slang_classification"
    write_manifest(slang, ["train.parquet"], "git")
    table = pa.table({"słowo slangowe": ["furta"], "sentyment": [1]})
    pq.write_table(table, slang / "train.parquet")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"polish_youth_slang_classification"}),
        )
    )
    directory = (
        result.summary_path.parent / "polish_youth_slang_classification"
    )
    assert sorted(path.name for path in directory.iterdir()) == [
        "records.jsonl",
        "sample_records.jsonl",
    ]
    assert read_jsonl(directory / "records.jsonl")[0]["sentyment"] == 1


def test_youth_slang_parquet_splits_become_one_table(
    tmp_path: Path,
) -> None:
    """The train and validation files share one table with a split."""
    import pyarrow as pa  # noqa: PLC0415
    import pyarrow.parquet as pq  # noqa: PLC0415

    sources = tmp_path / "sources"
    slang = sources / "texts" / "polish_youth_slang_classification"
    names = ["train.parquet", "validation.parquet"]
    write_manifest(slang, names, "git")
    manifest = load_yaml_mapping((slang / "SOURCE.yaml").read_text("utf-8"))
    for entry, split in zip(
        manifest["files"], ("train", "validation"), strict=True
    ):
        entry["split"] = split
    (slang / "SOURCE.yaml").write_text(dump_yaml(manifest), "utf-8")
    for name, word in zip(names, ("furta", "buch"), strict=True):
        pq.write_table(pa.table({"słowo slangowe": [word]}), slang / name)
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"polish_youth_slang_classification"}),
        )
    )
    directory = (
        result.summary_path.parent / "polish_youth_slang_classification"
    )
    rows = read_jsonl(directory / "records.jsonl")
    assert [(row["split"], row["słowo slangowe"]) for row in rows] == [
        ("train", "furta"),
        ("validation", "buch"),
    ]
