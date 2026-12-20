"""Tests for the source-native Stage 00a exports."""

import gzip
import json
import zipfile
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.run_manifest import source_fingerprints
from polmorfex.readers.lexical import WFN_MEMBER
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
    morfeusz = root / "sgjp"
    row = read_jsonl(morfeusz / "records.jsonl")[0]
    assert row["lemma"] == "kot:1"
    assert row["name_category"] == "nazwa_pospolita"
    assert read_jsonl(morfeusz / "records.jsonl")[1]["qualifier"] == ""
    assert not (morfeusz / "comments.jsonl").exists()
    forms = [row["form"] for row in read_jsonl(morfeusz / "records.jsonl")]
    assert forms == ["Kota", "kot"]
    rows = read_jsonl(root / "ojikm_slownik" / "records.jsonl")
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
    directory = result.summary_path.parent / "ccpl"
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


def write_reference_source(tmp_path: Path) -> Path:
    """Write a source with one data file and the reference files."""
    sources = tmp_path / "sources"
    sgjp = sources / "lexical" / "sgjp"
    names = ["dict.tsv", "LICENSE.txt", "upstream-readme.txt", "paper.pdf"]
    write_manifest(sgjp, names, "git")
    for name in names:
        (sgjp / name).write_text("kot\tkot\tsubst\n", encoding="utf-8")
    return sources


def test_reference_files_are_not_exported(tmp_path: Path) -> None:
    """Licences, READMEs and PDFs are checked by ``verify`` only."""
    sources = write_reference_source(tmp_path)
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    root = result.summary_path.parent / "sgjp"
    assert sorted(path.name for path in root.iterdir()) == [
        "records.jsonl",
        "sample_records.jsonl",
    ]


def test_mtg_dictionary_keeps_entries_but_not_raw_lines(
    tmp_path: Path,
) -> None:
    """Only the parsed entries of the MTG text are exported."""
    sources = tmp_path / "sources"
    mtg = sources / "texts" / "mtg_sociolect_wojcik"
    write_manifest(mtg, ["slownik.txt"], "git")
    (mtg / "slownik.txt").write_text(
        "acid \u2018kwas\u2019 ma ten sens. flash \u2018b\u2019 tez.\n",
        encoding="utf-8",
    )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"mtg_sociolect_wojcik"}),
        )
    )
    directory = result.summary_path.parent / "mtg_sociolect_wojcik"
    names = {path.name for path in directory.iterdir()}
    assert "lines.jsonl" not in names
    assert "dictionary_entries.jsonl" in names


def test_run_manifest_fingerprints_skip_reference_files(
    tmp_path: Path,
) -> None:
    """Inputs that Stage 00a does not read are not fingerprinted."""
    sources = write_reference_source(tmp_path)
    prints = source_fingerprints(
        discover_manifests(sources), tmp_path / "downloads"
    )
    assert list(prints) == ["sgjp/dict.tsv"]


def test_korba_has_records_but_no_documents_table(tmp_path: Path) -> None:
    """Headers and skeletons are dropped; segments stay as records."""
    sources = tmp_path / "sources"
    korba = sources / "lexical" / "korba"
    write_manifest(korba, ["korba.zip"], "git")
    with zipfile.ZipFile(korba / "korba.zip", "w") as archive:
        archive.writestr(
            "TEI/a/ann_segmentation.xml",
            '<TEI><text><body><s xml:id="s1"><seg>kot</seg></s></body>'
            "</text></TEI>",
        )
        archive.writestr(
            "TEI/a/header.xml", "<teiHeader><title>T</title></teiHeader>"
        )
        archive.writestr("TEI/a/bad.xml", "<TEI><broken>")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"korba"}),
        )
    )
    directory = result.summary_path.parent / "korba"
    assert not (directory / "documents.jsonl").exists()
    layers = [
        (row["layer"], row["tag"])
        for row in read_jsonl(directory / "records.jsonl")
    ]
    assert layers == [("ann_segmentation.xml", "seg"), ("bad.xml", "")]


def export_wordnet_xml(tmp_path: Path, body: str) -> Path:
    """Export a tiny plWordNet file and return its output directory."""
    sources = tmp_path / "sources"
    wordnet = sources / "lexical" / "plwordnet"
    write_manifest(wordnet, ["wn.xml.gz"], "git")
    xml = (
        '<LexicalResource><Lexicon id="plwn" label="L" license="x">'
        + body
        + "</Lexicon></LexicalResource>"
    )
    with gzip.open(wordnet / "wn.xml.gz", "wt", encoding="utf-8") as handle:
        handle.write(xml)
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    return result.summary_path.parent / "plwordnet"


def test_wordnet_exports_entries_and_synsets_without_metadata(
    tmp_path: Path,
) -> None:
    """The lexicon description is not written as a table."""
    directory = export_wordnet_xml(
        tmp_path,
        '<LexicalEntry id="e1"><Lemma writtenForm="kot" partOfSpeech="n"/>'
        '<Sense id="u1" synset="s1"/></LexicalEntry>'
        '<Synset id="s1" partOfSpeech="n"><Definition>zwierze</Definition>'
        "</Synset>",
    )
    assert sorted(path.name for path in directory.iterdir()) == [
        "lexical_entries.jsonl",
        "sample_lexical_entries.jsonl",
        "sample_synsets.jsonl",
        "synsets.jsonl",
    ]
    entry = read_jsonl(directory / "lexical_entries.jsonl")[0]
    assert entry["written_form"] == "kot"


def test_wordnet_refuses_unknown_record_elements(tmp_path: Path) -> None:
    """Nothing but entries and synsets may be dropped silently."""
    with pytest.raises(ValueError, match="Unexpected plWordNet element"):
        export_wordnet_xml(tmp_path, '<SenseAxis id="a"/>')


def test_polish_wfn_exports_only_the_network(tmp_path: Path) -> None:
    """The README and sub-licences in the archive are not exported."""
    sources = tmp_path / "sources"
    wfn = sources / "lexical" / "polish_wfn"
    write_manifest(wfn, ["wfn.zip"], "git")
    with zipfile.ZipFile(wfn / "wfn.zip", "w") as archive:
        archive.writestr(WFN_MEMBER, "1\tkot\tn\t\t\n2\tkotek\tn\t\t1\n")
        archive.writestr("polish-wfn-0.5/README", "DATA RESOURCE\n")
        archive.writestr("polish-wfn-0.5/sub-licenses/x-license", "Licence\n")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    directory = result.summary_path.parent / "polish_wfn"
    assert not (directory / "archive_text.jsonl").exists()
    words = [row["word"] for row in read_jsonl(directory / "records.jsonl")]
    assert words == ["kot", "kotek"]


def test_psychatog_exports_paragraphs_without_the_page_record(
    tmp_path: Path,
) -> None:
    """The page id, date and title are not data; the paragraphs are."""
    sources = tmp_path / "sources"
    page_id = 7
    page = sources / "texts" / "psychatog_mtg_slang"
    write_manifest(page, ["page.json"], "git")
    (page / "page.json").write_text(
        '{"id": 7, "modified": "2023-01-01", "title": {"rendered": "T"},'
        ' "content": {"rendered": "<h1>Naglowek</h1><p>Ag<strong>gro</strong>'
        '</p><p>deck</p>"}}',
        encoding="utf-8",
    )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"psychatog_mtg_slang"}),
        )
    )
    directory = result.summary_path.parent / "psychatog_mtg_slang"
    assert not (directory / "records.jsonl").exists()
    rows = read_jsonl(directory / "paragraphs.jsonl")
    assert [row["text"] for row in rows] == ["Aggro", "deck"]
    assert {row["page_id"] for row in rows} == {page_id}


def test_sources_with_several_inputs_keep_a_directory_per_file(
    tmp_path: Path,
) -> None:
    """Only a source with a single input is flattened."""
    sources = tmp_path / "sources"
    ccpl = sources / "lexical" / "ccpl"
    write_manifest(ccpl, ["a.zip", "b.zip"], "git")
    for name in ("a.zip", "b.zip"):
        with zipfile.ZipFile(ccpl / name, "w") as archive:
            archive.writestr(
                "d.xml", "<chunkList><sentence id='s'/></chunkList>"
            )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    root = result.summary_path.parent / "ccpl"
    assert sorted(path.name for path in root.iterdir()) == ["a.zip", "b.zip"]
    assert (root / "a.zip" / "records.jsonl").is_file()


def test_nkjp1m_splits_become_one_table_with_a_split_column(
    tmp_path: Path,
) -> None:
    """The train, validation and test files share one records table."""
    sources = tmp_path / "sources"
    nkjp = sources / "lexical" / "nkjp1m"
    names = ["nkjp1m_train.jsonl.gz", "nkjp1m_dev.jsonl.gz"]
    write_manifest(nkjp, names, "git")
    manifest = load_yaml((nkjp / "SOURCE.yaml").read_text("utf-8"))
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
    summary = load_yaml(result.summary_path.read_text("utf-8"))
    assert list(summary["tables"]["nkjp1m"]) == ["nkjp1m"]
    assert sorted(summary["input_files"]["nkjp1m"]) == sorted(names)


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
    manifest = load_yaml((slang / "SOURCE.yaml").read_text("utf-8"))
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
