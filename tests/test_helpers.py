"""Helpers for building and checking test fixtures."""

import shutil
from typing import TYPE_CHECKING

from polmorfex.cli import app
from polmorfex.core.io import load_yaml
from polmorfex.pipeline.normalized_words import normalize_words
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource, extract_words
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from polmorfex.readers.base import Reader

import csv
import gzip
import hashlib
import json
import zipfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from tempfile import mkdtemp
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.constants import (
    MAX_SAMPLE_ROWS,
    SAMPLE_MODULUS,
)
from polmorfex.core.io import (
    RUN_MANIFEST_FILENAME,
    SampledTsvWriter,
    dump_yaml,
)
from polmorfex.core.io.functions import open_tsv
from polmorfex.core.morphology import MORPH_SEPARATOR, canonical_word
from polmorfex.core.paths import (
    MORPH_INVENTORY_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.core.source_flags import (
    Capability,
    SourceFlag,
    public_source_ids,
    spec_of,
)
from polmorfex.pipeline import MorphInventoryOptions, build_morph_inventory
from polmorfex.pipeline.manual_segmentations import Annotation
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    parse_sources,
    parsed_word_inputs,
)
from polmorfex.pipeline.relations import SYMMETRIC, entry_relations
from polmorfex.pipeline.runner import PipelineOptions, run_pipeline
from polmorfex.pipeline.word_relations import (
    WORKER_STATE,
    collect_pairs,
    load_morphynet_derivations,
)
from polmorfex.pipeline.words import record as words_record
from polmorfex.readers import READERS_BY_ID, RichRecord, readers
from polmorfex.readers.base.entry import (
    Analysis,
    Context,
    Feature,
    Morph,
    Part,
    Relation,
    Sense,
)
from polmorfex.readers.lexical.parsers import parse_tab_rich
from polmorfex.source_modules.ccpl.table import TOKEN_ROWS, Found, split_record
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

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
        out.writelines(f"{line}\n" for line in rows)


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


def stage_fixture(sources_dir: Path, downloads: Path, root: Path) -> Path:
    """Build normalized input from fixture source files."""
    work = Path(mkdtemp(prefix="stage-fixture-", dir=root))
    ids = frozenset(
        path.parent.name for path in sources_dir.glob("*/*/SOURCE.yaml")
    )
    export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads,
            output_dir=work / "raw",
            workers=1,
            source_ids=ids,
        )
    )
    export_source_words(
        SourceWordsOptions(
            sources_dir=sources_dir,
            raw_dir=work / "raw",
            output_dir=work / "native",
            workers=1,
        )
    )
    parse_sources(
        ParsedSourcesOptions(
            sources_dir=sources_dir,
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
    for reader_cls in readers():
        if source_ids is not None and reader_cls.source_id not in source_ids:
            continue
        if not any(sources_dir.glob(f"*/{reader_cls.source_id}/SOURCE.yaml")):
            continue
        manifest_path = find_manifest(sources_dir, reader_cls.source_id)
        inputs.extend(
            (reader_cls.source_id, reader)
            for reader in reader_cls.from_manifest(
                manifest_path, downloads_dir, workers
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
    chunk = {"tag": "chunk", "attributes": {"id": "s1"}, "children": children}
    return {"id": "s1", "record": json.dumps(chunk), "dataset": "ccpl"}


def sentence(children: list[dict[str, Any]]) -> dict[str, str]:
    """Return the cells of the sentence of CCPL ``children``."""
    return split_record(ccpl_record(children))


def error_record() -> dict[str, str]:
    """Return a Stage 00a CCPL row of a document that did not parse."""
    payload = {
        "parse_error": "mismatched tag",
        "raw_xml": "<tok><orth>a</orth></tok>",
    }
    return {"id": "", "record": json.dumps(payload), "dataset": "ccpl"}


def write_nkjp(root: Path, sentences: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of NKJP1M, one file."""
    path = root / "nkjp1m" / "nkjp1m" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(item) + "\n" for item in sentences),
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
        "".join(json.dumps(item) + "\n" for item in records), encoding="utf-8"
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
    for rel_row in relations_rows:
        assert set(rel_row["sources"].split(",")) <= known_sources
        if rel_row["relation"] in SYMMETRIC:
            assert rel_row["word"] <= rel_row["other"]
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
    assert manual_words_00c <= {
        word_row["word"].lower() for word_row in manual_rows
    }

    word_morphs = read_tsv(morph_dir / "word_morphs.tsv")
    assert word_morphs
    for morph_row in word_morphs:
        assert (
            morph_row["morphs"].replace(MORPH_SEPARATOR, "")
            == morph_row["word"]
        )
    summary_04 = load_yaml_mapping(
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
    summary = load_yaml_mapping(result.summary_path.read_text("utf-8"))
    found: dict[str, dict[str, object]] = summary["integrity"]
    return found


def edit(path: Path, change: Callable[[list[str]], list[str]]) -> None:
    """Rewrite the rows of ``path`` (not its header) by ``change``."""
    lines = path.read_text("utf-8").splitlines()
    body = change(lines[1:])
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
    member: str, layer: str, record_xml: str = KORBA_RECORD
) -> dict[str, str]:
    """Return the cells of a Stage 00a KORBA row."""
    return {
        "member": member,
        "layer": layer,
        "node_path": "0/1",
        "tag": "seg",
        "id": "x",
        "record": record_xml,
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
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "texts" / "8tags", list(files), "git")
    write_files(tmp_path / "raw", files)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources_dir,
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
        dump_yaml({"tables": {"8tags": tables}}), encoding="utf-8"
    )


def export(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Run Stage 00b over ``rows`` and return its output directory."""
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "texts" / "8tags", ["train.jsonl"], "git")
    raw = tmp_path / "raw"
    write_raw(raw, rows)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources_dir,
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
        "".join(json.dumps(item) + "\n" for item in rows), encoding="utf-8"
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
    sources_dir, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=source_ids,
            to_stage="02",
        )
    )
    directory = stages / WORD_RELATIONS_DIRNAME
    summary = load_yaml_mapping(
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


TWO = 2


def singleton_lists_write_manifest(sources_dir: Path, source_id: str) -> None:
    """Write a minimal public ``SOURCE.yaml`` for ``source_id``."""
    directory = sources_dir / source_id
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SOURCE.yaml").write_text(
        f"id: {source_id}\nname: {source_id}\nlicense: CC-BY-4.0\n"
        f"files:\n  - path: data.tsv\n    sha256: {'0' * 64}\n",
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


def sample_words_sentence(*tokens: tuple[str, str, str]) -> dict[str, object]:
    """Return the 00a record of a CCPL sentence of ``tokens``."""
    children: list[dict[str, object]] = []
    for form, base, ctag in tokens:
        children.append(
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": form},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": base},
                            {"tag": "ctag", "text": ctag},
                        ],
                    },
                ],
            }
        )
        children.append({"tag": "ns"})
    return {
        "record": {"tag": "sentence", "children": children[:-1]},
    }


def options(tmp_path: Path) -> PipelineOptions:
    """Create a tiny, two-source managed pipeline."""
    sources_dir, downloads = create_fixture_sources(tmp_path / "data")
    return PipelineOptions(
        sources_dir=sources_dir,
        downloads_dir=downloads,
        stages_dir=tmp_path / "stages",
        workers=1,
        source_ids=frozenset({"morphynet", "sgjp"}),
        to_stage="01",
    )


def load_yaml_mapping(text: str | bytes) -> dict[str, Any]:
    """Parse YAML ``text`` as a plain mapping for fixture assertions."""
    return cast("dict[str, Any]", load_yaml(text))


def manifest(opts: PipelineOptions, name: str) -> dict[str, Any]:
    """Read the execution manifest of a completed stage."""
    return load_yaml_mapping(
        (opts.stages_dir / name / RUN_MANIFEST_FILENAME).read_text(
            encoding="utf-8"
        )
    )


def morphynet(opts: PipelineOptions) -> Path:
    """Return the path to the small derivational source."""
    return (
        opts.sources_dir / "lexical" / "morphynet" / "pol.derivational.v1.tsv"
    )


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read objects from a JSON Lines file."""
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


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
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources_dir, output_dir=tmp_path / "raw", workers=1
        )
    )
    return result.summary_path.parent / "plwordnet"


CANARY_WORD = "kotek"
CANARY_BASE = "kot"
CANARY_CUT = f"{CANARY_BASE}+ek"


def run_with_closed_link(root: Path, *, manual: bool = False) -> Path:
    """Run the pipeline on a word whose cut only WFN knows."""
    sources_dir, downloads = create_fixture_sources(root / "data")
    sgjp = downloads / "lexical" / "sgjp" / "sgjp-20261115.tab"
    sgjp.write_text(
        sgjp.read_text(encoding="utf-8")
        + f"{CANARY_WORD}\t{CANARY_WORD}\tsubst:sg:nom:m2\t\t\n"
        + f"{CANARY_BASE}\t{CANARY_BASE}\tsubst:sg:nom:m2\t\t\n",
        encoding="utf-8",
    )
    wfn = downloads / "lexical" / "polish_wfn" / "polish-wfn-0.5.zip"
    with zipfile.ZipFile(wfn, "w") as archive:
        archive.writestr(
            "polish-wfn-0.5/polish-wfn.tsv",
            "0\tdom\tdom\t\t\n1\tdomek\tdomek\t\t0\n2\tmama\tmama\t\t0\n"
            f"3\t{CANARY_BASE}\t{CANARY_BASE}\t\t\n"
            f"4\t{CANARY_WORD}\t{CANARY_WORD}\t\t3\n",
        )
    useg = (
        sources_dir
        / "lexical"
        / "unisegments_metamorphosis"
        / "pol-Metamorphosis.useg"
    )
    useg.write_text(
        useg.read_text(encoding="utf-8")
        + (
            ""
            if not manual
            else f"{CANARY_WORD}\t{CANARY_WORD}\tNOUN\tkot + ek\t"
            '{"annot_name": "x", "segmentation": '
            '[{"span": [0, 1, 2]}, {"span": [3, 4]}]}\n'
        ),
        encoding="utf-8",
    )
    stages = root / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
        )
    )
    return stages


def heuristic_of(path: Path) -> str:
    """Return the heuristic cell of the canary row of a manual table."""
    lines = path.read_text("utf-8").splitlines()
    header = lines[0].split("\t")
    (canary_row,) = (
        dict(zip(header, line.split("\t"), strict=True))
        for line in lines[1:]
        if line.startswith(f"{CANARY_WORD}\t")
    )
    return canary_row["heuristic"]


# (word, parent node) in node order; the node id is the list index.
NODES = (
    ("dom", ""),
    ("Domek", "0"),
    ("podomek", "1"),
    ("niedomek", "1"),
    ("domisko", "0"),
    ("dam", "0"),
    ("domik", "0"),
    ("arcydom", "0"),
    ("perdom", "0"),
    ("domyszcze", "0"),
    ("domasa", "0"),
)


def sources(root: Path) -> None:
    """Create the fixture sources under ``root``."""
    root /= "lexical"
    suffixes = root / "wiktionary_suffixes"
    suffixes.mkdir(parents=True)
    (suffixes / "SOURCE.yaml").write_text(
        "id: wiktionary_suffixes\nname: Suffixes\nfiles:\n"
        f"  - path: suffixes.tsv\n    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )
    (suffixes / "suffixes.tsv").write_text(
        "suffix\tsources\tkind\nyszcze\ten\tsuffix\nasa\ten\tsuffix_form\n",
        encoding="utf-8",
    )
    prefixes = root / "wiktionary_prefixes"
    prefixes.mkdir(parents=True)
    (prefixes / "SOURCE.yaml").write_text(
        "id: wiktionary_prefixes\nname: Prefixes\nfiles:\n"
        f"  - path: prefixes.tsv\n    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )
    (prefixes / "prefixes.tsv").write_text(
        "prefix\tsources\narcy\ten,pl\nper\tpl\n", encoding="utf-8"
    )
    source = root / "polish_wfn"
    source.mkdir(parents=True)
    (source / "SOURCE.yaml").write_text(
        "id: polish_wfn\nname: WFN\nfiles:\n  - path: wfn.zip\n"
        "    storage: external\n    url: https://example.test/wfn.zip\n"
        f"    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )
    rows = "".join(
        f"{node}\t{word}\t{word}\t\t{parent}\n"
        for node, (word, parent) in enumerate(NODES)
    )
    with zipfile.ZipFile(source / "wfn.zip", "w") as archive:
        archive.writestr("polish-wfn-0.5/polish-wfn.tsv", rows)


ORIGIN = {"source_table": "records", "source_field": "form"}


def full_entry() -> Entry:
    """Return an entry with every kind of nested value."""
    analysis = Analysis(
        "kupić",
        pos="praet",
        tag="praet:sg:f:perf",
        features=(Feature("Case", "Nom"),),
    )
    return Entry(
        "kupiłam",
        "kupić",
        analyses=(analysis, Analysis("kupić", tag="x")),
        parts=(Part("kupiła", 0, 6, analyses=(analysis,)), Part("m", 6, 7)),
        context=Context(sentence=3, no_space_after=True),
        morphs=(Morph("kup", 0, 3, (0, 1, 2)), Morph("iła", 3, 6, (3, 4, 5))),
        senses=(Sense(id="1.1", glosses=("to buy",), form_of=("kupić",)),),
        relations=(Relation("a", "b", "synonym", sense="1.1"),),
        source_qualifiers="a,b|c",
    )


def write_test_tsv(path: Path, header: str, rows: list[str]) -> None:
    """Write a TSV with a tab-separated ``header``."""
    write_tsv(path, header.split("\t"), rows)


def read_by_key(
    path: Path,
    key_cols: int = 1,
) -> dict[tuple[str, ...], dict[str, str]]:
    """Read a table as rows keyed by its first ``key_cols`` columns."""
    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    result: dict[tuple[str, ...], dict[str, str]] = {}
    for line in lines[1:]:
        cols = line.split("\t")
        key = tuple(cols[:key_cols])
        result[key] = dict(zip(header, cols, strict=True))
    return result


def setup_fixture_stages(tmp_path: Path) -> MorphInventoryOptions:
    """Write the fixture stage outputs; return the options."""
    s1 = tmp_path / "01"
    s2 = tmp_path / "02"
    s3a = tmp_path / "03b"
    s3b = tmp_path / "03c"
    s3c = tmp_path / "03d"
    out = tmp_path / "04"

    write_test_tsv(
        s1 / "lemmas.tsv",
        "lemma\tin_morphynet\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tin_korba\tsource_count",
        [
            "abak\t0\t0\t1\t1\t0\t0\t2",
            "abaka\t0\t0\t1\t1\t0\t0\t2",
            "aczkolwiek\t0\t0\t1\t1\t1\t0\t3",
            "anarchokapitalizm\t1\t0\t1\t1\t0\t0\t3",
            "antybiga\t1\t0\t0\t0\t0\t0\t1",
            "bez\t0\t0\t1\t1\t1\t0\t3",
            "bezdomny\t1\t0\t1\t1\t1\t0\t4",
            "bezczynność\t1\t0\t1\t1\t1\t0\t4",
            "domowy\t1\t0\t1\t1\t1\t0\t4",
            "nie\t0\t0\t1\t1\t1\t0\t3",
            "o\t0\t0\t1\t1\t1\t0\t3",
            "słownik\t1\t0\t1\t1\t1\t0\t4",
            "szybki\t0\t0\t1\t1\t1\t0\t3",
            "szybko\t0\t0\t1\t1\t1\t0\t3",
        ],
    )
    write_test_tsv(
        s2 / "inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tin_korba\tsource_count\tnkjp1m_freq\ttags",
        [
            "abak\tabaka\t0\t1\t1\t0\t0\t2\t0\tsubst:pl:gen:f",
            "abs-em\tabs\t0\t1\t1\t1\t0\t3\t3\tsubst:sg:inst:m3",
            (
                "anarchokapitalizmu\tanarchokapitalizm\t0\t1\t1\t0\t0\t2\t0\t"
                "subst:sg:gen:m3"
            ),
            "bezczynności\tbezczynność\t0\t1\t1\t1\t0\t3\t7\tsubst:sg:gen:f",
            "czytałabym\tczytać\t0\t1\t1\t1\t0\t3\t42\tcond:sg:f:imperf:pri",
            "domowego\tdomowy\t0\t1\t1\t1\t0\t3\t12\tadj:sg:gen:m1:pos",
            "niebezdomnego\tbezdomny\t0\t1\t1\t1\t0\t3\t2\tadj:sg:gen:m1:pos",
            "słownikami\tsłownik\t0\t1\t1\t1\t0\t3\t5\tsubst:pl:inst:m3",
        ],
    )
    write_test_tsv(
        s2 / "proper_name_inflections.tsv",
        "word\tbase_lemma\tin_metamorphosis\tin_sgjp\tin_polimorf\t"
        "in_nkjp1m\tin_korba\tsource_count\tnkjp1m_freq\ttags",
        [
            "warszawy\twarszawa\t0\t1\t1\t1\t0\t3\t19\tsubst:sg:gen:f",
        ],
    )
    write_test_tsv(
        s2 / "identity_forms.tsv",
        "word\tin_metamorphosis\tin_sgjp\tin_polimorf\tin_nkjp1m\tin_korba\t"
        "source_count\tpos\tnkjp1m_freq\ttags",
        [
            "abak\t0\t1\t1\t0\t0\t2\tN\t0\tsubst:sg:nom:m3",
            "abaka\t0\t1\t1\t0\t0\t2\tN\t0\tsubst:sg:nom:f",
            "abs\t0\t1\t1\t1\t0\t3\tN\t1\tsubst:sg:nom:m3",
            "aczkolwiek\t0\t1\t1\t1\t0\t3\t\t9\tconj",
            "anarchokapitalizm\t0\t1\t1\t0\t0\t2\tN\t0\tsubst:sg:nom:m3",
            "bezczynność\t0\t1\t1\t1\t0\t3\tN\t4\tsubst:sg:nom:f",
            "bezdomny\t0\t1\t1\t1\t0\t3\tJ\t6\tadj:sg:nom:m1:pos",
            "czytać\t0\t1\t1\t1\t0\t3\tV\t11\tinf:imperf",
            "domowy\t0\t1\t1\t1\t0\t3\tJ\t8\tadj:sg:nom:m1:pos",
            "niebezdomnie\t0\t1\t1\t0\t0\t2\tR\t0\tadv:pos",
            "słownik\t0\t1\t1\t1\t0\t3\tN\t10\tsubst:sg:nom:m3",
            "szybko\t0\t1\t1\t1\t0\t3\tR\t25\tadv:pos",
            "warszawa\t0\t1\t1\t1\t0\t3\tproper\t30\tsubst:sg:nom:f",
        ],
    )
    write_test_tsv(
        s2 / "derivations.tsv",
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\t"
        "target_pos\tsources",
        [
            "anarchokapitalizm\tanarchokapital\tizm\tsuffix\tN\tN\tmorphynet",
            "antybiga\tbiga\tanty\tprefix\tN\tN\tmorphynet",
            "bezczynność\tczynność\tbez\tprefix\tN\tN\tmorphynet",
            "bezczynność\tbezczynny\tość\tsuffix\tJ\tN\tmorphynet",
            "bezdomny\tdomny\tbez\tprefix\tJ\tJ\tmorphynet",
            "domowy\tdom\towy\tsuffix\tN\tJ\tmorphynet",
            "słownik\tsłowo\tnik\tsuffix\tN\tN\tmorphynet",
        ],
    )
    write_test_tsv(
        s2 / "ambiguous.tsv",
        "word\tbase_lemma\tmorpheme\taffix_type\tsource_pos\t"
        "target_pos\tinflection_sources\tderivation_sources",
        [
            "kociak\tkot\tak\tsuffix\tN\tN\tsgjp\tmorphynet",
        ],
    )
    write_test_tsv(
        s3a / "prefix_segmentations.tsv",
        "word\tmorphs\tsources",
        [
            "antybiga\tanty+biga\tsgjp",
            "bezdomny\tbez+domny\tsgjp",
        ],
    )
    write_test_tsv(
        s3a / "suffix_segmentations.tsv",
        "word\tmorphs\tsources",
        [
            "anarchokapitalizm\tanarchokapital+izm\tsgjp",
            "domowy\tdom+owy\tsgjp",
            "kociak\tkoci+ak\tsgjp",
            "słownik\tsłow+nik\tsgjp",
        ],
    )
    write_test_tsv(
        s3a / "prefix_suffix_segmentations.tsv",
        "word\tmorphs\tsources",
        [
            "bezczynność\tbez+czynn+ość\tsgjp",
        ],
    )
    write_test_tsv(
        s3a / "no_cut.tsv",
        "word\tsources",
        ["abdruk\tsgjp"],
    )
    write_test_tsv(
        s3b / "compounds_o.tsv",
        "word\tbefore\tchain\tafter\tstems\tsources",
        [
            "anarchokapitalizm\t\tanarch+o+kapitalizm\t\t2\tsgjp",
            "autostop\t\taut+o+stop\t\t2\tsgjp",
        ],
    )
    write_test_tsv(
        s3c / "inflection_segmentations.tsv",
        "word\tbase_lemma\tprefix\tstem\tseparator\tending\tclitics\tmorphs",
        [
            "abak\tabak\t\tabak\t\t\t\tabak",
            "abak\tabaka\t\tabak\t\t\t\tabak",
            "abs-em\tabs\t\tabs\t-\tem\t\tabs+-+em",
            (
                "anarchokapitalizmu\tanarchokapitalizm\t\t"
                "anarchokapitalizm\t\tu\t\tanarchokapitalizm+u"
            ),
            "bezczynności\tbezczynność\t\tbezczynnośc\t\ti\t\tbezczynnośc+i",
            "czytałabym\tczytać\t\tczyt\t\tała\tby+m\tczyt+ała+by+m",
            "domowego\tdomowy\t\tdomow\t\tego\t\tdomow+ego",
            (
                "niebezdomnego\tbezdomny\tnie\tbezdomn\t\tego\t\tnie+bezdomn+ego"
            ),
            "słownikami\tsłownik\t\tsłownik\t\tami\t\tsłownik+ami",
        ],
    )
    write_test_tsv(
        s3c / "proper_inflection_segmentations.tsv",
        "word\tbase_lemma\tprefix\tstem\tseparator\tending\tclitics\tmorphs",
        [
            "warszawa\twarszawa\t\twarszaw\t\ta\t\twarszaw+a",
            "warszawy\twarszawa\t\twarszaw\t\ty\t\twarszaw+y",
        ],
    )
    write_test_tsv(
        s3c / "adverb_segmentations.tsv",
        "word\tbase_adj\tprefix\tstem\tsuffix\tmorphs\tpropagated_morphs",
        [
            (
                "niebezdomnie\tbezdomny\tnie\tbezdomn\tie\t"
                "nie+bezdomn+ie\tnie+bez+domn+ie"
            ),
            "szybko\tszybki\t\tszybk\to\tszybk+o\tszybk+o",
        ],
    )
    write_test_tsv(
        s3c / "uninflected_words.tsv",
        "word\tpos",
        ["aczkolwiek\t-"],
    )
    return MorphInventoryOptions(
        base_lemmas_dir=s1,
        word_relations_dir=s2,
        derivations_seg_dir=s3a,
        compounds_dir=s3b,
        inflections_seg_dir=s3c,
        output_dir=out,
        word_sample_modulus=1,
        stem_sample_modulus=1,
    )


SOURCE = "unisegments_metamorphosis"
TOLERANCE = 100


def record(
    form: str,
    lemma: str,
    text: str,
    groups: list[list[int]] | None,
) -> list[Entry]:
    """Build the Stage 00c rows of a manual record, one for a lemma."""
    morphs = tuple(
        Morph(
            "".join(form[i] for i in group), group[0], group[-1] + 1
        )._replace(span=tuple(group))
        for group in groups or []
    )
    return [
        Entry(
            form,
            lemma,
            segmentation=text.replace(" ", ""),
            inflection=((lemma,), 2, ""),
            analyses=(
                Analysis(
                    lemma, pos="NOUN", features=(Feature("Case", "Nom"),)
                ),
            ),
            morphs=morphs,
        )
    ]


def annotation(
    word: str,
    lemma: str,
    segments: tuple[str, ...],
    reason: str = "",
) -> Annotation:
    """Build an ``Annotation`` of the fixture source."""
    start = 0
    found = []
    for morph in segments:
        found.append(((start, start + len(morph)),))
        start += len(morph)
    return Annotation(
        SOURCE,
        word,
        (lemma,),
        "NOUN",
        "manual",
        "tester",
        "-",
        segments,
        tuple(found),
        (),
        reason,
    )


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read a TSV table as rows keyed by column name."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


FILE = "korba_xml.zip"
LAYERS = ("ann_morphosyntax", "ann_segmentation", "text")


def row(document: str, layer: str, number: int) -> dict[str, Any]:
    """Return a Stage 00a KORBA row of a ``document``."""
    return {
        "member": f"TEI/{document}/{layer}.xml",
        "layer": f"{layer}.xml",
        "node_path": "0/1",
        "tag": "seg",
        "id": f"{layer}-{number}",
        "record": {"tag": "seg", "attributes": {}},
        "dataset": "korba",
    }


ROWS = [
    row("a", "ann_morphosyntax", 1),
    row("a", "ann_morphosyntax", 2),
    row("a", "ann_segmentation", 1),
    row("a", "text", 1),
    row("b", "ann_morphosyntax", 3),
]


THREE = 3


def read_single_table(path: Path) -> dict[str, list[str]]:
    """Read a table keyed by its first column."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        cols[0]: cols[1:] for cols in (line.split("\t") for line in lines[1:])
    }


# Expected default thresholds of ``InflectionalSegmentationOptions``,
# pinned after REF-32 moved the ``DEFAULT_*`` constants to
# ``inflectional_segmentation/constants.py``; every sample modulus is
# the one of all the stages.
EXPECTED_DEFAULT_OPTIONS = {
    "min_prefix_lemmas": 3,
    "min_clitic_lemmas": 3,
    "min_stem_length": 2,
    "min_adverb_stem_length": 3,
    "segmentation_sample_modulus": SAMPLE_MODULUS,
    "proper_sample_modulus": SAMPLE_MODULUS,
    "propagated_sample_modulus": SAMPLE_MODULUS,
    "adverb_sample_modulus": SAMPLE_MODULUS,
    "uninflected_sample_modulus": SAMPLE_MODULUS,
    "alternation_sample_modulus": SAMPLE_MODULUS,
    "non_alpha_sample_modulus": SAMPLE_MODULUS,
}


GOLDEN = Path(__file__).with_name("golden.json")


def digest(path: Path) -> str:
    """Return the SHA-256 of ``path``, ignoring absolute paths."""
    data = path.read_bytes()
    if path.name == "SUMMARY.yaml":
        summary = load_yaml_mapping(data)
        # The only absolute path in any artifact.
        summary.get("upstream_stage", {}).pop("file", None)
        data = json.dumps(summary, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def set_compression(downloads_dir: Path, *, compressed: bool) -> None:
    """Compress or decompress the downloads in place."""
    for path in sorted(downloads_dir.rglob("*")):
        if not path.is_file() or path.suffix == ".zip":
            continue
        if (path.suffix == ".gz") == compressed:
            continue
        if compressed:
            target = path.with_name(f"{path.name}.gz")
            target.write_bytes(gzip.compress(path.read_bytes()))
        else:
            path.with_suffix("").write_bytes(
                gzip.decompress(path.read_bytes())
            )
        path.unlink()


EXPECTED_LCP = 3
EXPECTED_SAMPLE_ROWS = 1


def sample_words(path: Path, order: list[int]) -> list[str]:
    """Write ``order`` as sampled rows and return the sampled words."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path / "t.tsv", path / "sample_t.tsv"),
            ["word"],
            public_sources=SourceFlag.SGJP,
        )
        for i in order:
            writer.write((f"w{i}",), sampled=True, sources=SourceFlag.SGJP)
    assert writer.sample_rows <= MAX_SAMPLE_ROWS
    lines = (path / "sample_t.tsv").read_text(encoding="utf-8").splitlines()
    return [line.split("\t")[0] for line in lines[1:]]


def sample_after(path: Path, order: list[int]) -> tuple[int, set[str]]:
    """Write unsampled rows and return the topped-up sample."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path / "t.tsv", path / "sample_t.tsv"),
            ["word"],
            public_sources=SourceFlag.SGJP,
        )
        for i in order:
            writer.write((f"w{i}",), sampled=False, sources=SourceFlag.SGJP)
    lines = (path / "sample_t.tsv").read_text(encoding="utf-8").splitlines()
    return writer.sample_rows, {line.split("\t")[0] for line in lines[1:]}


USAGE_ERROR = 2


def parse_cli(
    argv: list[str],
) -> tuple[Callable[..., None], dict[str, Any]]:
    """Return the handler and the option objects ``argv`` selects.

    Options that ``argv`` leaves out are missing from the mapping, as
    the handlers then build their defaults themselves.
    """
    handler, bound, _ = app.parse_args(argv, exit_on_error=False)
    return cast("Callable[..., None]", handler), dict(bound.arguments)


def tok(form: str, base: str, ctag: str) -> str:
    """Return the XML of an analysed token."""
    return (
        f"<tok>\n <orth>{form}</orth>\n"
        f'<lex disamb="1"><base>{base}</base><ctag>{ctag}</ctag></lex>\n'
        "</tok>\n"
    )


def ccpl_recovery_forms(found: list[Found]) -> list[str]:
    """Return the forms of the recovered tokens."""
    return [item.token["orth"] for item in found]


PRAET = "praet:sg:f:perf"
AGLT = "aglt:sg:pri:imperf:nwok"
Token = tuple[str, str, str]
JSON_COLUMNS = {*TOKEN_ROWS.columns, *TOKEN_ROWS.positions}


def token_node(form: str, base: str, ctag: str) -> dict[str, Any]:
    """Return the JSON of a ``tok`` with one analysis."""
    return {
        "tag": "tok",
        "children": [
            {"tag": "orth", "text": form},
            {
                "tag": "lex",
                "attributes": {"disamb": "1"},
                "children": [
                    {"tag": "base", "text": base},
                    {"tag": "ctag", "text": ctag},
                ],
            },
        ],
    }


def ccpl_merge_sentence(
    tokens: list[Token], joined: set[int]
) -> dict[str, str]:
    """Return a sentence with an ``ns`` after the tokens ``joined``."""
    children: list[dict[str, Any]] = []
    for number, (form, base, ctag) in enumerate(tokens):
        children.append(token_node(form, base, ctag))
        if number in joined:
            children.append({"tag": "ns"})
    sentence = {
        "tag": "sentence",
        "attributes": {"id": "s1"},
        "children": children,
    }
    return {"id": "s1", "record": json.dumps(sentence), "dataset": "ccpl"}


def merge(tokens: list[Token], joined: set[int]) -> list[dict[str, Any]]:
    """Return the rows of tokens of the sentence, decoded."""
    sentence_row = split_record(ccpl_merge_sentence(tokens, joined))
    rows = TOKEN_ROWS.explode(sentence_row, 1)
    return [
        {
            name: json.loads(value) if name in JSON_COLUMNS else value
            for name, value in token_row.items()
        }
        for token_row in rows
    ]


def ccpl_merge_forms(rows: list[dict[str, Any]]) -> list[str]:
    """Return the forms of the rows."""
    return [token_row["orth"] for token_row in rows]


UNCHANGED: list[tuple[str, list[Token], set[int]]] = [
    (
        "the number of the verb and the agglutinant differ",
        [("kupili", "kupić", "praet:pl:m1:perf"), ("m", "być", AGLT)],
        {0},
    ),
    (
        "a space follows the verb",
        [("kupiła", "kupić", PRAET), ("m", "być", AGLT)],
        set(),
    ),
    (
        "by is a complementizer",
        [("kupiła", "kupić", PRAET), ("by", "by", "comp")],
        {0},
    ),
    (
        "winien is not a praet",
        [("winien", "winien", "winien:sg:m1:imperf"), ("em", "być", AGLT)],
        {0},
    ),
    (
        "the tag of the verb is bare",
        [("kupiła", "kupić", "praet"), ("m", "być", AGLT)],
        {0},
    ),
    (
        "the agglutinant is not być",
        [("kupiła", "kupić", PRAET), ("m", "mieć", AGLT)],
        {0},
    ),
    (
        "the form of the agglutinant does not fit its tag",
        [
            ("kupiła", "kupić", PRAET),
            ("ś", "być", "aglt:sg:pri:imperf:nwok"),
        ],
        {0},
    ),
    (
        "the form is not an agglutinant",
        [("kupiła", "kupić", PRAET), ("x", "być", AGLT)],
        {0},
    ),
    (
        "the second token is not an agglutinant",
        [("kupiła", "kupić", PRAET), ("dom", "dom", "subst:sg:nom:m3")],
        {0},
    ),
    (
        "the particle is followed by an agglutinant that disagrees",
        [
            ("chciał", "chcieć", "praet:sg:m1:imperf"),
            ("by", "by", "qub"),
            ("śmy", "być", "aglt:pl:pri:imperf:nwok"),
        ],
        {0, 1},
    ),
    (
        "the verb is the last token",
        [("m", "być", AGLT), ("kupiła", "kupić", PRAET)],
        {1},
    ),
]


def create_fixture_sources(root: Path) -> tuple[Path, Path]:
    """Create the fixture sources and downloads directories."""
    sources_dir = root / "sources"
    downloads_dir = root / "downloads"

    (sources_dir / "lexical" / "morphynet").mkdir(parents=True)
    (
        sources_dir / "lexical" / "morphynet" / "pol.derivational.v1.tsv"
    ).write_text(
        "słowo\tsłownik\tN\tN\tnik\tsuffix\n"
        "Dom\tDomek\tN\tN\tek\tsuffix\n"
        "pisać\tpisanie\tV\tN\tnie\tsuffix\n"
        "bić\tbicie\tV\tN\tcie\tsuffix\n"
        "bić\tbicie\tV\tN\tie\tsuffix\n"
        "dołek\tdołeczek\tN\tN\teczek\tsuffix\n"
        "dołek\tdołeczek\tN\tN\tek\tsuffix\n"
        "badać\tbadany\tV\tU\tany\tsuffix\n"
        "badać\tbadany\tV\tN\tany\tsuffix\n"
        "bednarz\tbednarski\tN\tJ\tski\tsuffix\n"
        "bednarz\tbednarski\tN\tN\tski\tsuffix\n"
        "*kъrčь\t-anka\tN\tN\tka\tsuffix\n"
        "слово\t#tag\tN\tN\tg\tsuffix\n"
        "σκοπέω\t+że\tV\tN\tże\tsuffix\n",
        encoding="utf-8",
    )

    (sources_dir / "lexical" / "unisegments_metamorphosis").mkdir(parents=True)
    (
        sources_dir
        / "lexical"
        / "unisegments_metamorphosis"
        / "pol-Metamorphosis.useg"
    ).write_text(
        "chciałabym\tchcieć|by|być\tVERB|AUX|AUX\tchci + a\t{}\n"
        "słowem\tsłowo\tNOUN\tsłow + em\t"
        '{"annot_name": "fixture", "segmentation": '
        '[{"span": [0, 1, 2, 3]}, {"span": [4, 5]}]}\n',
        encoding="utf-8",
    )

    (downloads_dir / "lexical" / "sgjp").mkdir(parents=True)
    (downloads_dir / "lexical" / "sgjp" / "sgjp-20261115.tab").write_text(
        "#!DICT-ID test\n"
        "#<COPYRIGHT>\n"
        "Copyright notice line\n"
        "#</COPYRIGHT>\n"
        "słowa\tsłowo:s1\tsubst:pl:nom:n:ncol\t\t\n"
        "słownika\tsłownik\tsubst:sg:gen:m3\t\t\n"
        "pisanie\tpisać\tger:sg:nom:n:imperf:aff\t\t\n"
        "bicie\tbić\tger:sg:nom:n:imperf:aff\t\t\n"
        "badany\tbadać\tppas:sg:nom:m1:imperf:aff\t\t\n"
        "mamy\tmama\tsubst:pl:nom:f\t\t\n"
        "mamy\tmieć\tfin:pl:pri:imperf\t\t\n"
        "Dom\tdom\tsubst:sg:nom:m3\t\t\n",
        encoding="utf-8",
    )

    (downloads_dir / "lexical" / "polimorf").mkdir(parents=True)
    with gzip.open(
        downloads_dir / "lexical" / "polimorf" / "polimorf-20261115.tab.gz",
        "wt",
        encoding="utf-8",
    ) as gz:
        gz.write(
            "#<COPYRIGHT>\nNotice\n#</COPYRIGHT>\n"
            "słowa\tsłowo\tsubst:pl:nom:n:ncol\t\t\n"
            "ekstry\tekstra\tadj\t\t\n"
        )

    (downloads_dir / "lexical" / "nkjp1m").mkdir(parents=True)
    for split, tokens, lemmas in (
        (
            "train",
            ["Dom", ",", "123", "słowa", "10-tą", "μm", "(c)maćka"],
            ["dom", ",", "123", "słowo", "10", "dom", "(c)maciek"],
        ),
        ("dev", ["chciałabym", "że", "że"], ["chcieć", "+ż", "że"]),
        ("test", ["tylkoforma"], ["tylkolemat"]),
    ):
        (
            downloads_dir / "lexical" / "nkjp1m" / f"nkjp1m_{split}.jsonl"
        ).write_text(
            json.dumps({"tokens": tokens, "lemmas": lemmas}) + "\n",
            encoding="utf-8",
        )

    (downloads_dir / "lexical" / "korba").mkdir(parents=True)
    with zipfile.ZipFile(
        downloads_dir / "lexical" / "korba" / "korba_xml.zip", "w"
    ) as archive:
        archive.writestr(
            "TEI/TEI_korba1/Doc1/ann_morphosyntax.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<teiCorpus xmlns="http://www.tei-c.org/ns/1.0">'
            "<TEI><text><body><p><s>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>słowa</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>słowo</string></f>'
            '<f name="ctag"><symbol value="subst"/></f>'
            '<f name="msd"><symbol xml:id="m1" value="pl:nom:n:ncol"/></f>'
            "</fs></f>"
            '<f name="disamb"><fs type="tool_report">'
            '<f name="choice" fVal="#m1"/>'
            "</fs></f>"
            "</fs></seg>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>bydź</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>być</string></f>'
            '<f name="ctag"><symbol value="inf"/></f>'
            '<f name="msd"><symbol xml:id="m2" value="imperf"/></f>'
            "</fs></f>"
            '<f name="disamb"><fs type="tool_report">'
            '<f name="choice" fVal="#m2"/>'
            "</fs></f>"
            "</fs></seg>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>pominięte</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>pominąć</string></f>'
            '<f name="ctag"><symbol value="ppas"/></f>'
            '<f name="msd"><symbol xml:id="m3" value="sg:nom:n"/></f>'
            "</fs></f>"
            "</fs></seg>"
            "</s></p></body></text></TEI></teiCorpus>",
        )
        archive.writestr(
            "TEI/TEI_korba2/Doc2/ann_morphosyntax.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<teiCorpus xmlns="http://www.tei-c.org/ns/1.0">'
            "<TEI><text><body><p><s>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>azali</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>azali</string></f>'
            '<f name="ctag"><symbol value="part"/></f>'
            '<f name="msd"><symbol xml:id="m4" value=""/></f>'
            "</fs></f>"
            '<f name="disamb"><fs type="tool_report">'
            '<f name="choice" fVal="#m4"/>'
            "</fs></f>"
            "</fs></seg>"
            "</s></p></body></text></TEI></teiCorpus>",
        )

    (downloads_dir / "lexical" / "polish_wfn").mkdir(parents=True)
    with zipfile.ZipFile(
        downloads_dir / "lexical" / "polish_wfn" / "polish-wfn-0.5.zip", "w"
    ) as archive:
        archive.writestr(
            "polish-wfn-0.5/polish-wfn.tsv",
            "0\tdom\tdom\t\t\n1\tdomek\tdomek\t\t0\n2\tmama\tmama\t\t0\n",
        )

    (sources_dir / "lexical" / "wiktionary_prefixes").mkdir(parents=True)
    (
        sources_dir / "lexical" / "wiktionary_prefixes" / "prefixes.tsv"
    ).write_text("prefix\tsources\texamples\narcy\ten\t-\n", encoding="utf-8")

    (sources_dir / "lexical" / "wiktionary_suffixes").mkdir(parents=True)
    (
        sources_dir / "lexical" / "wiktionary_suffixes" / "suffixes.tsv"
    ).write_text(
        "suffix\tsources\tkind\texamples\nyszcze\ten\tsuffix\t-\n",
        encoding="utf-8",
    )

    for source_id, names, storage in (
        ("wiktionary_suffixes", ["suffixes.tsv"], "git"),
        ("wiktionary_prefixes", ["prefixes.tsv"], "git"),
        ("polish_wfn", ["polish-wfn-0.5.zip"], "external"),
        ("morphynet", ["pol.derivational.v1.tsv"], "git"),
        ("unisegments_metamorphosis", ["pol-Metamorphosis.useg"], "git"),
        ("sgjp", ["sgjp-20261115.tab.gz"], "external"),
        ("polimorf", ["polimorf-20261115.tab.gz"], "external"),
        (
            "nkjp1m",
            [f"nkjp1m_{s}.jsonl.gz" for s in ("train", "dev", "test")],
            "external",
        ),
        ("korba", ["korba_xml.zip"], "external"),
    ):
        directory = sources_dir / "lexical" / source_id
        write_manifest(directory, names, storage)

    return sources_dir, downloads_dir


def write_manifest(directory: Path, names: list[str], storage: str) -> None:
    """Write a ``SOURCE.yaml`` that declares ``names``."""
    directory.mkdir(parents=True, exist_ok=True)
    files = [
        {
            "path": name,
            "storage": storage,
            "url": f"https://example.test/{name}",
            "sha256": "0" * 64,
        }
        for name in names
    ]
    source_manifest = {
        "id": directory.name,
        "name": directory.name,
        "license": {
            "spdx": "CC-BY-NC-SA-3.0"
            if directory.name == "polish_wfn"
            else "CC-BY-4.0"
        },
        "files": files,
    }
    (directory / "SOURCE.yaml").write_text(
        dump_yaml(source_manifest), encoding="utf-8"
    )


def read_pair_table(path: Path) -> dict[tuple[str, str], list[str]]:
    """Read a table keyed by its first two columns."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        (cols[0], cols[1]): cols[2:]
        for cols in (line.split("\t") for line in lines[1:])
    }


def assert_deferred_rows(
    morph_rows: dict[tuple[str, str], list[str]],
    pos_rows: dict[tuple[str, str], list[str]],
    deriv_rows: dict[tuple[str, str], list[str]],
    ambig_rows: dict[tuple[str, str], list[str]],
) -> None:
    """Assert the rows of the deferred and ambiguous tables."""
    assert ("dołeczek", "dołek") not in deriv_rows
    assert ("bednarski", "bednarz") not in deriv_rows
    assert ambig_rows[("bicie", "bić")] == [
        "cie",
        "suffix",
        "V",
        "N",
        "sgjp",
        "morphynet",
    ]
    assert ambig_rows[("badany", "badać")] == [
        "any",
        "suffix",
        "V",
        "N",
        "sgjp",
        "morphynet",
    ]
    assert morph_rows[("dołeczek", "dołek")] == [
        "derivations",
        "eczek,ek",
        "suffix",
        "N",
        "N",
        "",
        "morphynet",
    ]
    assert pos_rows[("bednarski", "bednarz")] == [
        "derivations",
        "ski",
        "suffix",
        "N",
        "J,N",
        "",
        "morphynet",
    ]


def assert_stage02_summary(
    summary_path: Path,
    counts: dict[str, int],
) -> None:
    """Assert the counts in the Stage 02 summary."""
    summary = load_yaml_mapping(summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "02_word_relations"
    assert summary["upstream_stage"]["stage"] == "01_words"
    assert summary["tables"]["inflections"]["rows"] == counts["infl"]
    assert (
        summary["tables"]["proper_name_inflections"]["rows"]
        == counts["proper_active"]
    )
    assert summary["tables"]["identity_forms"]["rows"] == counts["ident"]
    assert (
        summary["tables"]["identity_forms"]["isolated_without_other_relations"]
        == 1
    )
    assert summary["tables"]["identity_forms"]["also_in_relations"] == 1
    assert summary["tables"]["derivations"]["rows"] == counts["deriv"]
    assert summary["tables"]["ambiguous"]["rows"] == counts["ambig"]
    deferred_rules = summary["deferred"]["rules"]
    assert deferred_rules[0]["deferred_count"] == counts["proper"]
    assert deferred_rules[1]["deferred_count"] == counts["archaic"]
    assert deferred_rules[2]["deferred_count"] == counts["dialect"]
    assert deferred_rules[3]["deferred_count"] == counts["rare"]
    assert deferred_rules[4]["deferred_count"] == counts["polimorf"]
    linguistic_rules = summary["linguistic"]["rules"]
    assert linguistic_rules[0]["rows"] == counts["morph"]
    assert linguistic_rules[1]["rows"] == counts["pos"]
    assert linguistic_rules[2]["rows"] == counts["multi"]
    assert linguistic_rules[2]["unique_words"] == counts["multi_words"]


def snapshot(directory: Path) -> dict[str, bytes]:
    """Map every file under ``directory`` to its bytes."""
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


CASES = [
    ("Dom", "dom"),
    ("  dom  ", "dom"),
    ("do­mu", "domu"),
    ("do\u200bmu", "domu"),
    ("do\tmu", "do mu"),
    ("do\nmu", "do mu"),
    ("dom?", "dom"),
    ("dom{{ref}}", "dom"),
    ("i/lub", "i/lub"),
    ("lub/", "lub"),
    ("c+a", "c+a"),
    ("a|b", "a|b"),
    ("", ""),
    ("   ", ""),
    ("123", ""),
    ("-", ""),
    ("ó", "ó"),
    ("ó", "ó"),
    ("Ó", "ó"),
    ("İ", "i̇"),
]


def keys_of_entries(raw: str) -> dict[str, set[str]]:
    """Return the keys each stage derives from one raw form."""
    facts: defaultdict[str, set[tuple[str, str]]] = defaultdict(set)
    words_record(Entry(raw, raw), "test", facts, Counter())
    words = {
        word for word, found in facts.items() if ("sources", "test") in found
    }
    relation = {word for word, _, _ in entry_relations(Entry(raw, "zzz"))}
    WORKER_STATE["allowed"] = frozenset({"zzz"})

    def reader() -> Iterator[RichRecord]:
        """Yield one record for the raw form under test."""
        yield raw, ["zzz"], 0, ""

    _, kept, _, _, rejected = collect_pairs((SourceFlag.SGJP, reader))
    pairs = {word for word, _ in (*kept, *rejected)}
    derivations, rejected_derivations = load_morphynet_derivations(
        [("zzz", raw, "N", "N", "x", "prefix")],
        frozenset({"zzz", canonical_word(raw)}),
    )
    morphynet_words = {
        word for word, _ in (*derivations, *rejected_derivations)
    }
    return {
        "words": words,
        "relations": relation,
        "pairs": pairs,
        "morphynet": morphynet_words,
    }


def pairs_of(
    lemmas: list[str], allowed: set[str]
) -> tuple[dict[tuple[str, str], int], set[tuple[str, str]]]:
    """Collect the pairs of one form with ``lemmas``."""
    WORKER_STATE["allowed"] = frozenset(allowed)

    def reader() -> Iterator[RichRecord]:
        """Yield one record pairing the form with the lemmas."""
        yield "Chciałabym", lemmas, 1, ""

    _, kept, _, _, rejected = collect_pairs((SourceFlag.SGJP, reader))
    return kept, rejected


def _build_full_fixture(tmp_path: Path) -> tuple[Path, Path]:
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stages_dir = tmp_path / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            stages_dir=stages_dir,
            from_stage="00a",
            to_stage="04",
            workers=1,
            source_ids=None,
        )
    )
    return sources_dir, stages_dir


def export_nkjp(
    tmp_path: Path,
    sentences: list[dict[str, Any]] | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Run Stage 00b over NKJP1M ``sentences``."""
    if sentences is None:
        sentences = [
            {
                "cposes": ["N", "V"],
                "lemmas": ["kot", "spać"],
                "nps": [False, True],
                "poses": ["subst", "fin"],
                "tags": ["subst:sg:nom:m1", "fin:sg:ter:imperf"],
                "tokens": ["Kot", "śpi"],
                "split": "train",
                "dataset": "nkjp1m",
            },
            {
                "cposes": ["N"],
                "lemmas": ["pies"],
                "nps": [False],
                "poses": ["subst"],
                "tags": ["subst:sg:nom:m1"],
                "tokens": ["Pies"],
                "split": "test",
                "dataset": "nkjp1m",
            },
        ]
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "lexical" / "nkjp1m", ["a.jsonl"], "git")
    write_nkjp(tmp_path / "raw", sentences)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources_dir,
            output_dir=tmp_path / "words",
            sources=("nkjp1m",),
        )
    )
    directory = result.summary_path.parent
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    return directory, summary["tables"]["nkjp1m"]


def korba_export(
    tmp_path: Path, rows: list[dict[str, Any]]
) -> tuple[Path, Any]:
    """Run Stage 00b over KORBA ``rows``."""
    raw = tmp_path / "raw"
    path = raw / "korba" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    table = {
        "path": path.relative_to(raw).as_posix(),
        "columns": list(rows[0]),
        "json_columns": ["record"],
    }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"korba": {FILE: {"records": table}}}}),
        encoding="utf-8",
    )
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "lexical" / "korba", [FILE], "git")
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources_dir,
            output_dir=tmp_path / "words",
            sources=("korba",),
        )
    )
    directory = result.summary_path.parent
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    return directory, summary["tables"]["korba"]


def assert_staged(reader: Reader, tmp_path: Path) -> list[Entry]:
    """Check that the staged reader gives the same entries."""
    expected = list(reader.read())
    sources_dir = tmp_path / "staged_sources"
    directory = sources_dir / "lexical" / reader.source_id
    directory.mkdir(parents=True)
    files = [path.name for path in reader.paths]
    for path in reader.paths:
        shutil.copyfile(path, directory / path.name)
    password = tmp_path / "password.txt"
    if password.exists():
        shutil.copyfile(password, directory / password.name)
    write_manifest(directory, files, "git")
    raw = tmp_path / "raw"
    native = tmp_path / "native"
    export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources_dir,
            output_dir=raw,
            workers=1,
            source_ids=frozenset({reader.source_id}),
        )
    )
    export_source_words(
        SourceWordsOptions(
            sources_dir=sources_dir, raw_dir=raw, output_dir=native
        )
    )
    summary = load_yaml_mapping((native / "SUMMARY.yaml").read_text("utf-8"))
    extracted = tmp_path / "extracted"
    extracted.mkdir()
    words = extract_words(
        RawSource(
            native, reader.source_id, summary["tables"][reader.source_id]
        ),
        extracted,
    )
    actual = list(normalize_words(reader.source_id, words))
    # The legacy readers know only the flat fields, and no row that is
    # neither a word nor a link (an affix, a synset, a sense relation).
    flat = Entry._fields.index("homonym") + 1
    kept = [entry for entry in expected if entry.form or entry.links]
    assert [
        entry[:flat] for entry, _ in actual if entry.form or entry.links
    ] == [entry[:flat] for entry in kept]
    assert all(meta["source_table"] for _, meta in actual)
    rich = (Entry._field_defaults[name] for name in Entry._fields[flat:])
    tail = tuple(rich)
    return [Entry._make((*entry[:flat], *tail)) for entry in kept]


def read(source_id: str, tmp_path: Path, *contents: str) -> list[Entry]:
    """Read the entries of ``source_id`` from the given ``contents``."""
    reader_cls = get_reader(source_id)
    paths = []
    for name, content in zip(reader_cls.files, contents, strict=True):
        paths.append(tmp_path / name)
        paths[-1].write_text(content, encoding="utf-8")
    return assert_staged(reader_cls(tuple(paths)), tmp_path)
