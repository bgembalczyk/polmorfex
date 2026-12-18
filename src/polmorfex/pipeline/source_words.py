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
from polmorfex.core.io import SampledTsvWriter, write_summary_yaml
from polmorfex.core.paths import (
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
    SOURCE_WORDS_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.readers import READERS_BY_ID
from polmorfex.readers.texts import wordpress_tokens

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

_ESCAPE = re.compile(r'[\x00-\x1f"\\]')
_TOKEN = re.compile(
    r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*|\w+(?:[-'\u2019]\w+)*|[^\w\s]+"
)
_BASE_COLUMNS = (
    "word",
    "source_file",
    "source_table",
    "source_row",
    "source_field",
)
_SAMPLE_MODULUS = 3000
_SAMPLE_BY_SOURCE = {
    "sgjp": 6000,
    "polimorf": 6000,
    "korba": 20000,
    "kaikki_enwiktionary": 6000,
    "kaikki_plwiktionary": 6000,
    "plwordnet": 6000,
}
_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def _escape(value: str) -> str:
    return (
        json.dumps(value, ensure_ascii=False)[1:-1]
        if _ESCAPE.search(value)
        else value
    )


def _unescape(value: str) -> str:
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _value(raw: str, *, json_cell: bool) -> str:
    if not raw:
        return ""
    if not json_cell:
        return _unescape(raw)
    value = json.loads(raw)
    return value if isinstance(value, str) else ""


@dataclass(frozen=True, slots=True)
class SourceWordsOptions:
    """Paths and optional source IDs for Stage 00b."""

    raw_dir: Path = DEFAULT_RAW_SOURCES_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_SOURCE_WORDS_DIR
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SourceWordsResult:
    """Summary of the exported word tables."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class _Record:
    file: str
    table: str
    number: int
    cells: dict[str, str]


@dataclass(frozen=True, slots=True)
class _RawSource:
    root: Path
    source: str
    files: dict[str, dict[str, dict[str, Any]]]

    def columns(self, table: str) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                name
                for tables in self.files.values()
                if table in tables
                for name in tables[table]["columns"]
                if name != "dataset"
            )
        )

    def records(self, table: str) -> Iterator[_Record]:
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
            with path.open(encoding="utf-8") as handle:
                header = split_tsv_line(next(handle))
                for number, line in enumerate(handle, start=1):
                    cells = dict(
                        zip(
                            header,
                            split_tsv_line(line),
                            strict=True,
                        )
                    )
                    yield _Record(file, table, number, cells)


class _WordTable:
    """Write one source-specific TSV and its licensed sample."""

    def __init__(
        self, stack: ExitStack, directory: Path, source: str, *, public: bool
    ) -> None:
        self.stack = stack
        self.directory = directory
        self.source = source
        self.public = public
        self.table: SampledTsvWriter | None = None

    def start(self, columns: Sequence[str]) -> None:
        names = (*_BASE_COLUMNS, *columns, "dataset")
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
        self, word: str, record: _Record, field: str, values: Sequence[str]
    ) -> None:
        assert self.table is not None  # noqa: S101
        cells = (
            _escape(word),
            _escape(record.file),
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
            sampled=in_canary_sample(
                str(self.table.rows),
                _SAMPLE_BY_SOURCE.get(self.source, _SAMPLE_MODULUS),
            ),
        )


def _native_names(columns: Sequence[str]) -> tuple[str, ...]:
    return tuple(
        f"raw_{name}"
        if name in _BASE_COLUMNS
        else name or "raw_unnamed_column"
        for name in columns
    )


def _cells(record: _Record, columns: Sequence[str]) -> tuple[str, ...]:
    return tuple(record.cells.get(name, "") for name in columns)


def _native_words(
    source: _RawSource,
    out: _WordTable,
    *,
    fields: tuple[str, ...],
    table: str = "records",
    lists: tuple[str, ...] = (),
) -> None:
    columns = source.columns(table)
    out.start(_native_names(columns))
    for record in source.records(table):
        values = _cells(record, columns)
        json_cells = record.file.endswith(
            (".json", ".jsonl", ".jsonl.gz", ".parquet")
        )
        emitted = False
        for field in fields:
            word = _value(record.cells.get(field, ""), json_cell=json_cells)
            words = re.split(r"[/,;]", word) if field in lists else [word]
            for value in words:
                # Separators belong to the source's list syntax.
                item = value.strip() if field in lists else value
                if item and (field not in lists or item != "-"):
                    out.write(item, record, field, values)
                    emitted = True
        if not emitted:
            out.write("", record, fields[0], values)


def _token_words(
    source: _RawSource, out: _WordTable, *, field: str, json_cells: bool
) -> None:
    columns = tuple(
        name for name in source.columns("records") if name != field
    )
    out.start(("token_index", "start", "end", *_native_names(columns)))
    for record in source.records("records"):
        text = _value(record.cells.get(field, ""), json_cell=json_cells)
        metadata = _cells(record, columns)
        for index, match in enumerate(_TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                field,
                (str(index), str(match.start()), str(match.end()), *metadata),
            )


def _nkjp(source: _RawSource, out: _WordTable) -> None:
    columns = tuple(
        name for name in source.columns("records") if name != "tokens"
    )
    out.start(("token_index", *_native_names(columns)))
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
                values.append(_json(value) if column in cells else "")
            out.write(word, record, "tokens", (str(i + 1), *values))


def _tag(node: dict[str, Any]) -> str:
    return str(node["tag"]).rsplit("}", 1)[-1]


def _children(node: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    return [child for child in node.get("children", []) if _tag(child) == tag]


def _text(node: dict[str, Any]) -> str:
    return (node.get("text") or "") + "".join(
        _text(child) + (child.get("tail") or "")
        for child in node.get("children", [])
    )


def _child_text(node: dict[str, Any]) -> str:
    return "".join(_text(child) for child in node.get("children", []))


def _ccpl_nodes(
    record: _Record, node: dict[str, Any], records: dict[str, _Record]
) -> Iterator[tuple[_Record, dict[str, Any]]]:
    if "record_path" in node:
        child = records[node["record_path"]]
        yield from _ccpl_nodes(
            child, json.loads(child.cells["record"]), records
        )
    elif _tag(node) in {"tok", "ns"}:
        yield record, node
    else:
        for child_node in node.get("children", []):
            yield from _ccpl_nodes(record, child_node, records)


def _ccpl_tokens(
    document: _Record, records: dict[str, _Record], out: _WordTable
) -> bool:
    emitted = False
    index = 0
    preceding_ns = ""
    previous = None
    for record, child in _ccpl_nodes(
        document, json.loads(document.cells["document"]), records
    ):
        if record != previous:
            index = 0
            preceding_ns = ""
            previous = record
        if _tag(child) == "ns":
            preceding_ns = _json(child)
            continue
        index += 1
        orth = _children(child, "orth")
        word = _text(orth[0]) if orth else ""
        out.write(
            word,
            record,
            "tok.orth",
            (
                record.cells["member"],
                record.cells.get("id", ""),
                str(index),
                preceding_ns,
                _json(_children(child, "lex")),
                _json(child),
                "",
            ),
        )
        preceding_ns = ""
        emitted = True
    return emitted


def _ccpl_empty(document: _Record, out: _WordTable) -> None:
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


def _ccpl(source: _RawSource, out: _WordTable) -> None:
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
            text = _unescape(document.cells["raw_xml"])
            words = re.findall(r"<orth>([^<]*)</orth>", text)
            if not words:
                _ccpl_empty(document, out)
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
                        _escape(f"<orth>{orth}</orth>"),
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
        if not _ccpl_tokens(document, records, out):
            _ccpl_empty(document, out)


def _kaikki(source: _RawSource, out: _WordTable) -> None:
    columns = source.columns("records")
    out.start(("headword", "sense_position", "item", *_native_names(columns)))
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
        headword = _value(record.cells["word"], json_cell=True)
        out.write(
            headword,
            record,
            "word",
            (_escape(headword), "", "", *_cells(record, columns)),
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
                                _escape(headword),
                                str(position) if position else "",
                                _json(item),
                                *minimal,
                            ),
                        )


def _korba(source: _RawSource, out: _WordTable) -> None:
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
            segmentation_word = _child_text(segmentation) if segment else ""
            fs = _children(node, "fs")
            fields = _children(fs[0], "f") if fs else []
            by_name = {
                f.get("attributes", {}).get("name", ""): f for f in fields
            }
            orth = _child_text(by_name["orth"]) if "orth" in by_name else ""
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
                    _escape(segment_id),
                    str(segment.number) if segment else "",
                    _escape(segmentation_word),
                    _escape(
                        segmentation.get("attributes", {}).get("corresp", "")
                    ),
                    _escape(orth),
                    _json(by_name.get("interps"))
                    if "interps" in by_name
                    else "",
                    _json(by_name.get("disamb"))
                    if "disamb" in by_name
                    else "",
                    _json(rest),
                    segment.cells["record"] if segment else "",
                ),
            )
        for segment_id, segment in segments.items():
            if segment_id in used_segments:
                continue
            data = json.loads(segment.cells["record"])
            word = _child_text(data)
            out.write(
                word,
                segment,
                "segmentation",
                (
                    segment.cells["member"],
                    "",
                    segment.cells["id"],
                    str(segment.number),
                    _escape(word),
                    _escape(data.get("attributes", {}).get("corresp", "")),
                    "",
                    "",
                    "",
                    "",
                    segment.cells["record"],
                ),
            )


def _wordnet(source: _RawSource, out: _WordTable) -> None:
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
        word = _unescape(record.cells["written_form"])
        prefix = (
            record.cells["lexicon"],
            record.cells["id"],
            record.cells["written_form"],
            record.cells["part_of_speech"],
        )
        senses = _children(node, "Sense")
        for sense in senses or [{}]:
            attrs = sense.get("attributes", {})
            synset_id = attrs.get("synset", "")
            out.write(
                word,
                record,
                "Lemma.writtenForm",
                (
                    *prefix,
                    _escape(attrs.get("id", "")),
                    _escape(synset_id),
                    _json(sense) if sense else "",
                    *synsets.get(synset_id, ("", "", "")),
                    record.cells["record"],
                ),
            )
        for form in _children(node, "Form"):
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
                        _json(form),
                        "",
                        "",
                        "",
                        record.cells["record"],
                    ),
                )


def _wfn(source: _RawSource, out: _WordTable) -> None:
    columns = source.columns("records")
    nodes = {
        record.cells["node_id"]: record.cells["word"]
        for record in source.records("records")
    }
    out.start((*_native_names(columns), "parent_word"))
    for record in source.records("records"):
        word = _unescape(record.cells["word"])
        out.write(
            word,
            record,
            "word",
            (
                *_cells(record, columns),
                nodes.get(record.cells["parent_id"], ""),
            ),
        )


def _mtg(source: _RawSource, out: _WordTable) -> None:
    out.start(
        ("headword", "header", "entry_text", "token_index", "start", "end")
    )
    for record in source.records("dictionary_entries"):
        headword = _unescape(record.cells["headword"])
        prefix = (record.cells["headword"], record.cells["header"])
        out.write(
            headword,
            record,
            "headword",
            (*prefix, record.cells["entry_text"], "", "", ""),
        )
        for index, match in enumerate(
            _TOKEN.finditer(_unescape(record.cells["entry_text"])), start=1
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


def _psych(source: _RawSource, out: _WordTable) -> None:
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
                    (*prefix, _escape(strong), "", "", ""),
                )
        text = _unescape(record.cells["text"])
        for index, match in enumerate(_TOKEN.finditer(text), start=1):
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


def _youth(source: _RawSource, out: _WordTable) -> None:
    columns = source.columns("records")
    out.start(("token_index", "start", "end", *_native_names(columns)))
    for record in source.records("records"):
        headword = _value(record.cells["słowo slangowe"], json_cell=True)
        if headword:
            out.write(
                headword,
                record,
                "słowo slangowe",
                ("", "", "", *_cells(record, columns)),
            )
        metadata = tuple(
            record.cells.get(name, "")
            if name not in {"tekst", "znaczenie wyrazów slangowych"}
            else ""
            for name in columns
        )
        text = _value(record.cells["tekst"], json_cell=True)
        for index, match in enumerate(_TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                "tekst",
                (str(index), str(match.start()), str(match.end()), *metadata),
            )


type Extractor = Callable[[_RawSource, _WordTable], None]

# Register one source at a time; each has its own native word table.
_SOURCE_READERS: dict[str, Extractor] = {
    "8tags": partial(_token_words, field="sentence", json_cells=True),
    "ban_pl": partial(_token_words, field="Text", json_cells=False),
    "ban_pl_vulgarisms": partial(
        _native_words, fields=("text",), table="lines"
    ),
    "ccpl": _ccpl,
    "it_english_borrowings": partial(
        _native_words,
        fields=("english", "polonized", "polish_equivalent"),
        lists=("english", "polonized", "polish_equivalent"),
    ),
    "kaikki_enwiktionary": _kaikki,
    "kaikki_plwiktionary": _kaikki,
    "klauze_dog_names": partial(_native_words, fields=("derivative", "gloss")),
    "korba": _korba,
    "morphynet": partial(_native_words, fields=("source_word", "target_word")),
    "mtg_sociolect_wojcik": _mtg,
    "nkjp1m": _nkjp,
    "obserwatorium_uw": partial(_native_words, fields=("headword",)),
    "ojikm_korpus": partial(_token_words, field="context", json_cells=True),
    "ojikm_slownik": partial(_native_words, fields=("headword",)),
    "plwordnet": _wordnet,
    "polimorf": partial(_native_words, fields=("form",)),
    "polish_wfn": _wfn,
    "polish_youth_slang_classification": _youth,
    "psychatog_mtg_slang": _psych,
    "sgjp": partial(_native_words, fields=("form",)),
    "slangu_pl": partial(_native_words, fields=("headword",)),
    "unisegments_metamorphosis": partial(_native_words, fields=("form",)),
    "wiktionary_prefixes": partial(
        _native_words,
        fields=("prefix", "variants", "examples"),
        lists=("variants", "examples"),
    ),
    "wiktionary_suffixes": partial(
        _native_words,
        fields=("suffix", "variants", "examples"),
        lists=("variants", "examples"),
    ),
    "zabawa_english_loans": partial(
        _native_words,
        fields=("loan", "english_model"),
        lists=("loan", "english_model"),
    ),
}


def _export_source(
    raw: _RawSource, root: Path, *, public: bool
) -> tuple[dict[str, object], int]:
    directory = root / raw.source
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as tmp:
        with ExitStack() as stack:
            out = _WordTable(stack, Path(tmp), raw.source, public=public)
            _SOURCE_READERS[raw.source](raw, out)
        table = out.table
        assert table is not None  # noqa: S101
        table.path = table.path.replace(directory / "words.tsv")
        table.sample_path = table.sample_path.replace(
            directory / "sample_words.tsv"
        )
        return table.summary(root), table.rows


def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Create word tables using only the completed Stage 00a exports."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = yaml.safe_load(
        (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    selected = opts.sources or tuple(sorted(raw_summary["tables"]))
    missing = set(selected) - _SOURCE_READERS.keys()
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
    if not opts.sources:
        summary["tables"] = {}
        summary["stats"]["per_source"] = {}
    public = public_source_ids(opts.sources_dir)
    for source in selected:
        raw = _RawSource(opts.raw_dir, source, raw_summary["tables"][source])
        table, count = _export_source(
            raw, opts.output_dir, public=source in public
        )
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
