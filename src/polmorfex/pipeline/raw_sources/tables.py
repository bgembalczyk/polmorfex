"""Native table writer of the ``raw_sources`` stage."""

import gzip
import json
import zipfile
from typing import TYPE_CHECKING
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree as DefusedET

from polmorfex.core.constants import SAMPLE_MODULUS, XML_ID
from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import sample_path_of
from polmorfex.core.io.sampled_jsonl_writer import (
    SampledJsonlWriter,
    json_text,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.raw_sources.constants import (
    HEADERLESS,
    LEXICON_DEPTH,
    LEXICON_RECORD_DEPTH,
    MORFEUSZ_REQUIRED_COLUMNS,
)
from polmorfex.pipeline.raw_sources.hooks import (
    TABULAR_RULES,
    XML_ARCHIVE_RULES,
    XML_GZ_EXPORTERS,
    ZIP_EXPORTERS,
    TabularRules,
    XmlArchiveRules,
)
from polmorfex.pipeline.raw_sources.json_export import json_records
from polmorfex.pipeline.raw_sources.xml_element import XmlElement, xml_parser
from polmorfex.pipeline.sample_words import (
    in_sample,
    record_words,
    sample_key,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from contextlib import ExitStack
    from pathlib import Path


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
        self.split = ""
        self.tables: dict[str, SampledJsonlWriter] = {}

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
        return self.tables[name]

    def record(
        self, table: SampledJsonlWriter, record: dict[str, object]
    ) -> None:
        """Write a native record tagged with the source."""
        words = record_words(self.source, record)
        key = sample_key(words, record.get("id") or json_text(record))
        table.write(
            {**record, "dataset": self.source},
            public=self.public,
            sampled=in_sample(words)
            if words
            else in_canary_sample(key, SAMPLE_MODULUS),
            key=key,
        )

    def row(self, table: SampledJsonlWriter, cells: Sequence[object]) -> None:
        """Write named fields of a native JSONL record."""
        self.record(table, dict(zip(table.columns[:-1], cells, strict=True)))

    def tabular(
        self,
        lines: Iterable[str],
        columns: tuple[str, ...] | None = None,
    ) -> None:
        """Export tab-separated ``lines`` as the ``records`` table."""
        iterator = iter(lines)
        if columns is None:
            columns = tuple(split_tsv_line(next(iterator)))
        rules = TABULAR_RULES.get(self.source, TabularRules())
        annotation = ("annotation_json",) if rules.annotated else ()
        table = self.jsonl("records", columns, annotation)
        in_copyright = False
        for number, line in enumerate(iterator, start=1):
            text = line.rstrip("\r\n")
            if text.startswith("#<COPYRIGHT>"):
                in_copyright = True
            if rules.morfeusz and (
                in_copyright or text.startswith("#") or not text.strip()
            ):
                # The dictionary id and copyright notice are not data.
                if text.startswith("#</COPYRIGHT>"):
                    in_copyright = False
                continue
            cells = text.split("\t")
            if rules.morfeusz and len(cells) >= MORFEUSZ_REQUIRED_COLUMNS:
                cells.extend([""] * (len(columns) - len(cells)))
            if len(cells) != len(columns):
                msg = (
                    f"Unexpected column count in {self.directory}, line "
                    f"{number}"
                )
                raise ValueError(msg)
            if annotation:
                try:
                    value = json.loads(cells[-1])
                except json.JSONDecodeError:
                    value = cells[-1]
                self.row(table, (*cells[:-1], value))
            else:
                self.row(table, cells)

    def export_json(self, path: Path) -> None:
        """Export a JSON file."""
        table = self.jsonl("records", ())
        columns: set[str] = set()
        for raw_record in json_records(path):
            record: dict[str, object] = (
                {"split": self.split, **raw_record}
                if self.split
                else raw_record
            )
            columns.update(record)
            self.record(table, record)
        names = sorted(columns)
        table.set_columns((*names, "dataset"), names)

    def export_wordnet(self, path: Path) -> None:
        """Export the entries and synsets of a plWordNet XML file."""
        entries = self.jsonl(
            "lexical_entries",
            (
                "lexicon",
                "position",
                "id",
                "written_form",
                "part_of_speech",
                "record",
            ),
            ("record",),
        )
        synsets = self.jsonl(
            "synsets", ("lexicon", "position", "id", "record"), ("record",)
        )
        stack: list[XmlElement] = []
        lexicon = ""
        position = 0
        with gzip.open(path) as handle:
            parser = xml_parser(keep_comments=False)
            for event, elem in DefusedET.iterparse(
                handle, events=("start", "end"), parser=parser
            ):
                if event == "start":
                    stack.append(elem)
                    if elem.tag_name() == "Lexicon":
                        lexicon = elem.get("id", "")
                        position = 0
                    continue
                if len(stack) == LEXICON_RECORD_DEPTH:
                    tag = elem.tag_name()
                    position += 1
                    base = (
                        lexicon,
                        position,
                        elem.get("id", ""),
                    )
                    payload = elem.xml_data()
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
                        self.row(entries, (*base, written, pos, payload))
                    elif tag == "Synset":
                        self.row(synsets, (*base, payload))
                    else:
                        msg = f"Unexpected plWordNet element: {tag}"
                        raise ValueError(msg)
                    stack[-2].remove(elem)
                elif len(stack) == LEXICON_DEPTH:
                    # The lexicon description (label, license, citation)
                    # is metadata, so it is not exported.
                    stack[-2].remove(elem)
                stack.pop()

    def export_xml_archive(self, archive: zipfile.ZipFile) -> None:
        """Export the XML documents of ``archive`` as ``records``.

        There is no ``documents`` table: the skeleton of a document
        only links its records. A document that does not parse becomes
        one row with an empty ``node_path``; its ``record`` holds
        ``parse_error`` and ``raw_xml``.
        A CCPL document without sentences becomes one row of its root
        element, which Stage 00b needs to mark it.
        """
        records = self.jsonl(
            "records",
            ("member", "layer", "node_path", "tag", "id", "record"),
            ("record",),
        )
        rules = XML_ARCHIVE_RULES.get(self.source, XmlArchiveRules())
        for member in archive.infolist():
            if member.is_dir() or member.filename.startswith("__MACOSX/"):
                continue
            data = archive.read(member)
            try:
                parser = xml_parser(keep_comments=True)
                parser.feed(data)
                root = parser.close()
            except ParseError as exc:
                error = str(exc)
                raw_xml = data.decode()
                self.row(
                    records,
                    (
                        member.filename,
                        "ccl",
                        "",
                        "",
                        "",
                        {"parse_error": error, "raw_xml": raw_xml},
                    ),
                )
                continue
            if not isinstance(root, XmlElement):
                msg = f"XML root is not an XmlElement: {type(root)}"
                raise TypeError(msg)
            found: list[tuple[str, XmlElement]] = []
            document = root.xml_data(found, "sentence")
            if not found and rules.root_row_when_empty:
                self.row(
                    records,
                    (
                        member.filename,
                        "ccl",
                        "0",
                        root.tag_name(),
                        "",
                        document,
                    ),
                )
            for path, element in found:
                self.row(
                    records,
                    (
                        member.filename,
                        "ccl",
                        path,
                        element.tag_name(),
                        element.get(XML_ID, element.get("id", "")),
                        element.xml_data(),
                    ),
                )

    def export_xml_zip(self, path: Path, archive: zipfile.ZipFile) -> None:
        """ZIP exporter of ``raw_sources`` for XML archives."""
        del path
        self.export_xml_archive(archive)

    def export_zip(self, path: Path) -> None:
        """Export a ZIP archive with the exporter of its source."""
        exporter = ZIP_EXPORTERS.get(self.source)
        if exporter is None:
            msg = f"Unsupported archive source: {self.source}"
            raise ValueError(msg)
        with zipfile.ZipFile(path) as archive:
            exporter(self, path, archive)

    def export_file(self, path: Path) -> None:
        """Export ``path`` with the exporter that matches its type."""
        if path.name.endswith((".jsonl", ".jsonl.gz", ".json")):
            self.export_json(path)
        elif path.suffix == ".zip":
            self.export_zip(path)
        elif (
            path.name.endswith(".xml.gz")
            and (xml_gz := XML_GZ_EXPORTERS.get(self.source)) is not None
        ):
            xml_gz(self, path)
        elif path.name.endswith(".tab.gz"):
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                self.tabular(handle, HEADERLESS[self.source])
        elif path.suffix in {".tsv", ".useg", ".tab"}:
            with path.open(encoding="utf-8") as handle:
                self.tabular(handle, HEADERLESS.get(self.source))
        else:
            msg = f"Unsupported raw source file: {path}"
            raise ValueError(msg)
