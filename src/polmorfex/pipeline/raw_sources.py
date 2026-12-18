"""Export source-native data before any linguistic normalization."""

import base64
import csv
import gzip
import html
import io
import json
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    SampledTsvWriter,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
    RAW_SOURCES_DIRNAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.parsed_sources import _escape
from polmorfex.readers import MTG_ENTRY, json_values
from polmorfex.readers.lexical import WFN_MEMBER
from polmorfex.sources import (
    compute_sha256,
    discover_manifests,
    resolve_file_path,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

_SAMPLE_MODULUS = 3000
_KORBA_RECORD_MODULUS = 20000
_LEXICON_DEPTH = 2
_LEXICON_RECORD_DEPTH = 3
_MORFEUSZ_REQUIRED_COLUMNS = 2
_MORFEUSZ_COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier")
_HEADERLESS = {
    "morphynet": (
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
    ),
    "unisegments_metamorphosis": (
        "form",
        "lemma",
        "upos",
        "segmentation",
        "annotation_json",
    ),
    "sgjp": _MORFEUSZ_COLUMNS,
    "polimorf": _MORFEUSZ_COLUMNS,
}
_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


@dataclass(frozen=True, slots=True)
class RawSourcesOptions:
    """Paths and concurrency for Stage 00a."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_RAW_SOURCES_DIR
    workers: int | None = None
    source_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class RawSourcesResult:
    """Summary of the source-native exports."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class _Input:
    source: str
    declared_path: str
    path: Path
    declared_sha256: str | None


class _Tables:
    """Write native tables and their licensed samples for one input."""

    def __init__(
        self, stack: ExitStack, directory: Path, source: str, *, public: bool
    ) -> None:
        self.stack = stack
        self.directory = directory
        self.source = source
        self.public = public
        self.tables: dict[str, SampledTsvWriter] = {}

    def table(self, name: str, columns: Sequence[str]) -> SampledTsvWriter:
        if name not in self.tables:
            path = self.directory / f"{name}.tsv"
            self.tables[name] = SampledTsvWriter(
                self.stack,
                (path, sample_path_of(path)),
                (*columns, "dataset"),
                public_sources=0,
            )
        return self.tables[name]

    def write(self, table: SampledTsvWriter, cells: Sequence[str]) -> None:
        values = (*cells, self.source)
        public = None
        if self.public:
            public = list(values)
            if len(table.sample_columns) > len(values):
                public.append(self.source)
        modulus = (
            _KORBA_RECORD_MODULUS
            if self.source == "korba" and table is self.tables.get("records")
            else _SAMPLE_MODULUS
        )
        table.write_public(
            values,
            public,
            sampled=in_canary_sample(str(table.rows), modulus),
        )

    def text(self, table: SampledTsvWriter, cells: Iterable[str]) -> None:
        self.write(table, tuple(map(_escape, cells)))


def _json(value: object) -> str:
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), default=str
    )


def _tabular(
    tables: _Tables,
    lines: Iterable[str],
    columns: tuple[str, ...] | None = None,
) -> None:
    iterator = iter(lines)
    if columns is None:
        columns = tuple(split_tsv_line(next(iterator)))
    table = tables.table("records", columns)
    in_copyright = False
    for number, line in enumerate(iterator, start=1):
        text = line.rstrip("\r\n")
        if text.startswith("#<COPYRIGHT>"):
            in_copyright = True
        if tables.source in {"sgjp", "polimorf"} and (
            in_copyright or text.startswith("#") or not text.strip()
        ):
            comments = tables.table("comments", ("line", "text"))
            tables.text(comments, (str(number), text))
            if text.startswith("#</COPYRIGHT>"):
                in_copyright = False
            continue
        cells = text.split("\t")
        if (
            tables.source in {"sgjp", "polimorf"}
            and len(cells) >= _MORFEUSZ_REQUIRED_COLUMNS
        ):
            cells.extend([""] * (len(columns) - len(cells)))
        if len(cells) != len(columns):
            msg = (
                f"Unexpected column count in {tables.directory}, line {number}"
            )
            raise ValueError(msg)
        tables.text(table, cells)


def _json_records(path: Path) -> Iterator[dict[str, Any]]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)
    else:
        yield from json_values(path)


def _json_table(
    tables: _Tables, records: Iterable[dict[str, Any]], columns: Sequence[str]
) -> None:
    table = tables.table("records", columns)
    for record in records:
        tables.write(
            table,
            tuple(
                _json(record[key]) if key in record else "" for key in columns
            ),
        )


def _export_json(tables: _Tables, path: Path) -> None:
    columns = tuple(
        sorted({key for record in _json_records(path) for key in record})
    )
    _json_table(tables, _json_records(path), columns)
    if tables.source == "psychatog_mtg_slang":
        paragraphs = tables.table(
            "paragraphs", ("page_id", "paragraph", "html", "text", "strong")
        )
        for record in _json_records(path):
            body = record["content"]["rendered"]
            for number, block in enumerate(
                re.findall(
                    r"<p\b[^>]*>.*?</p>", body, re.DOTALL | re.IGNORECASE
                ),
                start=1,
            ):
                text = html.unescape(re.sub(r"<[^>]+>", "", block))
                bold = re.findall(
                    r"<strong\b[^>]*>(.*?)</strong>",
                    block,
                    re.DOTALL | re.IGNORECASE,
                )
                tables.write(
                    paragraphs,
                    (
                        str(record.get("id", "")),
                        str(number),
                        _escape(block),
                        _escape(text),
                        _json(bold),
                    ),
                )


def _export_parquet(tables: _Tables, path: Path) -> None:
    import pyarrow.parquet as pq  # noqa: PLC0415

    parquet = pq.ParquetFile(path)
    columns = tuple(parquet.schema_arrow.names)
    _json_table(
        tables,
        (
            record
            for batch in parquet.iter_batches()
            for record in batch.to_pylist()
        ),
        columns,
    )
    meta = tables.table("schema", ("field", "type", "nullable"))
    for field in parquet.schema_arrow:
        tables.text(meta, (field.name, str(field.type), str(field.nullable)))
    metadata = tables.table("metadata", ("key", "value_base64"))
    for key, value in (parquet.metadata.metadata or {}).items():
        tables.text(
            metadata,
            (key.decode("utf-8"), base64.b64encode(value).decode("ascii")),
        )


def _text_lines(tables: _Tables, lines: Iterable[str]) -> None:
    table = tables.table("lines", ("line", "text"))
    for number, line in enumerate(lines, start=1):
        tables.text(table, (str(number), line.rstrip("\r\n")))


def _export_text(tables: _Tables, path: Path) -> None:
    with path.open(encoding="utf-8") as handle:
        _text_lines(tables, handle)
    if tables.source == "mtg_sociolect_wojcik":
        text = path.read_text(encoding="utf-8")
        entries = list(MTG_ENTRY.finditer(text))
        table = tables.table(
            "dictionary_entries", ("headword", "header", "entry_text")
        )
        for number, entry in enumerate(entries):
            end = (
                entries[number + 1].start()
                if number + 1 < len(entries)
                else len(text)
            )
            header = entry.group().removesuffix("\u2018").rstrip()
            tables.text(
                table,
                (
                    header.split(maxsplit=1)[0],
                    header,
                    text[entry.start() : end],
                ),
            )


def _pdf_command(command: str, args: list[str]) -> str:
    executable = shutil.which(command)
    if executable is None:
        msg = f"Stage 00a requires Poppler ({command}) to extract PDFs"
        raise FileNotFoundError(msg)
    return subprocess.run(  # noqa: S603
        [executable, *args], check=True, capture_output=True, encoding="utf-8"
    ).stdout


def _export_pdf(tables: _Tables, path: Path) -> None:
    text = _pdf_command(
        "pdftotext", ["-layout", "-enc", "UTF-8", str(path), "-"]
    )
    table = tables.table("page_lines", ("page", "line", "text"))
    for page, page_text in enumerate(
        text.removesuffix("\f").split("\f"), start=1
    ):
        for number, line in enumerate(page_text.splitlines(), start=1):
            tables.text(table, (str(page), str(number), line))
    info = tables.table("metadata", ("field", "value"))
    for line in _pdf_command("pdfinfo", ["-isodates", str(path)]).splitlines():
        key, _, value = line.partition(":")
        tables.text(info, (key, value.strip()))


def _xml_name(element: ET.Element) -> str:
    tag: object = element.tag
    if isinstance(tag, str):
        return tag
    return "#comment" if tag is ET.Comment else "#processing_instruction"


def _tag(element: ET.Element) -> str:
    return _xml_name(element).rsplit("}", 1)[-1]


def _xml_data(
    element: ET.Element,
    records: list[tuple[str, ET.Element]] | None = None,
    split: str = "",
    path: str = "0",
) -> dict[str, object]:
    result: dict[str, object] = {"tag": _xml_name(element)}
    if element.attrib:
        result["attributes"] = element.attrib
    if element.text is not None:
        result["text"] = element.text
    if element.tail is not None:
        result["tail"] = element.tail
    if len(element):
        children: list[dict[str, object]] = []
        for number, child in enumerate(element):
            child_path = f"{path}/{number}"
            if records is not None and _tag(child) == split:
                records.append((child_path, child))
                children.append({"record_path": child_path})
            else:
                children.append(_xml_data(child, records, split, child_path))
        result["children"] = children
    return result


def _export_xml_archive(tables: _Tables, archive: zipfile.ZipFile) -> None:
    docs = tables.table(
        "documents", ("member", "layer", "document", "parse_error", "raw_xml")
    )
    records = tables.table(
        "records", ("member", "layer", "node_path", "tag", "id", "record")
    )
    for member in archive.infolist():
        if member.is_dir() or member.filename.startswith("__MACOSX/"):
            continue
        layer = (
            Path(member.filename).name if tables.source == "korba" else "ccl"
        )
        data = archive.read(member)
        try:
            root = ET.fromstring(  # noqa: S314
                data,
                parser=ET.XMLParser(  # noqa: S314
                    target=ET.TreeBuilder(
                        insert_comments=True, insert_pis=True
                    )
                ),
            )
        except ET.ParseError as exc:
            tables.text(
                docs,
                (member.filename, layer, "", str(exc), data.decode("utf-8")),
            )
            continue
        split = {
            "ann_morphosyntax.xml": "seg",
            "ann_segmentation.xml": "seg",
            "text.xml": "ab",
            "ccl": "sentence",
        }.get(layer, "")
        found: list[tuple[str, ET.Element]] = []
        document = _xml_data(root, found, split)
        tables.write(
            docs, (_escape(member.filename), layer, _json(document), "", "")
        )
        for path, element in found:
            tables.write(
                records,
                (
                    _escape(member.filename),
                    layer,
                    path,
                    _tag(element),
                    _escape(element.get(_XML_ID, element.get("id", ""))),
                    _json(_xml_data(element)),
                ),
            )


def _export_wordnet(tables: _Tables, path: Path) -> None:
    entries = tables.table(
        "lexical_entries",
        (
            "lexicon",
            "position",
            "id",
            "written_form",
            "part_of_speech",
            "record",
        ),
    )
    synsets = tables.table("synsets", ("lexicon", "position", "id", "record"))
    other = tables.table("metadata", ("lexicon", "position", "tag", "record"))
    stack: list[ET.Element] = []
    lexicon = ""
    position = 0
    with gzip.open(path, "rb") as handle:
        for event, elem in ET.iterparse(handle, events=("start", "end")):  # noqa: S314
            if event == "start":
                stack.append(elem)
                if _tag(elem) == "Lexicon":
                    lexicon = elem.get("id", "")
                    position = 0
                continue
            if len(stack) == _LEXICON_RECORD_DEPTH:
                tag = _tag(elem)
                position += 1
                base = (
                    _escape(lexicon),
                    str(position),
                    _escape(elem.get("id", "")),
                )
                payload = _json(_xml_data(elem))
                if tag == "LexicalEntry":
                    lemma = elem.find("Lemma")
                    written = (
                        lemma.get("writtenForm", "")
                        if lemma is not None
                        else ""
                    )
                    pos = (
                        lemma.get("partOfSpeech", "")
                        if lemma is not None
                        else ""
                    )
                    tables.write(
                        entries,
                        (*base, _escape(written), _escape(pos), payload),
                    )
                elif tag == "Synset":
                    tables.write(synsets, (*base, payload))
                else:
                    tables.write(
                        other, (_escape(lexicon), str(position), tag, payload)
                    )
                stack[-2].remove(elem)
            elif len(stack) <= _LEXICON_DEPTH:
                tables.write(
                    other,
                    (_escape(lexicon), "", _tag(elem), _json(_xml_data(elem))),
                )
                if len(stack) == _LEXICON_DEPTH:
                    stack[-2].remove(elem)
            stack.pop()


def _export_zip(tables: _Tables, path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        if tables.source in {"ccpl", "korba"}:
            _export_xml_archive(tables, archive)
        elif tables.source == "polish_wfn":
            docs = tables.table("archive_text", ("member", "line", "text"))
            for member in archive.infolist():
                if member.is_dir():
                    continue
                with archive.open(member) as raw:
                    handle = io.TextIOWrapper(raw, encoding="utf-8")
                    if member.filename == WFN_MEMBER:
                        _tabular(
                            tables,
                            handle,
                            (
                                "node_id",
                                "word",
                                "field_3",
                                "field_4",
                                "parent_id",
                            ),
                        )
                    else:
                        for number, line in enumerate(handle, start=1):
                            tables.text(
                                docs,
                                (
                                    member.filename,
                                    str(number),
                                    line.rstrip("\r\n"),
                                ),
                            )
        elif tables.source == "ban_pl":
            password = (
                path.with_name("password.txt")
                .read_text(encoding="utf-8")
                .strip()
                .encode()
            )
            with archive.open("BAN-PL.csv", pwd=password) as raw:
                rows = csv.reader(
                    io.TextIOWrapper(raw, encoding="utf-8", newline="")
                )
                columns = next(rows)
                table = tables.table("records", columns)
                for row in rows:
                    if len(row) != len(columns):
                        msg = "Malformed BAN-PL CSV row"
                        raise ValueError(msg)
                    tables.text(table, row)
        else:
            msg = f"Unsupported archive source: {tables.source}"
            raise ValueError(msg)


def _export_file(tables: _Tables, path: Path) -> None:
    if path.name.endswith((".jsonl", ".jsonl.gz", ".json")):
        _export_json(tables, path)
    elif path.suffix == ".parquet":
        _export_parquet(tables, path)
    elif path.suffix == ".zip":
        _export_zip(tables, path)
    elif path.name.endswith(".xml.gz") and tables.source == "plwordnet":
        _export_wordnet(tables, path)
    elif path.name.endswith(".tab.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            _tabular(tables, handle, _HEADERLESS[tables.source])
    elif path.suffix in {".tsv", ".useg", ".tab"}:
        with path.open(encoding="utf-8") as handle:
            _tabular(tables, handle, _HEADERLESS.get(tables.source))
    elif path.suffix == ".pdf":
        _export_pdf(tables, path)
    elif path.suffix == ".txt":
        _export_text(tables, path)
    else:
        msg = f"Unsupported raw source file: {path}"
        raise ValueError(msg)


def _export(
    root: Path, public: frozenset[str], item: _Input
) -> tuple[str, str, dict[str, dict[str, object]], int, dict[str, object]]:
    source_dir = root / item.source
    directory = source_dir / item.declared_path
    if not directory.resolve().is_relative_to(source_dir.resolve()):
        msg = f"Raw export path escapes source directory: {item.declared_path}"
        raise ValueError(msg)
    path = item.path
    if not path.is_file() and path.name.endswith((".tab.gz", ".jsonl.gz")):
        path = path.with_suffix("")
    with ExitStack() as stack:
        tables = _Tables(
            stack,
            directory,
            item.source,
            public=item.source in public,
        )
        _export_file(tables, path)
    return (
        item.source,
        item.declared_path,
        {name: table.summary(root) for name, table in tables.tables.items()},
        sum(table.rows for table in tables.tables.values()),
        {
            "sha256": compute_sha256(path),
            "bytes": path.stat().st_size,
            "declared_sha256": item.declared_sha256,
        },
    )


def export_raw_sources(
    options: RawSourcesOptions | None = None,
) -> RawSourcesResult:
    """Export every declared source file in its native structure."""
    t0 = time.perf_counter()
    opts = options if options is not None else RawSourcesOptions()
    summary_path = prepare_output_dir(opts.output_dir)
    manifests = discover_manifests(opts.sources_dir)
    inputs = [
        _Input(
            manifest.source_id,
            item.path,
            resolve_file_path(manifest, item, opts.downloads_dir),
            item.sha256,
        )
        for manifest in manifests
        if opts.source_ids is None or manifest.source_id in opts.source_ids
        for item in manifest.files
    ]
    counts: Counter[str] = Counter()
    tables: dict[str, dict[str, dict[str, dict[str, object]]]] = {}
    input_files: dict[str, dict[str, dict[str, object]]] = {}
    for source, file, exported, count, input_file in parallel_map(
        partial(_export, opts.output_dir, public_source_ids(opts.sources_dir)),
        inputs,
        worker_count(opts.workers),
    ):
        counts[source] += count
        tables.setdefault(source, {})[file] = exported
        input_files.setdefault(source, {})[file] = input_file
    write_summary_yaml(
        summary_path,
        {
            "stage": RAW_SOURCES_DIRNAME,
            "description": "Source-native records before normalization.",
            "tables": tables,
            "input_files": input_files,
            "stats": {
                "per_source": dict(sorted(counts.items())),
                "total_records": counts.total(),
            },
        },
        public_keys=("stats",),
    )
    return RawSourcesResult(
        summary_path,
        len(tables),
        counts.total(),
        round(time.perf_counter() - t0, 2),
    )
