"""Helpers for writing raw source exports (REF-397)."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources import (
    RawSources,
    RawSourcesOptions,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)

if TYPE_CHECKING:
    from pathlib import Path

import gzip
import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    dump_yaml,
)
from tests.helpers.manifests import write_manifest


def export_files(tmp_path: Path, files: dict[str, list[str]]) -> Path:
    """Run Stage 00b over several files of demo."""
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "texts" / "demo", list(files), "git")
    write_files(tmp_path / "raw", files)
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources_dir,
            output_dir=tmp_path / "words",
        )
    )
    return result.summary_path.parent


def write_files(root: Path, files: dict[str, list[str]]) -> None:
    """Write a Stage 00a export of demo with several files."""
    tables = {}
    for name, columns in files.items():
        path = root / "demo" / name / "records.jsonl"
        path.parent.mkdir(parents=True)
        cells = {column: f"{name}-{column}" for column in columns}
        path.write_text(json.dumps(cells) + "\n", encoding="utf-8")
        tables[name] = {
            "records": {
                "path": path.relative_to(root).as_posix(),
                "columns": columns,
                "json_columns": [],
            }
        }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"demo": tables}}), encoding="utf-8"
    )


def export(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Run Stage 00b over ``rows`` and return its output directory."""
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "texts" / "demo", ["train.jsonl"], "git")
    raw = tmp_path / "raw"
    write_raw(raw, rows)
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources_dir,
            output_dir=tmp_path / "words",
            sources=("demo",),
        )
    )
    return result.summary_path.parent


def write_raw(root: Path, rows: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of the demo source."""
    path = root / "demo" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(item) + "\n" for item in rows), encoding="utf-8"
    )
    (root / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "demo": {
                        "train.jsonl": {
                            "records": {
                                "path": path.relative_to(root).as_posix(),
                                "columns": ["label", "sentence", "dataset"],
                                "json_columns": ["label", "sentence"],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )


def write_raw_jsonl(
    raw_dir: Path,
    source: str,
    file_name: str,
    records: list[dict[str, Any]],
    json_columns: list[str],
) -> None:
    """Write a minimal Stage 00a JSONL table and SUMMARY.yaml."""
    table_path = raw_dir / source / "records.jsonl"
    table_path.parent.mkdir(parents=True, exist_ok=True)
    table_path.write_text(
        "".join(
            json.dumps(item, ensure_ascii=False) + "\n" for item in records
        ),
        encoding="utf-8",
    )
    columns = list(dict.fromkeys(k for r in records for k in r))
    summary = {
        "stage": "00a_raw_sources",
        "tables": {
            source: {
                file_name: {
                    "records": {
                        "path": f"{source}/records.jsonl",
                        "rows": len(records),
                        "columns": columns,
                        "json_columns": json_columns,
                    }
                }
            }
        },
    }
    (raw_dir / "SUMMARY.yaml").write_text(dump_yaml(summary), encoding="utf-8")


def write_reference_source(tmp_path: Path) -> Path:
    """Write a source with one data file and the reference files."""
    sources_dir = tmp_path / "sources"
    sgjp = sources_dir / "lexical" / "sgjp"
    names = ["dict.tsv", "LICENSE.txt", "upstream-readme.txt", "paper.pdf"]
    write_manifest(sgjp, names, "git")
    for name in names:
        (sgjp / name).write_text("kot\tkot\tsubst\n", encoding="utf-8")
    return sources_dir


def export_wordnet_xml(tmp_path: Path, body: str) -> Path:
    """Export a tiny plWordNet file and return its output directory."""
    sources_dir = tmp_path / "sources"
    wordnet = sources_dir / "lexical" / "plwordnet"
    write_manifest(wordnet, ["wn.xml.gz"], "git")
    xml = (
        '<LexicalResource><Lexicon id="plwn" label="L" license="x">'
        + body
        + "</Lexicon></LexicalResource>"
    )
    with gzip.open(wordnet / "wn.xml.gz", "wt", encoding="utf-8") as handle:
        handle.write(xml)
    result = RawSources.export(
        RawSourcesOptions(
            sources_dir=sources_dir, output_dir=tmp_path / "raw", workers=1
        )
    )
    return result.summary_path.parent / "plwordnet"
