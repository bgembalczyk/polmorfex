"""Stage 00b: word-level tables retaining each source's native data."""

import html
import json
import re
import time
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Any

import yaml

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
    SOURCE_WORDS_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids, require_supported
from polmorfex.readers import READERS_BY_ID
from polmorfex.readers.texts import wordpress_tokens

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

ESCAPE = re.compile(r'[\x00-\x1f"\\]')
TOKEN = re.compile(
    r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*|\w+(?:[-'\u2019]\w+)*|[^\w\s]+"
)
BASE_COLUMNS = (
    "word",
    "source_file",
    "source_table",
    "source_row",
    "source_field",
)
SAMPLE_MODULUS = 300
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return (
        json.dumps(value, ensure_ascii=False)[1:-1]
        if ESCAPE.search(value)
        else value
    )


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def cell_value(raw: str, *, json_cell: bool) -> str:
    """Return the text of a raw cell, decoding JSON when needed."""
    if not raw:
        return ""
    if not json_cell:
        return unescape(raw)
    value = json.loads(raw)
    return value if isinstance(value, str) else ""


@dataclass(frozen=True, slots=True)
class SourceWordsOptions:
    """Paths and optional source IDs for Stage 00b."""

    raw_dir: Path = DEFAULT_RAW_SOURCES_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_SOURCE_WORDS_DIR
    sources: tuple[str, ...] = ()
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class SourceWordsResult:
    """Summary of the exported word tables."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class Record:
    """One row of a raw source table."""

    file: str
    table: str
    number: int
    cells: dict[str, str]


@dataclass(frozen=True, slots=True)
class RawSource:
    """The raw export of one source, read from its files."""

    root: Path
    source: str
    files: dict[str, dict[str, dict[str, Any]]]

    def columns(self, table: str) -> tuple[str, ...]:
        """Return the column names of ``table`` across all files."""
        return tuple(
            dict.fromkeys(
                name
                for tables in self.files.values()
                if table in tables
                for name in tables[table]["columns"]
                if name != "dataset"
            )
        )

    def records(self, table: str) -> Iterator[Record]:
        """Yield the records of ``table``, files in the source order."""
        order = READERS_BY_ID[self.source].files
        files = sorted(
            self.files,
            key=lambda file: (
                order.index(file) if file in order else len(order)
            ),
        )
        for file in files:
            tables = self.files[file]
            if table not in tables:
                continue
            path = self.root / tables[table]["path"]
            yield from read_raw_records(path, file, table, tables[table])


def read_raw_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read JSONL objects or legacy TSV rows into Stage 00b cells."""
    with path.open(encoding="utf-8") as handle:
        if path.suffix == ".jsonl":
            structured = set(summary["json_columns"])
            defaults = dict.fromkeys(summary["columns"], "")
            for number, line in enumerate(handle, start=1):
                values = json.loads(line)
                cells = defaults.copy()
                for key, value in values.items():
                    cells[key] = (
                        json_text(value)
                        if key in structured
                        else escape(str(value))
                    )
                if file.endswith(".useg") and "annotation_json" in values:
                    annotation = values["annotation_json"]
                    cells["annotation_json"] = escape(
                        annotation
                        if isinstance(annotation, str)
                        else json.dumps(annotation, ensure_ascii=False)
                    )
                yield Record(file, table, number, cells)
        else:
            header = split_tsv_line(next(handle))
            for number, line in enumerate(handle, start=1):
                cells = dict(zip(header, split_tsv_line(line), strict=True))
                yield Record(file, table, number, cells)


class WordTable:
    """Write one source-specific TSV and its licensed sample."""

    def __init__(
        self, stack: ExitStack, directory: Path, source: str, *, public: bool
    ) -> None:
        """Set up the lazily started word table of one source."""
        self.stack = stack
        self.directory = directory
        self.source = source
        self.public = public
        self.table: SampledTsvWriter | None = None

    def start(self, columns: Sequence[str]) -> None:
        """Open the table with the given native ``columns``."""
        names = (*BASE_COLUMNS, *columns, "dataset")
        if len(set(names)) != len(names):
            msg = f"Duplicate Stage 00b column in {self.source}: {names}"
            raise ValueError(msg)
        self.table = SampledTsvWriter(
            self.stack,
            (
                self.directory / "words.tsv",
                self.directory / "sample_words.tsv",
            ),
            names,
            public_sources=0,
        )

    def write(
        self, word: str, record: Record, field: str, values: Sequence[str]
    ) -> None:
        """Write a ``word`` of ``record`` with its field and values."""
        assert self.table is not None  # noqa: S101
        cells = (
            escape(word),
            escape(record.file),
            record.table,
            str(record.number),
            field,
            *values,
            self.source,
        )
        if len(cells) != len(self.table.columns):
            msg = f"Incorrect Stage 00b row width for {self.source}: {field}"
            raise ValueError(msg)
        public = None
        if self.public:
            public = list(cells)
            if len(self.table.sample_columns) > len(cells):
                public.append(self.source)
        self.table.write_public(
            cells,
            public,
            sampled=in_canary_sample(cells[0], SAMPLE_MODULUS),
        )


def native_names(columns: Sequence[str]) -> tuple[str, ...]:
    """Return the native column names, renaming those that clash."""
    return tuple(
        f"raw_{name}" if name in BASE_COLUMNS else name or "raw_unnamed_column"
        for name in columns
    )


def cells(record: Record, columns: Sequence[str]) -> tuple[str, ...]:
    """Return the cells of ``record`` for ``columns``."""
    return tuple(record.cells.get(name, "") for name in columns)


def native_words(
    source: RawSource,
    out: WordTable,
    *,
    fields: tuple[str, ...],
    table: str = "records",
    lists: tuple[str, ...] = (),
) -> None:
    """Export the words of the ``fields`` and ``lists`` of a table."""
    columns = source.columns(table)
    out.start(native_names(columns))
    for record in source.records(table):
        values = cells(record, columns)
        json_cells = record.file.endswith(
            (".json", ".jsonl", ".jsonl.gz", ".parquet")
        )
        emitted = False
        for field in fields:
            word = cell_value(
                record.cells.get(field, ""), json_cell=json_cells
            )
            words = re.split(r"[/,;]", word) if field in lists else [word]
            for value in words:
                # Separators belong to the source's list syntax.
                item = value.strip() if field in lists else value
                if item and (field not in lists or item != "-"):
                    out.write(item, record, field, values)
                    emitted = True
        if not emitted:
            out.write("", record, fields[0], values)


def token_words(
    source: RawSource, out: WordTable, *, field: str, json_cells: bool
) -> None:
    """Export the tokens of the text in ``field``."""
    columns = tuple(
        name for name in source.columns("records") if name != field
    )
    out.start(("token_index", "start", "end", *native_names(columns)))
    for record in source.records("records"):
        text = cell_value(record.cells.get(field, ""), json_cell=json_cells)
        metadata = cells(record, columns)
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                field,
                (str(index), str(match.start()), str(match.end()), *metadata),
            )


def nkjp(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the NKJP1M records."""
    columns = tuple(
        name for name in source.columns("records") if name != "tokens"
    )
    out.start(("token_index", *native_names(columns)))
    for record in source.records("records"):
        cells = {
            key: json.loads(value)
            for key, value in record.cells.items()
            if key != "dataset" and value
        }
        tokens = cells["tokens"]
        for i, word in enumerate(tokens):
            values = []
            for column in columns:
                value = cells.get(column)
                if isinstance(value, list) and len(value) == len(tokens):
                    value = value[i]
                values.append(json_text(value) if column in cells else "")
            out.write(word, record, "tokens", (str(i + 1), *values))


def tag_name(node: dict[str, Any]) -> str:
    """Return the tag of ``node`` without its namespace."""
    return str(node["tag"]).rsplit("}", 1)[-1]


def children(node: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    """Return the children of ``node`` that have the given ``tag``."""
    return [
        child for child in node.get("children", []) if tag_name(child) == tag
    ]


def text(node: dict[str, Any]) -> str:
    """Return the text of ``node`` with its descendants."""
    return (node.get("text") or "") + "".join(
        text(child) + (child.get("tail") or "")
        for child in node.get("children", [])
    )


def child_text(node: dict[str, Any]) -> str:
    """Return the text of the children of ``node``."""
    return "".join(text(child) for child in node.get("children", []))


def ccpl_nodes(
    record: Record, node: dict[str, Any], records: dict[str, Record]
) -> Iterator[tuple[Record, dict[str, Any]]]:
    """Yield the token nodes of a CCPL node, following record links."""
    if "record_path" in node:
        child = records[node["record_path"]]
        yield from ccpl_nodes(
            child, json.loads(child.cells["record"]), records
        )
    elif tag_name(node) in {"tok", "ns"}:
        yield record, node
    else:
        for child_node in node.get("children", []):
            yield from ccpl_nodes(record, child_node, records)


def ccpl_tokens(
    document: Record, records: dict[str, Record], out: WordTable
) -> bool:
    """Write the tokens of a CCPL document; return True if any."""
    emitted = False
    index = 0
    preceding_ns = ""
    previous = None
    for record, child in ccpl_nodes(
        document, json.loads(document.cells["document"]), records
    ):
        if record != previous:
            index = 0
            preceding_ns = ""
            previous = record
        if tag_name(child) == "ns":
            preceding_ns = json_text(child)
            continue
        index += 1
        orth = children(child, "orth")
        word = text(orth[0]) if orth else ""
        out.write(
            word,
            record,
            "tok.orth",
            (
                record.cells["member"],
                record.cells.get("id", ""),
                str(index),
                preceding_ns,
                json_text(children(child, "lex")),
                json_text(child),
                "",
            ),
        )
        preceding_ns = ""
        emitted = True
    return emitted


def ccpl_empty(document: Record, out: WordTable) -> None:
    """Write a placeholder row for a CCPL document without tokens."""
    out.write(
        "",
        document,
        "document",
        (
            document.cells["member"],
            "",
            "",
            "",
            "",
            "",
            document.cells["parse_error"],
        ),
    )


def ccpl(source: RawSource, out: WordTable) -> None:
    """Export the words of the CCPL documents."""
    out.start(
        (
            "member",
            "sentence_id",
            "token_index",
            "preceding_ns",
            "analyses",
            "token_record",
            "parse_error",
        )
    )
    groups = groupby(
        source.records("records"),
        key=lambda row: (row.file, row.cells["member"]),
    )
    current = next(groups, None)
    for document in source.records("documents"):
        if document.cells["parse_error"]:
            text = unescape(document.cells["raw_xml"])
            words = re.findall(r"<orth>([^<]*)</orth>", text)
            if not words:
                ccpl_empty(document, out)
            for index, orth in enumerate(words, start=1):
                out.write(
                    html.unescape(orth),
                    document,
                    "raw_xml.orth",
                    (
                        document.cells["member"],
                        "",
                        str(index),
                        "",
                        "[]",
                        escape(f"<orth>{orth}</orth>"),
                        document.cells["parse_error"],
                    ),
                )
            continue
        records = {}
        if current is not None and current[0] == (
            document.file,
            document.cells["member"],
        ):
            records = {
                record.cells["node_path"]: record for record in current[1]
            }
            current = next(groups, None)
        if not ccpl_tokens(document, records, out):
            ccpl_empty(document, out)


def kaikki(source: RawSource, out: WordTable) -> None:
    """Export the headwords and linked words of a Kaikki dump."""
    columns = source.columns("records")
    out.start(("headword", "sense_position", "item", *native_names(columns)))
    # Native list fields that explicitly name words. Other nested data
    # remains attached to the headword in its original columns.
    links = (
        "forms",
        "derived",
        "related",
        "synonyms",
        "antonyms",
        "hypernyms",
        "hyponyms",
        "holonyms",
        "meronyms",
        "coordinate_terms",
        "descendants",
        "proverbs",
        "translations",
        "form_of",
        "alt_of",
    )
    keep = {"word", "lang", "lang_code", "pos", "pos_title"}
    for record in source.records("records"):
        headword = cell_value(record.cells["word"], json_cell=True)
        out.write(
            headword,
            record,
            "word",
            (escape(headword), "", "", *cells(record, columns)),
        )
        minimal = tuple(
            record.cells.get(k, "") if k in keep else "" for k in columns
        )
        top = {
            key: json.loads(record.cells[key])
            for key in links
            if record.cells.get(key)
        }
        senses = json.loads(record.cells.get("senses") or "[]") or []
        for position, holder in enumerate((top, *senses)):
            for key in links:
                for item in holder.get(key) or []:
                    if not isinstance(item, dict):
                        continue
                    word = item.get("form") or item.get("word")
                    if isinstance(word, str) and word:
                        field = f"senses.{key}" if position else key
                        out.write(
                            word,
                            record,
                            field,
                            (
                                escape(headword),
                                str(position) if position else "",
                                json_text(item),
                                *minimal,
                            ),
                        )


def korba(source: RawSource, out: WordTable) -> None:
    """Export the words of the KORBA segmentations."""
    out.start(
        (
            "member",
            "morphology_id",
            "segmentation_id",
            "segmentation_row",
            "segmentation_word",
            "text_reference",
            "orth",
            "interps",
            "disamb",
            "other_fields",
            "segmentation_record",
        )
    )
    for _, grouped in groupby(
        source.records("records"),
        key=lambda row: row.cells["member"].rsplit("/", 1)[0],
    ):
        segments = {}
        morphs = []
        used_segments: set[str] = set()
        for record in grouped:
            layer = record.cells["layer"]
            if layer == "ann_segmentation.xml":
                segments[record.cells["id"]] = record
            elif layer == "ann_morphosyntax.xml":
                morphs.append(record)
        for record in morphs:
            node = json.loads(record.cells["record"])
            segment_id = (
                node.get("attributes", {}).get("corresp", "").partition("#")[2]
            )
            segment = segments.get(segment_id)
            if segment is not None:
                used_segments.add(segment_id)
            segmentation = (
                json.loads(segment.cells["record"]) if segment else {}
            )
            segmentation_word = child_text(segmentation) if segment else ""
            fs = children(node, "fs")
            fields = children(fs[0], "f") if fs else []
            by_name = {
                f.get("attributes", {}).get("name", ""): f for f in fields
            }
            orth = child_text(by_name["orth"]) if "orth" in by_name else ""
            rest = [
                f
                for f in fields
                if f.get("attributes", {}).get("name")
                not in {"orth", "interps", "disamb"}
            ]
            out.write(
                orth or segmentation_word,
                record,
                "orth",
                (
                    record.cells["member"],
                    record.cells["id"],
                    escape(segment_id),
                    str(segment.number) if segment else "",
                    escape(segmentation_word),
                    escape(
                        segmentation.get("attributes", {}).get("corresp", "")
                    ),
                    escape(orth),
                    json_text(by_name.get("interps"))
                    if "interps" in by_name
                    else "",
                    json_text(by_name.get("disamb"))
                    if "disamb" in by_name
                    else "",
                    json_text(rest),
                    segment.cells["record"] if segment else "",
                ),
            )
        for segment_id, segment in segments.items():
            if segment_id in used_segments:
                continue
            data = json.loads(segment.cells["record"])
            word = child_text(data)
            out.write(
                word,
                segment,
                "segmentation",
                (
                    segment.cells["member"],
                    "",
                    segment.cells["id"],
                    str(segment.number),
                    escape(word),
                    escape(data.get("attributes", {}).get("corresp", "")),
                    "",
                    "",
                    "",
                    "",
                    segment.cells["record"],
                ),
            )


def wordnet(source: RawSource, out: WordTable) -> None:
    """Export the words of plWordNet."""
    synsets = {
        row.cells["id"]: (
            row.cells["record"],
            row.cells["position"],
            str(row.number),
        )
        for row in source.records("synsets")
    }
    out.start(
        (
            "lexicon",
            "entry_id",
            "written_form",
            "part_of_speech",
            "sense_id",
            "synset_id",
            "sense",
            "synset",
            "synset_position",
            "synset_row",
            "entry",
        )
    )
    for record in source.records("lexical_entries"):
        node = json.loads(record.cells["record"])
        word = unescape(record.cells["written_form"])
        prefix = (
            record.cells["lexicon"],
            record.cells["id"],
            record.cells["written_form"],
            record.cells["part_of_speech"],
        )
        senses = children(node, "Sense")
        for sense in senses or [{}]:
            attrs = sense.get("attributes", {})
            synset_id = attrs.get("synset", "")
            out.write(
                word,
                record,
                "Lemma.writtenForm",
                (
                    *prefix,
                    escape(attrs.get("id", "")),
                    escape(synset_id),
                    json_text(sense) if sense else "",
                    *synsets.get(synset_id, ("", "", "")),
                    record.cells["record"],
                ),
            )
        for form in children(node, "Form"):
            written = form.get("attributes", {}).get("writtenForm", "")
            if written:
                out.write(
                    written,
                    record,
                    "Form.writtenForm",
                    (
                        *prefix,
                        "",
                        "",
                        json_text(form),
                        "",
                        "",
                        "",
                        record.cells["record"],
                    ),
                )


def wfn(source: RawSource, out: WordTable) -> None:
    """Export the words of Polish WFN with their parents."""
    columns = source.columns("records")
    nodes = {
        record.cells["node_id"]: record.cells["word"]
        for record in source.records("records")
    }
    out.start((*native_names(columns), "parent_word"))
    for record in source.records("records"):
        word = unescape(record.cells["word"])
        out.write(
            word,
            record,
            "word",
            (
                *cells(record, columns),
                nodes.get(record.cells["parent_id"], ""),
            ),
        )


def mtg(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the MTG dictionary entries."""
    out.start(
        ("headword", "header", "entry_text", "token_index", "start", "end")
    )
    for record in source.records("dictionary_entries"):
        headword = unescape(record.cells["headword"])
        prefix = (record.cells["headword"], record.cells["header"])
        out.write(
            headword,
            record,
            "headword",
            (*prefix, record.cells["entry_text"], "", "", ""),
        )
        for index, match in enumerate(
            TOKEN.finditer(unescape(record.cells["entry_text"])), start=1
        ):
            out.write(
                match.group(),
                record,
                "entry_text",
                (
                    *prefix,
                    "",
                    str(index),
                    str(match.start()),
                    str(match.end()),
                ),
            )


def psych(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the Psychatog pages."""
    out.start(
        ("page_id", "paragraph", "strong", "token_index", "start", "end")
    )
    for record in source.records("records"):
        body = json.loads(record.cells["content"])["rendered"]
        for index, entry in enumerate(wordpress_tokens(body), start=1):
            out.write(
                entry.form,
                record,
                "content.rendered",
                (record.cells.get("id", ""), "", "", str(index), "", ""),
            )
    for record in source.records("paragraphs"):
        prefix = (record.cells["page_id"], record.cells["paragraph"])
        for strong in json.loads(record.cells["strong"] or "[]"):
            word = html.unescape(re.sub(r"<[^>]+>", "", strong))
            if word:
                out.write(
                    word,
                    record,
                    "strong",
                    (*prefix, escape(strong), "", "", ""),
                )
        text = unescape(record.cells["text"])
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                "text",
                (
                    *prefix,
                    "",
                    str(index),
                    str(match.start()),
                    str(match.end()),
                ),
            )


def youth(source: RawSource, out: WordTable) -> None:
    """Export the headwords of the youth-slang records."""
    columns = source.columns("records")
    out.start(("token_index", "start", "end", *native_names(columns)))
    for record in source.records("records"):
        headword = cell_value(record.cells["słowo slangowe"], json_cell=True)
        if headword:
            out.write(
                headword,
                record,
                "słowo slangowe",
                ("", "", "", *cells(record, columns)),
            )
        metadata = tuple(
            record.cells.get(name, "")
            if name not in {"tekst", "znaczenie wyrazów slangowych"}
            else ""
            for name in columns
        )
        text = cell_value(record.cells["tekst"], json_cell=True)
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                "tekst",
                (str(index), str(match.start()), str(match.end()), *metadata),
            )


type Extractor = Callable[[RawSource, WordTable], None]

# Register one source at a time; each has its own native word table.
SOURCE_READERS: dict[str, Extractor] = {
    "8tags": partial(token_words, field="sentence", json_cells=True),
    "ban_pl": partial(token_words, field="Text", json_cells=False),
    "ban_pl_vulgarisms": partial(
        native_words, fields=("text",), table="lines"
    ),
    "ccpl": ccpl,
    "it_english_borrowings": partial(
        native_words,
        fields=("english", "polonized", "polish_equivalent"),
        lists=("english", "polonized", "polish_equivalent"),
    ),
    "kaikki_enwiktionary": kaikki,
    "kaikki_plwiktionary": kaikki,
    "klauze_dog_names": partial(native_words, fields=("derivative", "gloss")),
    "korba": korba,
    "morphynet": partial(native_words, fields=("source_word", "target_word")),
    "mtg_sociolect_wojcik": mtg,
    "nkjp1m": nkjp,
    "obserwatorium_uw": partial(native_words, fields=("headword",)),
    "ojikm_korpus": partial(token_words, field="context", json_cells=True),
    "ojikm_slownik": partial(native_words, fields=("headword",)),
    "plwordnet": wordnet,
    "polimorf": partial(native_words, fields=("form",)),
    "polish_wfn": wfn,
    "polish_youth_slang_classification": youth,
    "psychatog_mtg_slang": psych,
    "sgjp": partial(native_words, fields=("form",)),
    "slangu_pl": partial(native_words, fields=("headword",)),
    "unisegments_metamorphosis": partial(native_words, fields=("form",)),
    "wiktionary_prefixes": partial(
        native_words,
        fields=("prefix", "variants", "examples"),
        lists=("variants", "examples"),
    ),
    "wiktionary_suffixes": partial(
        native_words,
        fields=("suffix", "variants", "examples"),
        lists=("variants", "examples"),
    ),
    "zabawa_english_loans": partial(
        native_words,
        fields=("loan", "english_model"),
        lists=("loan", "english_model"),
    ),
}


def export_source(
    root: Path, public: frozenset[str], raw: RawSource
) -> tuple[str, dict[str, object], int]:
    """Export the words of one source and return its summary."""
    directory = root / raw.source
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as tmp:
        with ExitStack() as stack:
            out = WordTable(
                stack, Path(tmp), raw.source, public=raw.source in public
            )
            SOURCE_READERS[raw.source](raw, out)
        table = out.table
        assert table is not None  # noqa: S101
        table.path = table.path.replace(directory / "words.tsv")
        table.sample_path = table.sample_path.replace(
            directory / "sample_words.tsv"
        )
        return raw.source, table.summary(root), table.rows


@atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Create word tables using only the completed Stage 00a exports."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = yaml.safe_load(
        (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    selected = tuple(dict.fromkeys(opts.sources)) or tuple(
        sorted(raw_summary["tables"])
    )
    require_supported(selected)
    missing = set(selected) - SOURCE_READERS.keys()
    if missing:
        msg = f"Stage 00b readers missing: {', '.join(sorted(missing))}"
        raise ValueError(msg)
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / SUMMARY_FILENAME
    summary: dict[str, Any] = (
        yaml.safe_load(summary_path.read_text(encoding="utf-8"))
        if summary_path.is_file()
        else {
            "stage": SOURCE_WORDS_DIRNAME,
            "description": "Native word-level records from Stage 00a.",
            "tables": {},
            "stats": {"per_source": {}, "total_records": 0},
        }
    )
    summary.pop("pipeline_sources", None)
    if not opts.sources:
        summary["tables"] = {}
        summary["stats"]["per_source"] = {}
    public = public_source_ids(opts.sources_dir)
    inputs = [
        RawSource(opts.raw_dir, source, raw_summary["tables"][source])
        for source in selected
    ]
    for source, table, count in parallel_map(
        partial(export_source, opts.output_dir, public),
        inputs,
        min(len(inputs), worker_count(opts.workers)),
    ):
        table["normalization_version"] = 1
        summary["tables"][source] = table
        summary["stats"]["per_source"][source] = count
        summary["stats"]["total_records"] = sum(
            summary["stats"]["per_source"].values()
        )
        summary["tables"] = dict(sorted(summary["tables"].items()))
        summary["stats"]["per_source"] = dict(
            sorted(summary["stats"]["per_source"].items())
        )
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
    return SourceWordsResult(
        summary_path,
        len(selected),
        sum(summary["stats"]["per_source"][source] for source in selected),
        round(time.perf_counter() - t0, 2),
    )
