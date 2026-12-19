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
    atomic_stage,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.io.sampled_jsonl_writer import SampledJsonlWriter
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
    RAW_SOURCES_DIRNAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids, select_sources
from polmorfex.pipeline.parsed_sources import escape
from polmorfex.readers import MTG_ENTRY, json_values
from polmorfex.readers.lexical import WFN_MEMBER
from polmorfex.sources import (
    compute_sha256,
    raw_source_path,
    resolve_file_path,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

SAMPLE_MODULUS = 300
LEXICON_DEPTH = 2
LEXICON_RECORD_DEPTH = 3
MORFEUSZ_REQUIRED_COLUMNS = 2
MORFEUSZ_COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier")
HEADERLESS = {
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
    "sgjp": MORFEUSZ_COLUMNS,
    "polimorf": MORFEUSZ_COLUMNS,
}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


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
class Input:
    """A declared input file of a source."""

    source: str
    declared_path: str
    path: Path
    declared_sha256: str | None


class Tables:
    """Write native tables and their licensed samples for one input."""

    def __init__(
        self, stack: ExitStack, directory: Path, source: str, *, public: bool
    ) -> None:
        """Set up the lazily opened tables of one source."""
        self.stack = stack
        self.directory = directory
        self.source = source
        self.public = public
        self.tables: dict[str, SampledTsvWriter | SampledJsonlWriter] = {}

    def table(self, name: str, columns: Sequence[str]) -> SampledTsvWriter:
        """Return the table ``name``, opening it on first use."""
        if name not in self.tables:
            path = self.directory / f"{name}.tsv"
            table = SampledTsvWriter(
                self.stack,
                (path, sample_path_of(path)),
                (*columns, "dataset"),
                public_sources=0,
            )
            # Raw records have no identity column: use their content.
            table.key_columns = 0
            self.tables[name] = table
        result = self.tables[name]
        assert isinstance(result, SampledTsvWriter)  # noqa: S101
        return result

    def write(self, table: SampledTsvWriter, cells: Sequence[str]) -> None:
        """Write a row to ``table``, tagged with the source."""
        values = (*cells, self.source)
        public = None
        if self.public:
            public = list(values)
            if len(table.sample_columns) > len(values):
                public.append(self.source)
        table.write_public(
            values,
            public,
            sampled=in_canary_sample("\t".join(cells), SAMPLE_MODULUS),
        )

    def text(self, table: SampledTsvWriter, cells: Iterable[str]) -> None:
        """Write a row of escaped cells to ``table``."""
        self.write(table, tuple(map(escape, cells)))

    def jsonl(
        self,
        name: str,
        columns: Sequence[str],
        json_columns: Sequence[str] = (),
    ) -> SampledJsonlWriter:
        """Return the JSONL table, opening it on first use."""
        if name not in self.tables:
            path = self.directory / f"{name}.jsonl"
            self.tables[name] = SampledJsonlWriter(
                self.stack,
                (path, sample_path_of(path)),
                (*columns, "dataset"),
                json_columns,
            )
        result = self.tables[name]
        assert isinstance(result, SampledJsonlWriter)  # noqa: S101
        return result

    def record(
        self, table: SampledJsonlWriter, record: dict[str, object]
    ) -> None:
        """Write a native record tagged with the source."""
        table.write(
            {**record, "dataset": self.source},
            public=self.public,
            modulus=SAMPLE_MODULUS,
        )

    def row(self, table: SampledJsonlWriter, cells: Sequence[object]) -> None:
        """Write named fields of a native JSONL record."""
        self.record(table, dict(zip(table.columns[:-1], cells, strict=True)))


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), default=str
    )


def tabular(
    tables: Tables,
    lines: Iterable[str],
    columns: tuple[str, ...] | None = None,
) -> None:
    """Export tab-separated ``lines`` as the ``records`` table."""
    iterator = iter(lines)
    if columns is None:
        columns = tuple(split_tsv_line(next(iterator)))
    annotation = (
        ("annotation_json",)
        if tables.source == "unisegments_metamorphosis"
        else ()
    )
    table = tables.jsonl("records", columns, annotation)
    in_copyright = False
    for number, line in enumerate(iterator, start=1):
        text = line.rstrip("\r\n")
        if text.startswith("#<COPYRIGHT>"):
            in_copyright = True
        if tables.source in {"sgjp", "polimorf"} and (
            in_copyright or text.startswith("#") or not text.strip()
        ):
            comments = tables.jsonl("comments", ("line", "text"))
            tables.row(comments, (number, text))
            if text.startswith("#</COPYRIGHT>"):
                in_copyright = False
            continue
        cells = text.split("\t")
        if (
            tables.source in {"sgjp", "polimorf"}
            and len(cells) >= MORFEUSZ_REQUIRED_COLUMNS
        ):
            cells.extend([""] * (len(columns) - len(cells)))
        if len(cells) != len(columns):
            msg = (
                f"Unexpected column count in {tables.directory}, line {number}"
            )
            raise ValueError(msg)
        if annotation:
            tables.row(table, (*cells[:-1], json.loads(cells[-1])))
        else:
            tables.row(table, cells)


def json_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield the records of a JSON or JSON Lines file."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)
    else:
        yield from json_values(path)


def json_table(
    tables: Tables, records: Iterable[dict[str, Any]], columns: Sequence[str]
) -> None:
    """Write JSON objects, preserving absent and null fields."""
    table = tables.jsonl("records", columns, columns)
    for record in records:
        tables.record(table, record)


def export_json(tables: Tables, path: Path) -> None:
    """Export a JSON file, with extra tables for some sources."""
    columns = tuple(
        sorted({key for record in json_records(path) for key in record})
    )
    json_table(tables, json_records(path), columns)
    if tables.source == "psychatog_mtg_slang":
        paragraphs = tables.jsonl(
            "paragraphs",
            ("page_id", "paragraph", "html", "text", "strong"),
            ("strong",),
        )
        for record in json_records(path):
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
                tables.row(
                    paragraphs,
                    (record.get("id", ""), number, block, text, bold),
                )


def export_parquet(tables: Tables, path: Path) -> None:
    """Export native Parquet records and schema as JSONL."""
    import pyarrow.parquet as pq  # noqa: PLC0415

    parquet = pq.ParquetFile(path)
    columns = tuple(parquet.schema_arrow.names)
    json_table(
        tables,
        (
            record
            for batch in parquet.iter_batches()
            for record in batch.to_pylist()
        ),
        columns,
    )
    meta = tables.jsonl("schema", ("field", "type", "nullable"))
    for field in parquet.schema_arrow:
        tables.row(meta, (field.name, str(field.type), field.nullable))
    metadata = tables.jsonl("metadata", ("key", "value_base64"))
    for key, value in (parquet.metadata.metadata or {}).items():
        tables.row(
            metadata,
            (key.decode("utf-8"), base64.b64encode(value).decode("ascii")),
        )


def text_lines(tables: Tables, lines: Iterable[str]) -> None:
    """Export ``lines`` as the numbered ``lines`` table."""
    table = tables.jsonl("lines", ("line", "text"))
    for number, line in enumerate(lines, start=1):
        tables.row(table, (number, line.rstrip("\r\n")))


def export_text(tables: Tables, path: Path) -> None:
    """Export a text file, with extra tables for some sources."""
    with path.open(encoding="utf-8") as handle:
        text_lines(tables, handle)
    if tables.source == "mtg_sociolect_wojcik":
        text = path.read_text(encoding="utf-8")
        entries = list(MTG_ENTRY.finditer(text))
        table = tables.jsonl(
            "dictionary_entries", ("headword", "header", "entry_text")
        )
        for number, entry in enumerate(entries):
            end = (
                entries[number + 1].start()
                if number + 1 < len(entries)
                else len(text)
            )
            header = entry.group().removesuffix("\u2018").rstrip()
            tables.row(
                table,
                (
                    header.split(maxsplit=1)[0],
                    header,
                    text[entry.start() : end],
                ),
            )


def pdf_command(command: str, args: list[str]) -> str:
    """Run the Poppler ``command`` and return its output."""
    executable = shutil.which(command)
    if executable is None:
        msg = f"Stage 00a requires Poppler ({command}) to extract PDFs"
        raise FileNotFoundError(msg)
    return subprocess.run(  # noqa: S603
        [executable, *args], check=True, capture_output=True, encoding="utf-8"
    ).stdout


def export_pdf(tables: Tables, path: Path) -> None:
    """Export the text of a PDF file page by page."""
    text = pdf_command(
        "pdftotext", ["-layout", "-enc", "UTF-8", str(path), "-"]
    )
    table = tables.jsonl("page_lines", ("page", "line", "text"))
    for page, page_text in enumerate(
        text.removesuffix("\f").split("\f"), start=1
    ):
        for number, line in enumerate(page_text.splitlines(), start=1):
            tables.row(table, (page, number, line))
    info = tables.jsonl("metadata", ("field", "value"))
    for line in pdf_command("pdfinfo", ["-isodates", str(path)]).splitlines():
        key, _, value = line.partition(":")
        tables.row(info, (key, value.strip()))


def xml_name(element: ET.Element) -> str:
    """Return the tag of ``element``, naming comments too."""
    tag: object = element.tag
    if isinstance(tag, str):
        return tag
    return "#comment" if tag is ET.Comment else "#processing_instruction"


def tag_name(element: ET.Element) -> str:
    """Return the tag of ``element`` without its namespace."""
    return xml_name(element).rsplit("}", 1)[-1]


def xml_data(
    element: ET.Element,
    records: list[tuple[str, ET.Element]] | None = None,
    split: str = "",
    path: str = "0",
) -> dict[str, object]:
    """Convert ``element`` into a nested dictionary."""
    result: dict[str, object] = {"tag": xml_name(element)}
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
            if records is not None and tag_name(child) == split:
                records.append((child_path, child))
                children.append({"record_path": child_path})
            else:
                children.append(xml_data(child, records, split, child_path))
        result["children"] = children
    return result


def export_xml_archive(tables: Tables, archive: zipfile.ZipFile) -> None:
    """Export the XML documents of ``archive``."""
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
        document = xml_data(root, found, split)
        tables.write(
            docs, (escape(member.filename), layer, json_text(document), "", "")
        )
        for path, element in found:
            tables.write(
                records,
                (
                    escape(member.filename),
                    layer,
                    path,
                    tag_name(element),
                    escape(element.get(XML_ID, element.get("id", ""))),
                    json_text(xml_data(element)),
                ),
            )


def export_wordnet(tables: Tables, path: Path) -> None:
    """Export a plWordNet XML file."""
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
                if tag_name(elem) == "Lexicon":
                    lexicon = elem.get("id", "")
                    position = 0
                continue
            if len(stack) == LEXICON_RECORD_DEPTH:
                tag = tag_name(elem)
                position += 1
                base = (
                    escape(lexicon),
                    str(position),
                    escape(elem.get("id", "")),
                )
                payload = json_text(xml_data(elem))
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
                        (*base, escape(written), escape(pos), payload),
                    )
                elif tag == "Synset":
                    tables.write(synsets, (*base, payload))
                else:
                    tables.write(
                        other, (escape(lexicon), str(position), tag, payload)
                    )
                stack[-2].remove(elem)
            elif len(stack) <= LEXICON_DEPTH:
                tables.write(
                    other,
                    (
                        escape(lexicon),
                        "",
                        tag_name(elem),
                        json_text(xml_data(elem)),
                    ),
                )
                if len(stack) == LEXICON_DEPTH:
                    stack[-2].remove(elem)
            stack.pop()


def export_zip(tables: Tables, path: Path) -> None:
    """Export a ZIP archive according to its source."""
    with zipfile.ZipFile(path) as archive:
        if tables.source in {"ccpl", "korba"}:
            export_xml_archive(tables, archive)
        elif tables.source == "polish_wfn":
            docs = tables.jsonl("archive_text", ("member", "line", "text"))
            for member in archive.infolist():
                if member.is_dir():
                    continue
                with archive.open(member) as raw:
                    handle = io.TextIOWrapper(raw, encoding="utf-8")
                    if member.filename == WFN_MEMBER:
                        tabular(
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
                            tables.row(
                                docs,
                                (
                                    member.filename,
                                    number,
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
                table = tables.jsonl("records", columns)
                for row in rows:
                    if len(row) != len(columns):
                        msg = "Malformed BAN-PL CSV row"
                        raise ValueError(msg)
                    tables.row(table, row)
        else:
            msg = f"Unsupported archive source: {tables.source}"
            raise ValueError(msg)


def export_file(tables: Tables, path: Path) -> None:
    """Export ``path`` with the exporter that matches its type."""
    if path.name.endswith((".jsonl", ".jsonl.gz", ".json")):
        export_json(tables, path)
    elif path.suffix == ".parquet":
        export_parquet(tables, path)
    elif path.suffix == ".zip":
        export_zip(tables, path)
    elif path.name.endswith(".xml.gz") and tables.source == "plwordnet":
        export_wordnet(tables, path)
    elif path.name.endswith(".tab.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            tabular(tables, handle, HEADERLESS[tables.source])
    elif path.suffix in {".tsv", ".useg", ".tab"}:
        with path.open(encoding="utf-8") as handle:
            tabular(tables, handle, HEADERLESS.get(tables.source))
    elif path.suffix == ".pdf":
        export_pdf(tables, path)
    elif path.suffix == ".txt":
        export_text(tables, path)
    else:
        msg = f"Unsupported raw source file: {path}"
        raise ValueError(msg)


def export(
    root: Path, public: frozenset[str], item: Input
) -> tuple[str, str, dict[str, dict[str, object]], int, dict[str, object]]:
    """Export one input of a source and return its summary."""
    source_dir = root / item.source
    directory = source_dir / item.declared_path
    if not directory.resolve().is_relative_to(source_dir.resolve()):
        msg = f"Raw export path escapes source directory: {item.declared_path}"
        raise ValueError(msg)
    path = raw_source_path(item.path)
    with ExitStack() as stack:
        tables = Tables(
            stack,
            directory,
            item.source,
            public=item.source in public,
        )
        export_file(tables, path)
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


@atomic_stage(RawSourcesOptions)
def export_raw_sources(
    options: RawSourcesOptions | None = None,
) -> RawSourcesResult:
    """Export every declared source file in its native structure."""
    t0 = time.perf_counter()
    opts = options if options is not None else RawSourcesOptions()
    summary_path = prepare_output_dir(opts.output_dir)
    manifests = select_sources(opts.sources_dir, opts.source_ids)
    inputs = [
        Input(
            manifest.source_id,
            item.path,
            resolve_file_path(manifest, item, opts.downloads_dir),
            item.sha256,
        )
        for manifest in manifests
        for item in manifest.files
    ]
    counts: Counter[str] = Counter()
    tables: dict[str, dict[str, dict[str, dict[str, object]]]] = {}
    input_files: dict[str, dict[str, dict[str, object]]] = {}
    for source, file, exported, count, input_file in parallel_map(
        partial(export, opts.output_dir, public_source_ids(opts.sources_dir)),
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
