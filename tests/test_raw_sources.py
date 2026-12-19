"""Tests for the source-native Stage 00a exports."""

import gzip
import json
import zipfile
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.run_manifest import source_fingerprints
from polmorfex.sources import discover_manifests
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path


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
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"sgjp", "ojikm_slownik"}),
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
        archive.writestr("empty.xml", "<chunkList><chunk id='c'/></chunkList>")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "out", workers=1
        )
    )
    directory = result.summary_path.parent / "ccpl" / "corpus.zip"
    assert not (directory / "documents.jsonl").exists()
    good, bad, empty = read_jsonl(directory / "records.jsonl")
    assert good["id"] == "s"
    content = good["record"]
    assert [node["tag"] for node in content["children"][0]["children"]] == [
        "orth",
        "lex",
        "lex",
    ]
    assert bad["node_path"] == ""
    assert bad["record"]["raw_xml"] == "<chunkList><broken>"
    assert bad["record"]["parse_error"]
    assert (empty["member"], empty["tag"]) == ("empty.xml", "chunkList")


def test_license_files_are_not_exported(tmp_path: Path) -> None:
    """A declared licence text is checked by ``verify`` but not read."""
    sources = tmp_path / "sources"
    sgjp = sources / "lexical" / "sgjp"
    write_manifest(sgjp, ["dict.tsv", "LICENSE.txt"], "git")
    (sgjp / "dict.tsv").write_text("kot\tkot\tsubst\n", encoding="utf-8")
    (sgjp / "LICENSE.txt").write_text("Licence text\n", encoding="utf-8")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    root = result.summary_path.parent / "sgjp"
    assert (root / "dict.tsv" / "records.jsonl").is_file()
    assert not (root / "LICENSE.txt").exists()


def test_run_manifest_fingerprints_skip_license_files(
    tmp_path: Path,
) -> None:
    """Inputs that Stage 00a does not read are not fingerprinted."""
    sources = tmp_path / "sources"
    sgjp = sources / "lexical" / "sgjp"
    write_manifest(sgjp, ["dict.tsv", "LICENSE.txt"], "git")
    (sgjp / "dict.tsv").write_text("kot\tkot\tsubst\n", encoding="utf-8")
    (sgjp / "LICENSE.txt").write_text("Licence text\n", encoding="utf-8")
    prints = source_fingerprints(
        discover_manifests(sources), tmp_path / "downloads"
    )
    assert list(prints) == ["sgjp/dict.tsv"]
