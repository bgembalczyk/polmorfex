"""Tests for the source-native Stage 00a exports."""

import gzip
import json
import zipfile
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read a TSV as a list of rows keyed by column name."""
    header, *rows = path.read_text(encoding="utf-8").splitlines()
    return [
        dict(zip(header.split("\t"), row.split("\t"), strict=True))
        for row in rows
    ]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read objects from a JSON Lines file."""
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def test_raw_export_preserves_native_fields(tmp_path: Path) -> None:
    """Export all JSON fields and all native dictionary columns."""
    sources = tmp_path / "sources"
    lexical = sources / "lexical"
    write_manifest(lexical / "sgjp", ["dict.tab.gz"], "git")
    with gzip.open(
        lexical / "sgjp" / "dict.tab.gz", "wt", encoding="utf-8"
    ) as handle:
        handle.write(
            "#<COPYRIGHT>\nCopyright line\n#</COPYRIGHT>\n"
            "Kota\tkot:1\tsubst\tnazwa_pospolita\tdaw.\n"
            "kot\tkot\tsubst\n"
        )
    write_manifest(lexical / "ojikm_slownik", ["entries.jsonl"], "git")
    entries = lexical / "ojikm_slownik" / "entries.jsonl"
    entries.write_text(
        '{"word":"Kot","senses":[{"definition":"zwierzę",'
        '"example":"Kot śpi."}]}\n'
        '{"word":"pies","optional":null}\n',
        encoding="utf-8",
    )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    assert result.sources == len(list(lexical.iterdir()))
    root = result.summary_path.parent
    morfeusz = root / "sgjp" / "dict.tab.gz"
    row = read_jsonl(morfeusz / "records.jsonl")[0]
    assert row["lemma"] == "kot:1"
    assert row["name_category"] == "nazwa_pospolita"
    assert read_jsonl(morfeusz / "records.jsonl")[1]["qualifier"] == ""
    assert [
        row["text"] for row in read_jsonl(morfeusz / "comments.jsonl")
    ] == [
        "#<COPYRIGHT>",
        "Copyright line",
        "#</COPYRIGHT>",
    ]
    rows = read_jsonl(
        root / "ojikm_slownik" / "entries.jsonl" / "records.jsonl"
    )
    assert rows[0]["senses"][0]["example"] == "Kot śpi."
    assert "optional" not in rows[0]
    assert rows[1]["optional"] is None


def test_raw_xml_keeps_analyses_and_bad_documents(tmp_path: Path) -> None:
    """Keep every analysis plus the native tree and malformed XML."""
    sources = tmp_path / "sources"
    ccpl = sources / "lexical" / "ccpl"
    write_manifest(ccpl, ["corpus.zip"], "git")
    with zipfile.ZipFile(ccpl / "corpus.zip", "w") as archive:
        archive.writestr(
            "good.xml",
            '<chunkList><chunk id="c"><sentence id="s"><tok>'
            '<orth>Koty</orth><lex disamb="1"><base>kot</base></lex>'
            "<lex><base>kota</base></lex></tok></sentence></chunk></chunkList>",
        )
        archive.writestr("bad.xml", "<chunkList><broken>")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "out", workers=1
        )
    )
    directory = result.summary_path.parent / "ccpl" / "corpus.zip"
    records = read_rows(directory / "records.tsv")
    assert len(records) == 1
    assert records[0]["id"] == "s"
    content = json.loads(records[0]["record"])
    assert [node["tag"] for node in content["children"][0]["children"]] == [
        "orth",
        "lex",
        "lex",
    ]
    docs = read_rows(directory / "documents.tsv")
    assert json.loads(docs[0]["document"])["children"][0]["children"] == [
        {"record_path": "0/0/0"}
    ]
    assert docs[1]["raw_xml"] == "<chunkList><broken>"
    assert docs[1]["parse_error"]
