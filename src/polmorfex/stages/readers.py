"""Format parsers and input discovery shared by the stages.

Every record is ``(form, lemmas)`` as written in the source; case
folding and filtering are up to each stage.
"""

import gzip
import json
from dataclasses import dataclass
from enum import IntFlag
from typing import TYPE_CHECKING

from polmorfex.sources import load_manifest, resolve_file_path
from polmorfex.stages.source_flags import SourceFlag

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.sources import SourceManifest

type Record = tuple[str, list[str]]
type Parser = Callable[[Iterable[str]], Iterator[Record]]
type AnnotatedRecord = tuple[str, list[str], int]
type RichRecord = tuple[str, list[str], int, str]

_MIN_PARALLEL_BYTES = 4 * 1024 * 1024
_TAB_TAG_COL = 2
_TAB_SEMANTIC_COL = 3
_TAB_QUALIFIER_COL = 4
_GER_TAG_MIN_PARTS = 3
_PARTICIPLE_TAG_MIN_PARTS = 4
_PARTICIPLE_GERUND_POS = frozenset({"ger", "pact", "pacta", "ppas"})
_NOMINAL_MODIFIER_POS = frozenset({"adj", "adja", "subst", "adv"})
_ARCHAIC_QUALIFIERS = frozenset({"daw.", "przest.", "arch.", "niezal."})
_DIALECT_QUALIFIERS = frozenset({"gwar.", "indyw.", "reg."})
_RARE_QUALIFIERS = frozenset({"rzad.", "hist."})
_COARSE_NOUN_POS = frozenset({"subst", "depr"})
_COARSE_ADJ_POS = frozenset({"adj", "adja", "adjp", "adjc"})
_COARSE_VERB_POS = frozenset(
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


class InflectionMeta(IntFlag):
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


def _is_base_participle_gerund_tag(parts: list[str]) -> bool:
    pos = parts[0]
    if pos == "ger":
        return (
            len(parts) >= _GER_TAG_MIN_PARTS
            and parts[1] == "sg"
            and "nom" in parts[2].split(".")
        )
    if pos in {"pact", "ppas"}:
        return (
            len(parts) >= _PARTICIPLE_TAG_MIN_PARTS
            and parts[1] == "sg"
            and "nom" in parts[2].split(".")
            and "m1" in parts[3].split(".")
        )
    return False


def _tag_pos_meta(tag: str) -> InflectionMeta:
    parts = tag.split(":")
    pos = parts[0]
    meta = (
        InflectionMeta.HAS_BREV
        if pos == "brev"
        else InflectionMeta.HAS_NON_BREV
    )
    if pos in _PARTICIPLE_GERUND_POS:
        meta |= InflectionMeta.HAS_PARTICIPLE_GERUND
        if _is_base_participle_gerund_tag(parts):
            meta |= InflectionMeta.HAS_BASE_PARTICIPLE_GERUND
    elif pos:
        meta |= InflectionMeta.HAS_NON_PARTICIPLE_GERUND
        if pos in _NOMINAL_MODIFIER_POS:
            meta |= InflectionMeta.HAS_NOMINAL_MODIFIER
    return meta


def _common_lemma_pos_flag(pos: str) -> InflectionMeta:
    if pos in _COARSE_NOUN_POS:
        return InflectionMeta.LEMMA_POS_N
    if pos in _COARSE_ADJ_POS:
        return InflectionMeta.LEMMA_POS_J
    if pos == "adv":
        return InflectionMeta.LEMMA_POS_R
    if pos in _COARSE_VERB_POS:
        return InflectionMeta.LEMMA_POS_V
    return InflectionMeta.NONE


def _qualifier_meta(raw_qual: str) -> InflectionMeta:
    if not raw_qual:
        return InflectionMeta.HAS_UNQUALIFIED
    tokens = {
        tok.strip()
        for part in raw_qual.split("|")
        for tok in part.split(",")
        if tok.strip()
    }
    if tokens & _ARCHAIC_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_ARCHAIC
    if tokens & _DIALECT_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_DIALECT
    if tokens & _RARE_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_RARE
    return InflectionMeta.HAS_UNQUALIFIED


def _tab_meta(parts: list[str]) -> int:
    tag = parts[_TAB_TAG_COL] if len(parts) > _TAB_TAG_COL else ""
    meta = _tag_pos_meta(tag)
    sem = (
        parts[_TAB_SEMANTIC_COL].strip()
        if len(parts) > _TAB_SEMANTIC_COL
        else ""
    )
    if not sem or "nazwa_pospolita" in sem.split("|"):
        meta |= InflectionMeta.HAS_COMMON
        meta |= _common_lemma_pos_flag(tag.split(":", 1)[0])
    else:
        meta |= InflectionMeta.HAS_PROPER
    qual = (
        parts[_TAB_QUALIFIER_COL].strip()
        if len(parts) > _TAB_QUALIFIER_COL
        else ""
    )
    meta |= _qualifier_meta(qual)
    return int(meta)


def _iter_tab_rows(lines: Iterable[str]) -> Iterator[list[str]]:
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
    for parts in _iter_tab_rows(lines):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_annotated(lines: Iterable[str]) -> Iterator[AnnotatedRecord]:
    """Parse Morfeusz rows with POS and proper-name metadata flags."""
    for parts in _iter_tab_rows(lines):
        yield parts[0], [parts[1].split(":", 1)[0]], _tab_meta(parts)


def parse_tab_rich(lines: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in _iter_tab_rows(lines):
        tag = parts[_TAB_TAG_COL].strip() if len(parts) > _TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], _tab_meta(parts), tag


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


def parse_nkjp_annotated(lines: Iterable[str]) -> Iterator[AnnotatedRecord]:
    """Parse NKJP1M JSON lines with POS/tag metadata flags."""
    for form, lemmas, meta, _ in parse_nkjp_rich(lines):
        yield form, lemmas, meta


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
                    int(_tag_pos_meta(tag)),
                    tag,
                )


def parse_metamorphosis_annotated(
    lines: Iterable[str],
) -> Iterator[AnnotatedRecord]:
    """Parse UniSegments rows marked as non-abbreviations."""
    flag = int(InflectionMeta.HAS_NON_BREV)
    for form, lemmas in parse_metamorphosis(lines):
        yield form, lemmas, flag


def parse_metamorphosis_rich(lines: Iterable[str]) -> Iterator[RichRecord]:
    """Parse UniSegments rows with non-brev flag and empty tag."""
    flag = int(InflectionMeta.HAS_NON_BREV)
    for form, lemmas in parse_metamorphosis(lines):
        yield form, lemmas, flag, ""


def _lines(path: Path, span: tuple[int, int] | None) -> Iterator[str]:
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
    """One file, or one byte range of it, to be read by a worker."""

    source: SourceFlag
    parser: Parser
    path: Path
    span: tuple[int, int] | None = None

    def records(self) -> Iterator[Record]:
        """Read and parse the input."""
        try:
            yield from self.parser(_lines(self.path, self.span))
        except (IndexError, KeyError, ValueError) as exc:
            where = f"{self.path} (bytes {self.span})"
            msg = f"Malformed input in {where}: {exc!r}"
            raise ValueError(msg) from exc

    def annotated_records(self) -> Iterator[AnnotatedRecord]:
        """Read and parse the input with ``InflectionMeta`` flags."""
        annotated_parsers: dict[
            Parser, Callable[[Iterable[str]], Iterator[AnnotatedRecord]]
        ] = {
            parse_tab: parse_tab_annotated,
            parse_nkjp: parse_nkjp_annotated,
            parse_metamorphosis: parse_metamorphosis_annotated,
        }
        parser = annotated_parsers.get(self.parser)
        try:
            if parser is not None:
                yield from parser(_lines(self.path, self.span))
            else:
                for form, lemmas in self.parser(_lines(self.path, self.span)):
                    yield form, lemmas, int(InflectionMeta.NONE)
        except (IndexError, KeyError, ValueError) as exc:
            where = f"{self.path} (bytes {self.span})"
            msg = f"Malformed input in {where}: {exc!r}"
            raise ValueError(msg) from exc

    def rich_records(self) -> Iterator[RichRecord]:
        """Read and parse with ``InflectionMeta`` flags and raw tag."""
        rich_parsers: dict[
            Parser, Callable[[Iterable[str]], Iterator[RichRecord]]
        ] = {
            parse_tab: parse_tab_rich,
            parse_nkjp: parse_nkjp_rich,
            parse_metamorphosis: parse_metamorphosis_rich,
        }
        parser = rich_parsers.get(self.parser)
        try:
            if parser is not None:
                yield from parser(_lines(self.path, self.span))
            else:
                for form, lemmas in self.parser(_lines(self.path, self.span)):
                    yield form, lemmas, int(InflectionMeta.NONE), ""
        except (IndexError, KeyError, ValueError) as exc:
            where = f"{self.path} (bytes {self.span})"
            msg = f"Malformed input in {where}: {exc!r}"
            raise ValueError(msg) from exc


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
    if num_chunks <= 1 or span < _MIN_PARALLEL_BYTES:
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


def _split_input(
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
    }
    inputs: list[SourceInput] = []
    for source in sources:
        parser, suffix, chunks = plan[source]
        manifest = load_manifest(
            sources_dir / source.source_id / "SOURCE.yaml"
        )
        for path in declared_files(manifest, downloads_dir, suffix):
            if chunks:
                inputs += _split_input(source, parser, path, chunks)
            else:
                inputs.append(SourceInput(source, parser, path))
    return inputs
