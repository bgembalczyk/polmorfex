"""Base class and shared parsing helpers for per-source readers."""

import gzip
import json
import re
from abc import ABC, abstractmethod
from enum import IntEnum
from typing import TYPE_CHECKING, Any, ClassVar, NamedTuple, Self, override

from polmorfex.core.functions import split_tsv_line
from polmorfex.sources import resolve_file_path

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.sources import SourceManifest


class Entry(NamedTuple):
    """One occurrence of a word; empty fields say nothing."""

    form: str
    lemma: str = ""
    pos: str = ""
    name_type: str = ""
    qualifiers: str = ""
    segmentation: str = ""
    affix: str = ""
    token: bool = False  # a running word of a corpus, counted
    formation: str = ""  # base and formants, joined by "+"
    origin: str = ""  # codes of the languages it was borrowed from
    # ``(word, other word, relation)``, which need not name ``form``
    links: tuple[tuple[str, str, str], ...] = ()
    # Original groups and annotations used by morphological analysis.
    inflection: tuple[tuple[str, ...], int, str] | None = None
    base_pos: str = ""
    # What a source put after ``:`` in a lemma to tell homonyms apart.
    homonym: str = ""


type EntryReader = Callable[[], Iterator[Entry]]
type Record = tuple[str, list[str]]
type Parser = Callable[[Iterable[str]], Iterator[Record]]
type RichRecord = tuple[str, list[str], int, str]

MIN_PARALLEL_BYTES = 4 * 1024 * 1024
TAB_TAG_COL = 2
TAB_SEMANTIC_COL = 3
TAB_QUALIFIER_COL = 4
GER_TAG_MIN_PARTS = 3
PARTICIPLE_TAG_MIN_PARTS = 4
PARTICIPLE_GERUND_POS = frozenset({"ger", "pact", "pacta", "ppas"})
NOMINAL_MODIFIER_POS = frozenset({"adj", "adja", "subst", "adv"})
ARCHAIC_QUALIFIERS = frozenset({"daw.", "przest.", "arch.", "niezal."})
DIALECT_QUALIFIERS = frozenset({"gwar.", "indyw.", "reg."})
RARE_QUALIFIERS = frozenset({"rzad.", "hist."})
COARSE_NOUN_POS = frozenset({"subst", "depr"})
COARSE_ADJ_POS = frozenset({"adj", "adja", "adjp", "adjc"})
COARSE_VERB_POS = frozenset(
    {
        "bedzie",
        "cond",
        "fin",
        "ger",
        "imps",
        "impt",
        "inf",
        "pact",
        "pant",
        "pcon",
        "ppas",
        "praet",
        "winien",
    }
)

# Links, mentions and censored words are not running text.
NOT_TEXT = re.compile(r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*")
TOKEN = re.compile(r"\w+(?:[-'\u2019]\w+)*")


class InflectionMeta(IntEnum):
    """Per-pair source metadata flags collected in Stage 02."""

    NONE = 0
    HAS_BREV = 1 << 0
    HAS_NON_BREV = 1 << 1
    HAS_PROPER = 1 << 2
    HAS_COMMON = 1 << 3
    HAS_PARTICIPLE_GERUND = 1 << 4
    HAS_NON_PARTICIPLE_GERUND = 1 << 5
    HAS_NOMINAL_MODIFIER = 1 << 6
    HAS_BASE_PARTICIPLE_GERUND = 1 << 7
    LEMMA_POS_N = 1 << 8
    LEMMA_POS_J = 1 << 9
    LEMMA_POS_R = 1 << 10
    LEMMA_POS_V = 1 << 11
    HAS_QUAL_ARCHAIC = 1 << 12
    HAS_QUAL_DIALECT = 1 << 13
    HAS_QUAL_RARE = 1 << 14
    HAS_UNQUALIFIED = 1 << 15


def is_base_participle_gerund_tag(parts: list[str]) -> bool:
    """Return True if ``parts`` is a citation gerund or participle."""
    pos = parts[0]
    if pos == "ger":
        return (
            len(parts) >= GER_TAG_MIN_PARTS
            and parts[1] == "sg"
            and "nom" in parts[2].split(".")
        )
    if pos in {"pact", "ppas"}:
        return (
            len(parts) >= PARTICIPLE_TAG_MIN_PARTS
            and parts[1] == "sg"
            and "nom" in parts[2].split(".")
            and "m1" in parts[3].split(".")
        )
    return False


def tag_pos_meta(tag: str) -> int:
    """Extract POS-derived ``InflectionMeta`` flags from ``tag``."""
    parts = tag.split(":")
    pos = parts[0]
    meta: int = (
        InflectionMeta.HAS_BREV
        if pos == "brev"
        else InflectionMeta.HAS_NON_BREV
    )
    if pos in PARTICIPLE_GERUND_POS:
        meta |= InflectionMeta.HAS_PARTICIPLE_GERUND
        if is_base_participle_gerund_tag(parts):
            meta |= InflectionMeta.HAS_BASE_PARTICIPLE_GERUND
    elif pos:
        meta |= InflectionMeta.HAS_NON_PARTICIPLE_GERUND
        if pos in NOMINAL_MODIFIER_POS:
            meta |= InflectionMeta.HAS_NOMINAL_MODIFIER
    return meta


def common_lemma_pos_flag(pos: str) -> InflectionMeta:
    """Map a Morfeusz POS tag to a coarse ``LEMMA_POS_*`` flag."""
    if pos in COARSE_NOUN_POS:
        return InflectionMeta.LEMMA_POS_N
    if pos in COARSE_ADJ_POS:
        return InflectionMeta.LEMMA_POS_J
    if pos == "adv":
        return InflectionMeta.LEMMA_POS_R
    if pos in COARSE_VERB_POS:
        return InflectionMeta.LEMMA_POS_V
    return InflectionMeta.NONE


def coarse_pos(tag: str) -> str:
    """Return ``N``, ``J``, ``R`` or ``V`` for a tag, else nothing."""
    flag = common_lemma_pos_flag(tag.split(":", 1)[0])
    return flag.name.removeprefix("LEMMA_POS_") if flag.name else ""


def qualifier_meta(raw_qual: str) -> InflectionMeta:
    """Map dictionary qualifiers to a single ``InflectionMeta`` flag."""
    if not raw_qual:
        return InflectionMeta.HAS_UNQUALIFIED
    tokens_set = {
        tok.strip()
        for part in raw_qual.split("|")
        for tok in part.split(",")
        if tok.strip()
    }
    if tokens_set & ARCHAIC_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_ARCHAIC
    if tokens_set & DIALECT_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_DIALECT
    if tokens_set & RARE_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_RARE
    return InflectionMeta.HAS_UNQUALIFIED


def tab_meta(parts: list[str]) -> int:
    """Compute ``InflectionMeta`` flags for a Morfeusz tab row."""
    tag = parts[TAB_TAG_COL] if len(parts) > TAB_TAG_COL else ""
    meta = tag_pos_meta(tag)
    sem = (
        parts[TAB_SEMANTIC_COL].strip()
        if len(parts) > TAB_SEMANTIC_COL
        else ""
    )
    if not sem or "nazwa_pospolita" in sem.split("|"):
        meta |= InflectionMeta.HAS_COMMON
        meta |= common_lemma_pos_flag(tag.split(":", 1)[0])
    else:
        meta |= InflectionMeta.HAS_PROPER
    qual = (
        parts[TAB_QUALIFIER_COL].strip()
        if len(parts) > TAB_QUALIFIER_COL
        else ""
    )
    meta |= qualifier_meta(qual)
    return int(meta)


def iter_tab_rows(lines_iter: Iterable[str]) -> Iterator[list[str]]:
    """Yield split data rows of a Morfeusz tab, skipping comments."""
    in_copyright = False
    for line in lines_iter:
        if line.startswith("#<COPYRIGHT>"):
            in_copyright = True
        elif line.startswith("#</COPYRIGHT>"):
            in_copyright = False
        elif not (in_copyright or line.startswith("#") or not line.strip()):
            yield line.split("\t")


def plain_as_rich(
    parser: Parser,
) -> Callable[[Iterable[str]], Iterator[RichRecord]]:
    """Wrap a plain ``Parser`` to emit empty metadata and tag fields."""

    def parse(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
        for form, lemmas in parser(lines_iter):
            yield form, lemmas, int(InflectionMeta.NONE), ""

    return parse


def lines(path: Path, span: tuple[int, int] | None) -> Iterator[str]:
    """Yield lines split on newlines only (U+2028 stays in the line)."""
    if span is None:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rb") as handle:
            for raw in handle:
                yield raw.decode("utf-8").rstrip("\r\n")
        return
    start, end = span
    with path.open("rb") as handle:
        handle.seek(start)
        while handle.tell() < end:
            yield handle.readline().decode("utf-8").rstrip("\r\n")


def find_tab_data_offset(plain_path: Path) -> int:
    """Return byte offset of the first data row in a Morfeusz tab."""
    in_copyright = False
    offset = 0
    with plain_path.open("rb") as handle:
        while line := handle.readline():
            if line.startswith(b"#<COPYRIGHT>"):
                in_copyright = True
            elif line.startswith(b"#</COPYRIGHT>"):
                in_copyright = False
            elif not (
                in_copyright or line.startswith(b"#") or not line.strip()
            ):
                break
            offset = handle.tell()
    return offset


def split_byte_ranges(
    file_path: Path,
    start_offset: int,
    num_chunks: int,
) -> list[tuple[int, int]]:
    """Split ``file_path`` into newline-aligned byte ranges."""
    file_size = file_path.stat().st_size
    if file_size <= start_offset:
        return []
    span = file_size - start_offset
    if num_chunks <= 1 or span < MIN_PARALLEL_BYTES:
        return [(start_offset, file_size)]

    step = max(1, span // num_chunks)
    ranges: list[tuple[int, int]] = []
    with file_path.open("rb") as handle:
        cursor = start_offset
        while cursor < file_size:
            target_end = min(file_size, cursor + step)
            if target_end < file_size:
                handle.seek(target_end)
                handle.readline()
                end = handle.tell()
            else:
                end = file_size
            if end > cursor:
                ranges.append((cursor, end))
            cursor = end
    return ranges


def declared_files(
    manifest: SourceManifest,
    downloads_dir: Path,
    suffix: str,
) -> list[Path]:
    """Resolve the manifest's files whose name ends with ``suffix``."""
    paths = [
        resolve_file_path(manifest, item, downloads_dir)
        for item in manifest.files
        if item.path.endswith(suffix)
    ]
    if not paths:
        msg = f"Source '{manifest.source_id}' declares no {suffix} file"
        raise ValueError(msg)
    return paths


def single_word(text: str) -> str:
    """Return ``text`` if it is one word, else nothing."""
    parts = text.split()
    return parts[0] if len(parts) == 1 else ""


def joined(values: set[str]) -> str:
    """Join non-empty values sorted and separated by ``|``."""
    return "|".join(sorted(values - {""}))


def text_lines(path: Path) -> Iterator[str]:
    """Yield UTF-8 lines from ``path``."""
    with path.open(encoding="utf-8") as handle:
        yield from handle


def cells(path: Path) -> Iterator[list[str]]:
    """Yield the rows of a TSV under its header."""
    rows = text_lines(path)
    next(rows)
    for line in rows:
        yield split_tsv_line(line)


def variants(cell: str, separators: str = "/,") -> Iterator[str]:
    """Split a cell listing spellings; leave out remarks and phrases."""
    for variant in re.split(f"[{separators}]", re.sub(r"\(.*?\)", "", cell)):
        if word := single_word(variant.strip(" ?")):
            yield word


def json_values(path: Path) -> Iterator[Any]:
    """Yield the JSON values of a file, on one line or many each."""
    text = path.read_text(encoding="utf-8").strip()
    decoder = json.JSONDecoder()
    position = 0
    while position < len(text):
        value, position = decoder.raw_decode(text, position)
        yield value
        while position < len(text) and text[position].isspace():
            position += 1


def tokens(text: str) -> Iterator[Entry]:
    """Split running text into counted words."""
    for token in TOKEN.findall(NOT_TEXT.sub(" ", text)):
        # An underscore is left by account names and hashtags.
        if "_" not in token:
            yield Entry(token, token=True)


def slang_headword(headword: str) -> Iterator[Entry]:
    """Split a slang headword into single-word entries."""
    for word in variants(headword, "/"):
        # ``w/e`` splits into letters; a hyphen starts a suffix.
        if len(word) > 1 and not word.startswith("-"):
            yield Entry(word, word, qualifiers="slang")


class Reader(ABC):
    """Base class for readers of every imported source."""

    source_id: ClassVar[str]
    files: ClassVar[tuple[str, ...]] = ()
    file_suffix: ClassVar[str] = ""

    def __init__(self, paths: tuple[Path, ...]) -> None:
        """Bind the resolved input file paths for this reader."""
        self.paths = paths

    @classmethod
    def from_manifest(
        cls,
        manifest: SourceManifest,
        downloads_dir: Path,
        workers: int = 1,
    ) -> list[Self]:
        """Build one or more reader slices from ``manifest``."""
        del workers
        if cls.file_suffix:
            paths = tuple(
                declared_files(manifest, downloads_dir, cls.file_suffix)
            )
        else:
            resolved = {
                item.path: resolve_file_path(manifest, item, downloads_dir)
                for item in manifest.files
            }
            paths = tuple(resolved[name] for name in cls.files)
        return [cls(paths)]

    @abstractmethod
    def read(self) -> Iterator[Entry]:
        """Yield ``Entry`` records parsed from this reader's input."""

    def __call__(self) -> Iterator[Entry]:
        """Allow using a reader instance as a zero-argument callable."""
        return self.read()


class SlangDictionaryReader(Reader):
    """Shared base for JSONL slang dictionaries with ``headword``."""

    @override
    def read(self) -> Iterator[Entry]:
        """Read headwords; definitions and examples describe them."""
        for entry in json_values(self.paths[0]):
            yield from slang_headword(entry["headword"])
