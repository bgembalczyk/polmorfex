"""Shared parallel collection, sampling, and summary helpers."""

import gzip
import hashlib
import json
import os
import time
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TextIO

import yaml

if TYPE_CHECKING:
    from collections.abc import Callable

CollectMode = Literal["lemmas", "words"]

BIT_MORPHYNET = 1 << 0
BIT_METAMORPHOSIS = 1 << 1
BIT_SGJP = 1 << 2
BIT_POLIMORF = 1 << 3
BIT_NKJP1M = 1 << 4

SOURCE_BITS: tuple[tuple[str, int], ...] = (
    ("morphynet", BIT_MORPHYNET),
    ("unisegments_metamorphosis", BIT_METAMORPHOSIS),
    ("sgjp", BIT_SGJP),
    ("polimorf", BIT_POLIMORF),
    ("nkjp1m", BIT_NKJP1M),
)

_CHUNK_SIZE = 1024 * 1024
_MIN_PARALLEL_BYTES = 4 * 1024 * 1024
DEFAULT_MAX_REMOVED_ROWS = 5000

DEFAULT_SOURCES_DIR = Path("data/sources")
DEFAULT_DOWNLOADS_DIR = Path("data/downloads")


@dataclass(frozen=True, slots=True)
class FilterRule:
    """Named exclusion rule applied to collected stage items."""

    name: str
    description: str
    matches: Callable[[str], bool]


def contains_cyrillic(item: str) -> bool:
    """Return True if ``item`` contains any Cyrillic character."""
    if item.isascii():
        return False
    return any(
        not ch.isascii() and "CYRILLIC" in unicodedata.name(ch, "")
        for ch in item
    )


def contains_non_latin_letter(item: str) -> bool:
    """Return True if ``item`` contains any non-Latin letter."""
    if item.isascii():
        return False
    return any(
        not ch.isascii()
        and ch.isalpha()
        and "LATIN" not in unicodedata.name(ch, "")
        for ch in item
    )


def starts_with_punctuation(item: str) -> bool:
    """Return True if ``item`` starts with Unicode punctuation."""
    return bool(item) and unicodedata.category(item[0]).startswith("P")


def starts_with_symbol(item: str) -> bool:
    """Return True if ``item`` starts with a Unicode symbol."""
    return bool(item) and unicodedata.category(item[0]).startswith("S")


STANDARD_FILTERS: tuple[FilterRule, ...] = (
    FilterRule(
        name="contains_cyrillic",
        description="Exclude entries containing any Cyrillic character.",
        matches=contains_cyrillic,
    ),
    FilterRule(
        name="contains_non_latin_letter",
        description="Exclude entries containing any non-Latin letter.",
        matches=contains_non_latin_letter,
    ),
    FilterRule(
        name="starts_with_punctuation",
        description="Exclude entries starting with Unicode punctuation.",
        matches=starts_with_punctuation,
    ),
    FilterRule(
        name="starts_with_symbol",
        description="Exclude entries starting with a Unicode symbol.",
        matches=starts_with_symbol,
    ),
)


@dataclass(frozen=True, slots=True)
class StageConfig:
    """Configuration for building a vocabulary stage."""

    stage_name: str
    description: str
    mode: CollectMode
    item_column: str
    output_filename: str
    sample_modulus: int
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = Path("data/stages")
    filters: tuple[FilterRule, ...] = ()
    max_removed_rows: int = DEFAULT_MAX_REMOVED_ROWS


@dataclass(frozen=True, slots=True)
class StageResult:
    """Summary of a completed vocabulary stage build."""

    data_path: Path
    sample_path: Path
    summary_path: Path
    total_exact_case: int
    case_variants_merged: int
    total_before_filter: int
    total_removed: int
    total_unique: int
    sample_rows: int
    removed_by_rule: dict[str, int]
    data_sha256: str
    sample_sha256: str
    elapsed_seconds: float
    workers: int


def is_word(token: str) -> bool:
    """Return True if ``token`` has at least one alphabetic char."""
    return any(ch.isalpha() for ch in token)


def _add_to_set(target: set[str], raw: str) -> None:
    token = raw.strip()
    if token and is_word(token):
        target.add(token)


def in_canary_sample(item: str, modulus: int) -> bool:
    """Return True if ``item`` belongs to the stable canary sample.

    Selection depends only on ``item.lower()`` and ``modulus`` so the
    sampled key set never shifts when sources or filters change.
    """
    if modulus <= 1:
        return True
    digest = hashlib.blake2b(
        item.lower().encode("utf-8"),
        digest_size=8,
    ).digest()
    return int.from_bytes(digest, "big") % modulus == 0


def find_tab_data_offset(plain_path: Path) -> int:
    """Return byte offset of the first data row in a Morfeusz tab."""
    in_copyright = False
    offset = 0
    with plain_path.open("rb") as handle:
        while line := handle.readline():
            if line.startswith(b"#<COPYRIGHT>"):
                in_copyright = True
                offset = handle.tell()
                continue
            if line.startswith(b"#</COPYRIGHT>"):
                in_copyright = False
                offset = handle.tell()
                continue
            if in_copyright or line.startswith(b"#") or not line.strip():
                offset = handle.tell()
                continue
            break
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


def split_lines(block: bytes) -> list[str]:
    """Split on newlines only, unlike ``str.splitlines``.

    Unicode separators such as U+2028 are valid inside JSON strings.
    """
    text = block.decode("utf-8").replace("\r\n", "\n")
    return text.removesuffix("\n").split("\n")


def _worker_morphynet(tsv_path: Path) -> tuple[int, set[str]]:
    found: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            _add_to_set(found, parts[0])
            _add_to_set(found, parts[1])
    return BIT_MORPHYNET, found


def _worker_metamorphosis(
    useg_path: Path,
    *,
    include_forms: bool,
) -> tuple[int, set[str]]:
    found: set[str] = set()
    with useg_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            if include_forms:
                _add_to_set(found, parts[0])
            for lemma_part in parts[1].split("|"):
                _add_to_set(found, lemma_part)
    return BIT_METAMORPHOSIS, found


def _worker_tab_chunk(
    plain_path: Path,
    start: int,
    end: int,
    bit: int,
    *,
    include_forms: bool,
) -> tuple[int, set[str]]:
    found: set[str] = set()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in split_lines(raw_block):
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if include_forms:
            _add_to_set(found, parts[0])
        _add_to_set(found, parts[1].split(":", 1)[0])
    return bit, found


def _worker_tab_gz(
    gz_path: Path,
    bit: int,
    *,
    include_forms: bool,
) -> tuple[int, set[str]]:
    found: set[str] = set()
    in_copyright = False
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#<COPYRIGHT>"):
                in_copyright = True
                continue
            if line.startswith("#</COPYRIGHT>"):
                in_copyright = False
                continue
            if in_copyright or line.startswith("#") or not line.strip():
                continue
            parts = line.rstrip("\r\n").split("\t")
            if include_forms:
                _add_to_set(found, parts[0])
            _add_to_set(found, parts[1].split(":", 1)[0])
    return bit, found


def _collect_nkjp_stream(
    handle: TextIO,
    *,
    include_forms: bool,
) -> set[str]:
    found: set[str] = set()
    for line in handle:
        record = json.loads(line)
        if include_forms:
            for token in record["tokens"]:
                _add_to_set(found, token)
        for lemma in record["lemmas"]:
            _add_to_set(found, lemma.split(":", 1)[0])
    return found


def _worker_nkjp_chunk(
    plain_path: Path,
    start: int,
    end: int,
    *,
    include_forms: bool,
) -> tuple[int, set[str]]:
    found: set[str] = set()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in split_lines(raw_block):
        if not line:
            continue
        record = json.loads(line)
        if include_forms:
            for token in record["tokens"]:
                _add_to_set(found, token)
        for lemma in record["lemmas"]:
            _add_to_set(found, lemma.split(":", 1)[0])
    return BIT_NKJP1M, found


def _worker_nkjp_gz(
    gz_path: Path,
    *,
    include_forms: bool,
) -> tuple[int, set[str]]:
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        return BIT_NKJP1M, _collect_nkjp_stream(
            handle,
            include_forms=include_forms,
        )


def _merge_results(
    results: list[tuple[int, set[str]]],
) -> tuple[dict[str, int], int]:
    exact_seen: set[str] = set()
    merged: dict[str, int] = {}
    for bit, found in results:
        exact_seen.update(found)
        for token in found:
            key = token.lower()
            merged[key] = merged.get(key, 0) | bit
    return merged, len(exact_seen)


def _build_tasks(
    cfg: StageConfig,
    workers: int,
) -> list[tuple[object, ...]]:
    include_forms = cfg.mode == "words"
    tasks: list[tuple[object, ...]] = [
        (
            "morphynet",
            cfg.sources_dir / "morphynet" / "pol.derivational.v1.tsv",
        ),
        (
            "metamorphosis",
            cfg.sources_dir
            / "unisegments_metamorphosis"
            / "pol-Metamorphosis.useg",
            include_forms,
        ),
    ]
    tab_chunks = max(1, workers // 2) if workers > 1 else 1
    nkjp_chunks = max(1, workers // 4) if workers > 1 else 1

    for plain, gz, bit in (
        (
            cfg.downloads_dir / "sgjp" / "sgjp-20261115.tab",
            cfg.downloads_dir / "sgjp" / "sgjp-20261115.tab.gz",
            BIT_SGJP,
        ),
        (
            cfg.downloads_dir / "polimorf" / "polimorf-20261115.tab",
            cfg.downloads_dir / "polimorf" / "polimorf-20261115.tab.gz",
            BIT_POLIMORF,
        ),
    ):
        if plain.is_file():
            offset = find_tab_data_offset(plain)
            tasks.extend(
                ("tab_chunk", plain, start, end, bit, include_forms)
                for start, end in split_byte_ranges(plain, offset, tab_chunks)
            )
        elif gz.is_file():
            tasks.append(("tab_gz", gz, bit, include_forms))
        else:
            msg = f"Neither {plain} nor {gz} exists"
            raise FileNotFoundError(msg)

    nkjp_dir = cfg.downloads_dir / "nkjp1m"
    for split in ("train", "dev", "test"):
        plain = nkjp_dir / f"nkjp1m_{split}.jsonl"
        gz = nkjp_dir / f"nkjp1m_{split}.jsonl.gz"
        if plain.is_file():
            tasks.extend(
                ("nkjp_chunk", plain, start, end, include_forms)
                for start, end in split_byte_ranges(plain, 0, nkjp_chunks)
            )
        elif gz.is_file():
            tasks.append(("nkjp_gz", gz, include_forms))
        else:
            msg = f"Neither {plain} nor {gz} exists"
            raise FileNotFoundError(msg)
    return tasks


def _run_task(task: tuple[object, ...]) -> tuple[int, set[str]]:
    try:
        return _dispatch_task(task)
    except (IndexError, KeyError, ValueError) as exc:
        msg = f"Malformed input in task {task!r}: {exc!r}"
        raise ValueError(msg) from exc


def _dispatch_task(task: tuple[object, ...]) -> tuple[int, set[str]]:
    kind = task[0]
    if kind == "morphynet" and isinstance(task[1], Path):
        return _worker_morphynet(task[1])
    if (
        kind == "metamorphosis"
        and isinstance(task[1], Path)
        and isinstance(task[2], bool)
    ):
        return _worker_metamorphosis(task[1], include_forms=task[2])
    if (
        kind == "tab_chunk"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], int)
        and isinstance(task[4], int)
        and isinstance(task[5], bool)
    ):
        return _worker_tab_chunk(
            task[1],
            task[2],
            task[3],
            task[4],
            include_forms=task[5],
        )
    if (
        kind == "tab_gz"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], bool)
    ):
        return _worker_tab_gz(task[1], task[2], include_forms=task[3])
    if (
        kind == "nkjp_chunk"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], int)
        and isinstance(task[4], bool)
    ):
        return _worker_nkjp_chunk(
            task[1],
            task[2],
            task[3],
            include_forms=task[4],
        )
    if (
        kind == "nkjp_gz"
        and isinstance(task[1], Path)
        and isinstance(task[2], bool)
    ):
        return _worker_nkjp_gz(task[1], include_forms=task[2])
    msg = f"Invalid stage task: {task!r}"
    raise ValueError(msg)


def _collect_items(
    cfg: StageConfig,
    workers: int,
) -> tuple[dict[str, int], int]:
    tasks = _build_tasks(cfg, workers)
    if workers <= 1:
        return _merge_results([_run_task(task) for task in tasks])
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return _merge_results(list(pool.map(_run_task, tasks)))


def _mask_label(mask: int) -> str:
    return "+".join(name for name, bit in SOURCE_BITS if mask & bit)


def compute_sha256(file_path: Path) -> str:
    """Compute lowercase hex SHA-256 of ``file_path``."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _format_sources(mask: int) -> str:
    return ",".join(sorted(name for name, bit in SOURCE_BITS if mask & bit))


def _format_row(item: str, mask: int) -> str:
    count = mask.bit_count()
    return (
        f"{item}\t"
        f"{1 if mask & BIT_MORPHYNET else 0}\t"
        f"{1 if mask & BIT_METAMORPHOSIS else 0}\t"
        f"{1 if mask & BIT_SGJP else 0}\t"
        f"{1 if mask & BIT_POLIMORF else 0}\t"
        f"{1 if mask & BIT_NKJP1M else 0}\t"
        f"{count}\n"
    )


def _format_compact_row(item: str, mask: int) -> str:
    return f"{item}\t{_format_sources(mask)}\n"


def _apply_filters(
    ordered: list[tuple[str, int]],
    cfg: StageConfig,
    compact_header: str,
    *,
    extra_removed: dict[str, tuple[str, dict[str, int]]] | None = None,
) -> tuple[
    list[tuple[str, int]],
    dict[str, int],
    list[dict[str, object]],
]:
    if not cfg.filters and not extra_removed:
        return ordered, {}, []

    kept: list[tuple[str, int]] = []
    matched_by_rule: dict[str, list[tuple[str, int]]] = {
        rule.name: [] for rule in cfg.filters
    }

    for item, mask in ordered:
        excluded = False
        for rule in cfg.filters:
            if rule.matches(item):
                matched_by_rule[rule.name].append((item, mask))
                excluded = True
        if not excluded:
            kept.append((item, mask))

    removed_dir = cfg.output_dir / "removed"
    removed_dir.mkdir(parents=True, exist_ok=True)
    extra_rules = extra_removed or {}
    expected_names = {f"{rule.name}.tsv" for rule in cfg.filters} | {
        f"{name}.tsv" for name in extra_rules
    }
    for existing in removed_dir.glob("*.tsv"):
        if existing.name not in expected_names:
            existing.unlink()

    removed_counts: dict[str, int] = {}
    rule_summaries: list[dict[str, object]] = []
    all_rule_outputs: list[tuple[str, str, list[tuple[str, int]]]] = [
        (rule.name, rule.description, matched_by_rule[rule.name])
        for rule in cfg.filters
    ]
    all_rule_outputs.extend(
        (name, desc, sorted(bucket.items()))
        for name, (desc, bucket) in extra_rules.items()
    )

    for name, description, matches in all_rule_outputs:
        removed_counts[name] = len(matches)
        out_path = removed_dir / f"{name}.tsv"
        written = matches[: cfg.max_removed_rows]
        with out_path.open("w", encoding="utf-8", newline="\n") as out:
            out.write(compact_header)
            for item, mask in written:
                out.write(_format_compact_row(item, mask))
        rule_summaries.append(
            {
                "name": name,
                "description": description,
                "removed_count": len(matches),
                "file": f"removed/{out_path.name}",
                "written_rows": len(written),
                "truncated": len(matches) > len(written),
            }
        )
    return kept, removed_counts, rule_summaries


def load_stage_tsv(tsv_path: Path) -> dict[str, int]:
    """Load a stage TSV into an ``{item: bitmask}`` mapping."""
    if not tsv_path.is_file():
        msg = (
            f"Required input stage file not found: {tsv_path}. "
            "Run the preceding stage first."
        )
        raise FileNotFoundError(msg)
    items: dict[str, int] = {}
    with tsv_path.open("r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\r\n").split("\t")
        bit_cols = [
            (idx, bit)
            for idx, col in enumerate(header)
            for name, bit in SOURCE_BITS
            if col == f"in_{name}"
        ]
        # Fallback alias for in_metamorphosis -> BIT_METAMORPHOSIS
        if not any(bit == BIT_METAMORPHOSIS for _, bit in bit_cols):
            for idx, col in enumerate(header):
                if col == "in_metamorphosis":
                    bit_cols.append((idx, BIT_METAMORPHOSIS))
        if not bit_cols:
            msg = f"No in_<source> columns in header of {tsv_path}"
            raise ValueError(msg)
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header):
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            mask = 0
            for idx, bit in bit_cols:
                if parts[idx] == "1":
                    mask |= bit
            items[parts[0]] = mask
    return items


@dataclass(frozen=True, slots=True)
class StageWriteRequest:
    """Inputs for writing filtered stage outputs and summary."""

    cfg: StageConfig
    items: dict[str, int]
    total_exact_case: int
    elapsed_start: float
    worker_count: int
    extra_removed: dict[str, tuple[str, dict[str, int]]] | None = None
    upstream_stage: dict[str, object] | None = None


def write_stage_outputs(req: StageWriteRequest) -> StageResult:
    """Filter items and write TSV, sample, removed logs, and summary."""
    cfg = req.cfg
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    data_path = cfg.output_dir / cfg.output_filename
    sample_path = cfg.output_dir / "sample.tsv"
    summary_path = cfg.output_dir / "SUMMARY.yaml"
    # ponytail: an interrupted run has no SUMMARY.yaml, but its tables
    # may be a mix of old and new; swap files atomically if it matters.
    summary_path.unlink(missing_ok=True)

    columns = [
        cfg.item_column,
        "in_morphynet",
        "in_metamorphosis",
        "in_sgjp",
        "in_polimorf",
        "in_nkjp1m",
        "source_count",
    ]
    header_line = "\t".join(columns) + "\n"
    compact_columns = [cfg.item_column, "sources"]
    compact_header = "\t".join(compact_columns) + "\n"

    ordered_all = sorted(req.items.items())
    total_before_filter = len(ordered_all)
    case_variants_merged = max(0, req.total_exact_case - total_before_filter)
    ordered, removed_by_rule, rule_summaries = _apply_filters(
        ordered_all,
        cfg,
        compact_header,
        extra_removed=req.extra_removed,
    )
    extra_unique_removed: set[str] = set()
    if req.extra_removed:
        for _, bucket in req.extra_removed.values():
            extra_unique_removed.update(bucket)
    total_removed = (total_before_filter - len(ordered)) + len(
        extra_unique_removed
    )

    per_source: Counter[str] = Counter()
    by_source_count: Counter[int] = Counter()
    by_combination: Counter[int] = Counter()
    sample_rows = 0

    with (
        data_path.open("w", encoding="utf-8", newline="\n") as data_out,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_out,
    ):
        data_out.write(header_line)
        sample_out.write(compact_header)
        for item, mask in ordered:
            count = mask.bit_count()
            by_source_count[count] += 1
            by_combination[mask] += 1
            for name, bit in SOURCE_BITS:
                if mask & bit:
                    per_source[name] += 1
            data_out.write(_format_row(item, mask))
            if in_canary_sample(item, cfg.sample_modulus):
                sample_out.write(_format_compact_row(item, mask))
                sample_rows += 1

    data_sha256 = compute_sha256(data_path)
    sample_sha256 = compute_sha256(sample_path)
    elapsed = round(time.perf_counter() - req.elapsed_start, 2)

    summary: dict[str, object] = {
        "stage": cfg.stage_name,
        "mode": cfg.mode,
        "case_normalization": "lowercase",
        "description": cfg.description,
    }
    if req.upstream_stage is not None:
        summary["upstream_stage"] = req.upstream_stage
    summary["output_file"] = {
        "path": data_path.name,
        "storage": "local",
        "format": "tsv",
        "encoding": "utf-8",
        "bytes": data_path.stat().st_size,
        "sha256": data_sha256,
        "columns": columns,
    }
    summary["sample_file"] = {
        "path": sample_path.name,
        "storage": "git",
        "selection": f"blake2b(item.lower()) % {cfg.sample_modulus} == 0",
        "columns": compact_columns,
        "rows": sample_rows,
        "bytes": sample_path.stat().st_size,
        "sha256": sample_sha256,
    }
    summary["stats"] = {
        "total_exact_case": req.total_exact_case,
        "case_variants_merged": case_variants_merged,
        "total_before_filter": total_before_filter + len(extra_unique_removed),
        "total_removed_unique": total_removed,
        "total_unique": len(ordered),
        "per_source": {name: per_source[name] for name, _ in SOURCE_BITS},
        "by_source_count": {
            str(k): by_source_count[k] for k in sorted(by_source_count)
        },
        "by_source_combination": {
            _mask_label(mask): count
            for mask, count in by_combination.most_common()
        },
    }
    if rule_summaries:
        summary["filtering"] = {
            "total_before_filter": (
                total_before_filter + len(extra_unique_removed)
            ),
            "total_removed_unique": total_removed,
            "total_after_filter": len(ordered),
            "rules": rule_summaries,
        }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    return StageResult(
        data_path=data_path,
        sample_path=sample_path,
        summary_path=summary_path,
        total_exact_case=req.total_exact_case,
        case_variants_merged=case_variants_merged,
        total_before_filter=total_before_filter + len(extra_unique_removed),
        total_removed=total_removed,
        total_unique=len(ordered),
        sample_rows=sample_rows,
        removed_by_rule=removed_by_rule,
        data_sha256=data_sha256,
        sample_sha256=sample_sha256,
        elapsed_seconds=elapsed,
        workers=req.worker_count,
    )


def build_vocabulary_stage(
    cfg: StageConfig,
    *,
    workers: int | None = None,
) -> StageResult:
    """Collect unique lemmas or words and write stage artifacts."""
    t0 = time.perf_counter()
    worker_count = (
        max(1, workers) if workers is not None else max(1, os.cpu_count() or 1)
    )
    items, total_exact_case = _collect_items(cfg, worker_count)
    return write_stage_outputs(
        StageWriteRequest(
            cfg=cfg,
            items=items,
            total_exact_case=total_exact_case,
            elapsed_start=t0,
            worker_count=worker_count,
        )
    )
