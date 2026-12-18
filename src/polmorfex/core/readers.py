"""Format parsers and input discovery shared by the stages.

Every record is ``(form, lemmas)`` as written in the source; case
folding and filtering are up to each stage.
"""

import gzip
import json
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from enum import IntEnum
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SourceFlag
from polmorfex.sources import find_manifest, resolve_file_path

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.sources import SourceManifest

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
    tokens = {
        tok.strip()
        for part in raw_qual.split("|")
        for tok in part.split(",")
        if tok.strip()
    }
    if tokens & ARCHAIC_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_ARCHAIC
    if tokens & DIALECT_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_DIALECT
    if tokens & RARE_QUALIFIERS:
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


def iter_tab_rows(lines: Iterable[str]) -> Iterator[list[str]]:
    """Yield split data rows of a Morfeusz tab, skipping comments."""
    in_copyright = False
    for line in lines:
        if line.startswith("#<COPYRIGHT>"):
            in_copyright = True
        elif line.startswith("#</COPYRIGHT>"):
            in_copyright = False
        elif not (in_copyright or line.startswith("#") or not line.strip()):
            yield line.split("\t")


def parse_morphynet(lines: Iterable[str]) -> Iterator[Record]:
    """Parse derivations; both words of a row count as lemmas."""
    for line in lines:
        parts = line.split("\t")
        yield "", [parts[0], parts[1]]


def parse_metamorphosis(lines: Iterable[str]) -> Iterator[Record]:
    """Parse UniSegments rows; lemmas are separated by ``|``."""
    for line in lines:
        parts = line.split("\t")
        yield parts[0], parts[1].split("|")


def parse_tab(lines: Iterable[str]) -> Iterator[Record]:
    """Parse a Morfeusz dictionary, skipping comments and copyright."""
    for parts in iter_tab_rows(lines):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_annotated(
    lines: Iterable[str],
) -> Iterator[tuple[str, list[str], int]]:
    """Parse Morfeusz rows with POS and proper-name metadata flags."""
    for form, lemmas, meta, _ in parse_tab_rich(lines):
        yield form, lemmas, meta


def parse_tab_rich(lines: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in iter_tab_rows(lines):
        tag = parts[TAB_TAG_COL].strip() if len(parts) > TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], tab_meta(parts), tag


def parse_nkjp(lines: Iterable[str]) -> Iterator[Record]:
    """Parse NKJP1M JSON lines, one sentence per line."""
    for line in lines:
        if not line:
            continue
        sentence = json.loads(line)
        for token, lemma in zip(
            sentence["tokens"], sentence["lemmas"], strict=True
        ):
            yield token, [lemma.split(":", 1)[0]]


def parse_nkjp_rich(lines: Iterable[str]) -> Iterator[RichRecord]:
    """Parse NKJP1M JSON lines with metadata flags and raw tag."""
    for line in lines:
        if not line:
            continue
        sentence = json.loads(line)
        tags = sentence.get("tags") or sentence.get("poses")
        tokens = sentence["tokens"]
        lemmas = sentence["lemmas"]
        if tags is None:
            for token, lemma in zip(tokens, lemmas, strict=True):
                yield (
                    token,
                    [lemma.split(":", 1)[0]],
                    int(InflectionMeta.NONE),
                    "",
                )
        else:
            for token, lemma, tag in zip(tokens, lemmas, tags, strict=True):
                yield (
                    token,
                    [lemma.split(":", 1)[0]],
                    int(tag_pos_meta(tag)),
                    tag,
                )


TEI_NS = "{http://www.tei-c.org/ns/1.0}"
XML_ID_ATTR = "{http://www.w3.org/XML/1998/namespace}id"
KORBA_MORPH_SUFFIX = "ann_morphosyntax.xml"


def collect_korba_msds(
    interps_elem: ET.Element,
) -> dict[str, tuple[str, str, str]]:
    """Map KORBA MSD symbol ids to ``(base, ctag, msd)`` tuples."""
    msds: dict[str, tuple[str, str, str]] = {}
    for lex in interps_elem:
        base = ""
        ctag = ""
        for field in lex:
            fname = field.attrib.get("name")
            if fname == "base":
                elem = field.find(f"{TEI_NS}string")
                if elem is not None and elem.text:
                    base = elem.text
            elif fname == "ctag":
                sym = field.find(f"{TEI_NS}symbol")
                if sym is not None:
                    ctag = sym.attrib.get("value", "")
            elif fname == "msd":
                for sym in field.iter(f"{TEI_NS}symbol"):
                    msd_id = sym.attrib.get(XML_ID_ATTR)
                    if msd_id:
                        msds[msd_id] = (
                            base,
                            ctag,
                            sym.attrib.get("value", ""),
                        )
    return msds


def parse_korba_disamb(disamb_elem: ET.Element) -> tuple[str | None, str]:
    """Read the disambiguated MSD id and interpretation string."""
    choice_id: str | None = None
    interp = ""
    report = disamb_elem.find(f"{TEI_NS}fs")
    if report is None:
        return None, ""
    for field in report:
        fname = field.attrib.get("name")
        if fname == "choice":
            fval = field.attrib.get("fVal", "")
            if fval.startswith("#"):
                choice_id = fval[1:]
        elif fname == "interpretation":
            elem = field.find(f"{TEI_NS}string")
            if elem is not None and elem.text:
                interp = elem.text
    return choice_id, interp


def korba_segment_record(seg: ET.Element) -> RichRecord | None:
    """Parse one KORBA TEI ``<seg>`` element into a ``RichRecord``."""
    fs = seg.find(f"{TEI_NS}fs")
    if fs is None:
        return None
    orth = ""
    msds: dict[str, tuple[str, str, str]] = {}
    choice_id: str | None = None
    interp = ""
    for field in fs:
        fname = field.attrib.get("name")
        if fname == "orth":
            elem = field.find(f"{TEI_NS}string")
            if elem is not None and elem.text:
                orth = elem.text
        elif fname == "interps":
            msds = collect_korba_msds(field)
        elif fname == "disamb":
            choice_id, interp = parse_korba_disamb(field)
    if choice_id and choice_id in msds:
        base, ctag, msd = msds[choice_id]
        tag = f"{ctag}:{msd}" if msd else ctag
    elif interp:
        parts = interp.split(":")
        base = parts[0]
        tag = ":".join(parts[1:])
    else:
        return None
    lemma = base.split(":", 1)[0]
    meta = int(tag_pos_meta(tag) | InflectionMeta.HAS_QUAL_ARCHAIC)
    return orth, [lemma], meta, tag


def parse_korba_xml(xml_bytes: bytes) -> Iterator[RichRecord]:
    """Parse one KORBA TEI ``ann_morphosyntax.xml`` document."""
    # Archive integrity is verified by SHA-256 before reading.
    root = ET.fromstring(xml_bytes)  # noqa: S314
    for seg in root.iter(f"{TEI_NS}seg"):
        record = korba_segment_record(seg)
        if record is not None:
            yield record


def parse_korba(lines: Iterable[str]) -> Iterator[Record]:
    """Parse one KORBA TEI XML stream into plain ``(form, lemmas)``."""
    payload = "\n".join(lines).encode("utf-8")
    for form, lemmas, _, _ in parse_korba_xml(payload):
        yield form, lemmas


def parse_korba_rich(lines: Iterable[str]) -> Iterator[RichRecord]:
    """Parse one KORBA TEI XML stream with archaic metadata and tag."""
    payload = "\n".join(lines).encode("utf-8")
    yield from parse_korba_xml(payload)


def parse_metamorphosis_rich(lines: Iterable[str]) -> Iterator[RichRecord]:
    """Parse UniSegments rows with non-brev flag and empty tag."""
    flag = int(InflectionMeta.HAS_NON_BREV)
    for form, lemmas in parse_metamorphosis(lines):
        yield form, lemmas, flag, ""


def plain_as_rich(
    parser: Parser,
) -> Callable[[Iterable[str]], Iterator[RichRecord]]:
    """Wrap a plain ``Parser`` to emit empty metadata and tag fields."""

    def parse(lines: Iterable[str]) -> Iterator[RichRecord]:
        for form, lemmas in parser(lines):
            yield form, lemmas, int(InflectionMeta.NONE), ""

    return parse


RICH_PARSERS: dict[Parser, Callable[[Iterable[str]], Iterator[RichRecord]]] = {
    parse_tab: parse_tab_rich,
    parse_nkjp: parse_nkjp_rich,
    parse_metamorphosis: parse_metamorphosis_rich,
    parse_korba: parse_korba_rich,
}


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


@dataclass(frozen=True, slots=True)
class SourceInput:
    """One file, byte range, or zip member slice for a worker."""

    source: SourceFlag
    parser: Parser
    path: Path
    span: tuple[int, int] | None = None
    members: tuple[str, ...] | None = None

    def parse_with[T](
        self,
        parser: Callable[[Iterable[str]], Iterator[T]],
    ) -> Iterator[T]:
        """Read the input through ``parser``."""
        try:
            yield from parser(lines(self.path, self.span))
        except (IndexError, KeyError, ValueError) as exc:
            where = f"{self.path} (bytes {self.span})"
            msg = f"Malformed input in {where}: {exc!r}"
            raise ValueError(msg) from exc

    def _iter_korba_zip(self) -> Iterator[RichRecord]:
        assert self.members is not None  # noqa: S101
        with zipfile.ZipFile(self.path) as archive:
            for member in self.members:
                try:
                    yield from parse_korba_xml(archive.read(member))
                except (ET.ParseError, KeyError, ValueError) as exc:
                    where = f"{self.path}:{member}"
                    msg = f"Malformed input in {where}: {exc!r}"
                    raise ValueError(msg) from exc

    def records(self) -> Iterator[Record]:
        """Read and parse the input."""
        if self.members is not None:
            for form, lemmas, _, _ in self._iter_korba_zip():
                yield form, lemmas
            return
        yield from self.parse_with(self.parser)

    def rich_records(self) -> Iterator[RichRecord]:
        """Read and parse with ``InflectionMeta`` flags and raw tag."""
        if self.members is not None:
            return self._iter_korba_zip()
        parser = RICH_PARSERS.get(self.parser)
        if parser is not None:
            return self.parse_with(parser)
        return self.parse_with(plain_as_rich(self.parser))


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


def split_input(
    source: SourceFlag,
    parser: Parser,
    packed: Path,
    chunks: int,
) -> list[SourceInput]:
    """Prefer an unpacked copy, which can be read in byte ranges."""
    plain = packed.with_suffix("")
    if plain.is_file():
        start = find_tab_data_offset(plain) if parser is parse_tab else 0
        return [
            SourceInput(source, parser, plain, span)
            for span in split_byte_ranges(plain, start, chunks)
        ]
    if packed.is_file():
        return [SourceInput(source, parser, packed)]
    msg = f"Neither {plain} nor {packed} exists"
    raise FileNotFoundError(msg)


def split_zip_members(
    source: SourceFlag,
    parser: Parser,
    archive_path: Path,
    chunks: int,
) -> list[SourceInput]:
    """Split KORBA morphosyntax XML members into round-robin chunks."""
    if not archive_path.is_file():
        msg = f"Archive {archive_path} does not exist"
        raise FileNotFoundError(msg)
    with zipfile.ZipFile(archive_path) as archive:
        members = sorted(
            name
            for name in archive.namelist()
            if name.endswith(KORBA_MORPH_SUFFIX)
        )
    if not members:
        msg = f"No {KORBA_MORPH_SUFFIX} files found in {archive_path}"
        raise ValueError(msg)
    bucket_count = max(1, min(chunks, len(members)))
    # Round-robin distributes large and small XML files evenly.
    buckets = [tuple(members[i::bucket_count]) for i in range(bucket_count)]
    return [
        SourceInput(source, parser, archive_path, members=bucket)
        for bucket in buckets
    ]


def find_inputs(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
    sources: tuple[SourceFlag, ...],
) -> list[SourceInput]:
    """List the inputs of ``sources``, as named by their manifests."""
    plan: dict[SourceFlag, tuple[Parser, str, int]] = {
        SourceFlag.MORPHYNET: (parse_morphynet, ".tsv", 0),
        SourceFlag.UNISEGMENTS_METAMORPHOSIS: (
            parse_metamorphosis,
            ".useg",
            0,
        ),
        SourceFlag.SGJP: (parse_tab, ".tab.gz", max(1, workers // 2)),
        SourceFlag.POLIMORF: (parse_tab, ".tab.gz", max(1, workers // 2)),
        SourceFlag.NKJP1M: (parse_nkjp, ".jsonl.gz", max(1, workers // 4)),
        SourceFlag.KORBA: (parse_korba, ".zip", max(1, workers)),
    }
    inputs: list[SourceInput] = []
    for source in sources:
        parser, suffix, chunks = plan[source]
        manifest = find_manifest(sources_dir, source.source_id)
        for path in declared_files(manifest, downloads_dir, suffix):
            if suffix == ".zip":
                inputs += split_zip_members(source, parser, path, chunks)
            elif chunks:
                inputs += split_input(source, parser, path, chunks)
            else:
                inputs.append(SourceInput(source, parser, path))
    return inputs
