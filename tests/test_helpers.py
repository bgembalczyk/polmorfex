"""Helpers for building and checking test fixtures."""

import csv
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from tempfile import mkdtemp
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.core.io.functions import open_tsv
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import (
    MORPH_INVENTORY_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.core.source_flags import (
    Capability,
    public_source_ids,
    spec_of,
)
from polmorfex.pipeline import build_morph_inventory
from polmorfex.pipeline.ccpl_table import split_record
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    parse_sources,
    parsed_word_inputs,
)
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.relations import SYMMETRIC
from polmorfex.pipeline.runner import PipelineOptions, run_pipeline
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import (
    RawSource,
    extract_words,
)
from polmorfex.readers import READERS, READERS_BY_ID
from polmorfex.readers.lexical.parsers import parse_tab_rich
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from polmorfex.pipeline import MorphInventoryOptions
    from polmorfex.readers import Reader


def get_reader(source_id: str) -> type[Reader]:
    """Return the ``Reader`` subclass registered for ``source_id``."""
    try:
        return READERS_BY_ID[source_id]
    except KeyError as exc:
        msg = f"No reader registered for source '{source_id}'"
        raise KeyError(msg) from exc


def write_tsv(path: Path, columns: Sequence[str], rows: Iterable[str]) -> None:
    """Write a header and tab-separated rows."""
    with ExitStack() as stack:
        out = open_tsv(stack, path, columns)
        out.writelines(f"{row}\n" for row in rows)


def data_kinds(source_ids: Iterable[str]) -> dict[str, list[str]]:
    """Map each kind of data to the chosen sources that provide it."""
    chosen = sorted(source_ids)
    return {
        capability.value: [
            source_id
            for source_id in chosen
            if capability in spec_of(source_id).capabilities
        ]
        for capability in Capability
    }


def parse_tab_annotated(
    lines_iter: Iterable[str],
) -> Iterator[tuple[str, list[str], int]]:
    """Parse Morfeusz rows with POS and proper-name metadata flags."""
    for form, lemmas, meta, _ in parse_tab_rich(lines_iter):
        yield form, lemmas, meta


def stage_fixture(sources: Path, downloads: Path, root: Path) -> Path:
    """Build normalized input from fixture source files."""
    work = Path(mkdtemp(prefix="stage-fixture-", dir=root))
    ids = frozenset(
        path.parent.name for path in sources.glob("*/*/SOURCE.yaml")
    )
    export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            output_dir=work / "raw",
            workers=1,
            source_ids=ids,
        )
    )
    export_source_words(
        SourceWordsOptions(
            sources_dir=sources,
            raw_dir=work / "raw",
            output_dir=work / "native",
            workers=1,
        )
    )
    parse_sources(
        ParsedSourcesOptions(
            sources_dir=sources,
            source_words_dir=work / "native",
            output_dir=work / "parsed",
            workers=1,
            source_ids=ids,
        )
    )
    return work / "parsed"


def reader_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    source_ids: frozenset[str] | None = None,
) -> list[tuple[str, Reader]]:
    """Build ``(source_id, reader)`` pairs for all present manifests."""
    inputs: list[tuple[str, Reader]] = []
    for reader_cls in READERS:
        if source_ids is not None and reader_cls.source_id not in source_ids:
            continue
        if not any(sources_dir.glob(f"*/{reader_cls.source_id}/SOURCE.yaml")):
            continue
        manifest = find_manifest(sources_dir, reader_cls.source_id)
        inputs.extend(
            (reader_cls.source_id, reader)
            for reader in reader_cls.from_manifest(
                manifest, downloads_dir, workers
            )
        )
    return inputs


NKJP_COLUMNS = ["cposes", "lemmas", "nps", "poses", "tags", "tokens"]


def token(text: str) -> dict[str, Any]:
    """Return a CCPL token with the form ``text``."""
    return {
        "tag": "tok",
        "text": "\n ",
        "tail": "\n",
        "children": [{"tag": "orth", "text": text}],
    }


def ccpl_record(children: list[dict[str, Any]]) -> dict[str, str]:
    """Return a Stage 00a CCPL row of a sentence with ``children``."""
    record = {"tag": "chunk", "attributes": {"id": "s1"}, "children": children}
    return {"id": "s1", "record": json.dumps(record), "dataset": "ccpl"}


def sentence(children: list[dict[str, Any]]) -> dict[str, str]:
    """Return the cells of the sentence of CCPL ``children``."""
    return split_record(ccpl_record(children))


def error_record() -> dict[str, str]:
    """Return a Stage 00a CCPL row of a document that did not parse."""
    record = {
        "parse_error": "mismatched tag",
        "raw_xml": "<tok><orth>a</orth></tok>",
    }
    return {"id": "", "record": json.dumps(record), "dataset": "ccpl"}


def write_nkjp(root: Path, sentences: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of NKJP1M, one file."""
    path = root / "nkjp1m" / "nkjp1m" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in sentences),
        encoding="utf-8",
    )
    columns = [*NKJP_COLUMNS, "split", "dataset"]
    table = {
        "path": path.relative_to(root).as_posix(),
        "columns": columns,
        "json_columns": NKJP_COLUMNS,
    }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"nkjp1m": {"nkjp1m": {"records": table}}}}),
        encoding="utf-8",
    )


def extract(directory: Path, tables: dict[str, Any], tmp: Path) -> list[Any]:
    """Return the rows of the word table of the NKJP1M export."""
    scratch = tmp / "scratch"
    scratch.mkdir()
    table = extract_words(RawSource(directory, "nkjp1m", tables), scratch)
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    return [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]


def write_ccpl(root: Path, records: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of CCPL, one file."""
    name = "ccpl.zip"
    path = root / "ccpl" / name / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in records), encoding="utf-8"
    )
    columns = [
        "member",
        "layer",
        "node_path",
        "tag",
        "id",
        "record",
        "dataset",
    ]
    table = {
        "path": path.relative_to(root).as_posix(),
        "columns": columns,
        "json_columns": ["record"],
    }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"ccpl": {name: {"records": table}}}}),
        encoding="utf-8",
    )


def read_tsv(path: Path) -> list[dict[str, str]]:
    """Read the rows of the TSV file at ``path``."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def collect_00c_facts(
    parsed_dir: Path,
) -> tuple[set[str], Counter[str], set[str], set[str]]:
    """Collect the Stage 00c facts checked by the contracts."""
    known_sources: set[str] = set()
    nkjp_freq: Counter[str] = Counter()
    sgjp_homonyms: set[str] = set()
    manual_words: set[str] = set()
    for source_id, reader in parsed_word_inputs(parsed_dir, workers=1):
        known_sources.add(source_id)
        for entry in reader():
            if source_id == "nkjp1m" and entry.form:
                nkjp_freq[entry.form.lower()] += 1
            if source_id == "sgjp" and entry.homonym:
                sgjp_homonyms.add(entry.homonym)
            if source_id == "unisegments_metamorphosis" and entry.segmentation:
                manual_words.add(entry.form.lower())
    return known_sources, nkjp_freq, sgjp_homonyms, manual_words


def assert_relations_contract(rel_dir: Path, known_sources: set[str]) -> None:
    """Check the Stage 03 relation tables contract."""
    relations_rows = read_tsv(rel_dir / "relations.tsv")
    assert relations_rows
    for row in relations_rows:
        assert set(row["sources"].split(",")) <= known_sources
        if row["relation"] in SYMMETRIC:
            assert row["word"] <= row["other"]
    assert read_tsv(rel_dir / "derivations.tsv")


def assert_morph_and_public_contract(
    sources_dir: Path,
    stages_dir: Path,
    known_sources: set[str],
    manual_words_00c: set[str],
) -> None:
    """Check the morph and public-source contracts."""
    morph_dir = stages_dir / MORPH_INVENTORY_DIRNAME
    manual_rows = read_tsv(morph_dir / "manual_segmentations.tsv")
    assert manual_words_00c <= {row["word"].lower() for row in manual_rows}

    word_morphs = read_tsv(morph_dir / "word_morphs.tsv")
    assert word_morphs
    for row in word_morphs:
        assert row["morphs"].replace(MORPH_SEPARATOR, "") == row["word"]
    summary_04 = load_yaml(
        (morph_dir / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    assert summary_04["integrity"].get("surface_differs_from_word") is None

    closed_ids = known_sources - public_source_ids(sources_dir)
    for dirname in (
        WORDS_DIRNAME,
        WORD_RELATIONS_DIRNAME,
        MORPH_INVENTORY_DIRNAME,
    ):
        for sample in (stages_dir / dirname).glob("sample_*.tsv"):
            content = sample.read_text(encoding="utf-8")
            for closed in closed_ids:
                assert closed not in content


INFLECTIONS = "inflection_segmentations.tsv"
RELATIONS = "inflections.tsv"


def integrity(opts: MorphInventoryOptions) -> dict[str, dict[str, object]]:
    """Build Stage 04 and return the integrity part of its summary."""
    result = build_morph_inventory(opts)
    summary = load_yaml(result.summary_path.read_text("utf-8"))
    found: dict[str, dict[str, object]] = summary["integrity"]
    return found


def edit(path: Path, change: object) -> None:
    """Rewrite the rows of ``path`` (not its header) by ``change``."""
    lines = path.read_text("utf-8").splitlines()
    body = change(lines[1:])  # type: ignore[operator]
    path.write_text("\n".join([lines[0], *body]) + "\n", encoding="utf-8")


def write_external_manifest(sources_dir: Path, url: str) -> None:
    """Write a manifest with one external file at ``url``."""
    directory = sources_dir / "lexical" / "demo"
    directory.mkdir(parents=True)
    (directory / "SOURCE.yaml").write_text(
        "id: demo\nname: X\nfiles:\n"
        f"  - path: demo.tab\n    storage: external\n    url: {url}\n"
        f"    sha256: '{'a' * 64}'\n",
        encoding="utf-8",
    )


def sources_write_manifest(
    directory: Path,
    source_id: str,
    sha256: str = "a" * 64,
) -> Path:
    """Write a ``SOURCE.yaml`` with one file and return its path."""
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "SOURCE.yaml"
    manifest_path.write_text(
        f"id: {source_id}\nname: X\nfiles:\n"
        f"  - path: data.tsv\n    sha256: '{sha256}'\n",
        encoding="utf-8",
    )
    return manifest_path


REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = REPO_ROOT / "data" / "sources"


DC = "{https://globalwordnet.github.io/schemas/dc/}"
ENTRY: dict[str, Any] = {
    "tag": "LexicalEntry",
    "attributes": {"id": "e-1"},
    "text": "\n",
    "children": [
        {"tag": "Lemma", "attributes": {"writtenForm": "kot"}, "tail": "\n"},
        {
            "tag": "Sense",
            "attributes": {"id": "s-1", "synset": "y-1"},
            "children": [
                {
                    "tag": "SenseRelation",
                    "attributes": {
                        "target": "s-2",
                        "relType": "diminutive",
                        f"{DC}type": "derivation",
                    },
                },
                {"tag": "Example", "text": "Kot śpi."},
            ],
        },
        {"tag": "Sense", "attributes": {"id": "s-3", "synset": "y-2"}},
    ],
}
SYNSET: dict[str, Any] = {
    "tag": "Synset",
    "attributes": {"id": "y-1", "ili": "i1", "partOfSpeech": "n"},
    "children": [
        {"tag": "Definition", "text": "zwierzę. "},
        {
            "tag": "SynsetRelation",
            "attributes": {"target": "y-2", "relType": "hypernym"},
        },
    ],
}


def uw_cells(fields: str) -> dict[str, str]:
    """Return the cells of a Stage 00a Observatory row."""
    return {
        "fields": fields,
        "headword": '"a"',
        "senses": "[]",
        "tags": "[]",
        "dataset": "obserwatorium_uw",
    }


def unisegments_cells(feats: str) -> dict[str, str]:
    """Return the cells of a Stage 00a UniSegments row."""
    payload = json.dumps(
        {
            "PPM": "7.1",
            "UD_feats": feats,
            "annot_name": "x",
            "segmentation": [{"span": [0, 1]}],
        }
    )
    return {
        "form": "ab",
        "annotation_json": payload.replace('"', '\\"'),
        "dataset": "unisegments_metamorphosis",
    }


KORBA_RECORD = (
    '{"tag":"seg","attributes":{"{http://www.w3.org/XML/1998/namespace}id"'
    ':"x","corresp":"t#a"},"text":"\\n","tail":"\\n","children":'
    '[{"tag":"w","text":"kot","tail":"\\n"},{"tag":"w","attributes":'
    '{"a":"b"}}]}'
)


def korba_cells(
    member: str, layer: str, record: str = KORBA_RECORD
) -> dict[str, str]:
    """Return the cells of a Stage 00a KORBA row."""
    return {
        "member": member,
        "layer": layer,
        "node_path": "0/1",
        "tag": "seg",
        "id": "x",
        "record": record,
        "dataset": "korba",
    }


def kaikki_cells() -> dict[str, str]:
    """Return the cells of a Stage 00a row of the English Wiktionary."""
    forms = [
        {"form": "kota", "tags": ["genitive"], "source": "declension"},
        {"form": "kot"},
    ]
    return {
        "forms": json.dumps(forms, separators=(",", ":")),
        "lang": '"Polish"',
        "lang_code": '"pl"',
        "senses": "",
        "sounds": "[]",
        "word": '"kot"',
        "wikipedia": '["Kot"]',
        "dataset": "kaikki_enwiktionary",
    }


FULL_TOKEN = {
    "tag": "tok",
    "text": "\n ",
    "tail": "\n",
    "children": [
        {"tag": "orth", "text": "Ala", "tail": "\n "},
        {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "tail": "\n",
            "children": [
                {"tag": "base", "text": "Ala"},
                {"tag": "ctag", "text": "subst:sg:nom:f"},
            ],
        },
        {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "children": [
                {"tag": "base", "text": "ala"},
                {"tag": "ctag", "text": "xxx"},
            ],
        },
        {"tag": "ann", "attributes": {"chan": "chan_one"}, "text": "1"},
        {
            "tag": "ann",
            "attributes": {"chan": "chan_two", "head": "1"},
            "text": "2",
            "tail": "\n",
        },
    ],
}


def export_files(tmp_path: Path, files: dict[str, list[str]]) -> Path:
    """Run Stage 00b over several files of 8tags."""
    from tests.test_base_lemmas_and_relations import (  # noqa: PLC0415
        write_manifest,
    )

    sources = tmp_path / "sources"
    write_manifest(sources / "texts" / "8tags", list(files), "git")
    write_files(tmp_path / "raw", files)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=tmp_path / "words",
        )
    )
    return result.summary_path.parent


def write_files(root: Path, files: dict[str, list[str]]) -> None:
    """Write a Stage 00a export of 8tags with several files."""
    tables = {}
    for name, columns in files.items():
        path = root / "8tags" / name / "records.jsonl"
        path.parent.mkdir(parents=True)
        row = {column: f"{name}-{column}" for column in columns}
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        tables[name] = {
            "records": {
                "path": path.relative_to(root).as_posix(),
                "columns": columns,
                "json_columns": [],
            }
        }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"8tags": tables}}), encoding="utf-8"
    )


def export(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Run Stage 00b over ``rows`` and return its output directory."""
    from tests.test_base_lemmas_and_relations import (  # noqa: PLC0415
        write_manifest,
    )

    sources = tmp_path / "sources"
    write_manifest(sources / "texts" / "8tags", ["train.jsonl"], "git")
    raw = tmp_path / "raw"
    write_raw(raw, rows)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("8tags",),
        )
    )
    return result.summary_path.parent


def write_raw(root: Path, rows: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of the 8tags source."""
    path = root / "8tags" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    (root / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "8tags": {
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


SENTENCE = "Kot, @Konto Foo-bar."


def run_to_relations(
    tmp_path: Path, source_ids: frozenset[str]
) -> tuple[Path, dict[str, int]]:
    """Run the fixture pipeline up to Stage 02 for ``source_ids``."""
    from tests.test_base_lemmas_and_relations import (  # noqa: PLC0415
        create_fixture_sources,
    )

    sources, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=source_ids,
            to_stage="02",
        )
    )
    directory = stages / WORD_RELATIONS_DIRNAME
    summary = load_yaml(
        (directory / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    rows = {
        name: int(info["rows"]) for name, info in summary["tables"].items()
    }
    return directory, rows


def read_table(path: Path) -> list[dict[str, str]]:
    """Read a TSV table as rows keyed by column name."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_unsupported_source(sources_dir: Path) -> None:
    """Declare a source the registry has never heard of."""
    directory = sources_dir / "lexical" / "mystery"
    directory.mkdir()
    (directory / "SOURCE.yaml").write_text(
        f"id: mystery\nname: X\nfiles:\n  - path: m.tsv\n"
        f"    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )


REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = REPO_ROOT / "data" / "sources"
