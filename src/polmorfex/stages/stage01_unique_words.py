"""Stage 01: collect all unique words across imported sources."""

import gzip
import hashlib
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

import yaml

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

DEFAULT_SOURCES_DIR = Path("data/sources")
DEFAULT_DOWNLOADS_DIR = Path("data/downloads")
DEFAULT_OUTPUT_DIR = Path("data/stages/01_unique_words")


@dataclass(frozen=True, slots=True)
class Stage01Paths:
    """Input and output directories for Stage 01."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR


@dataclass(frozen=True, slots=True)
class Stage01Result:
    """Summary of a completed Stage 01 build."""

    words_path: Path
    summary_path: Path
    total_unique_words: int
    total_unique_lower: int
    words_sha256: str
    elapsed_seconds: float
    workers: int


def _is_word(token: str) -> bool:
    return any(ch.isalpha() for ch in token)


def _add_to_set(target: set[str], raw: str) -> None:
    token = raw.strip()
    if token and _is_word(token):
        target.add(token)


def _find_tab_data_offset(plain_path: Path) -> int:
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


def _split_byte_ranges(
    file_path: Path,
    start_offset: int,
    num_chunks: int,
) -> list[tuple[int, int]]:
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


def _worker_morphynet(tsv_path: Path) -> tuple[int, set[str]]:
    found: set[str] = set()
    with tsv_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            _add_to_set(found, parts[0])
            _add_to_set(found, parts[1])
    return BIT_MORPHYNET, found


def _worker_metamorphosis(useg_path: Path) -> tuple[int, set[str]]:
    found: set[str] = set()
    with useg_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            _add_to_set(found, parts[0])
            for lemma_part in parts[1].split("|"):
                _add_to_set(found, lemma_part)
    return BIT_METAMORPHOSIS, found


def _worker_tab_chunk(
    plain_path: Path,
    start: int,
    end: int,
    bit: int,
) -> tuple[int, set[str]]:
    found: set[str] = set()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in raw_block.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        _add_to_set(found, parts[0])
        _add_to_set(found, parts[1].split(":", 1)[0])
    return bit, found


def _worker_tab_gz(gz_path: Path, bit: int) -> tuple[int, set[str]]:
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
            _add_to_set(found, parts[0])
            _add_to_set(found, parts[1].split(":", 1)[0])
    return bit, found


def _collect_nkjp_stream(handle: TextIO) -> set[str]:
    found: set[str] = set()
    for line in handle:
        record = json.loads(line)
        for token in record["tokens"]:
            _add_to_set(found, token)
        for lemma in record["lemmas"]:
            _add_to_set(found, lemma.split(":", 1)[0])
    return found


def _worker_nkjp_chunk(
    plain_path: Path,
    start: int,
    end: int,
) -> tuple[int, set[str]]:
    found: set[str] = set()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in raw_block.decode("utf-8").splitlines():
        if not line:
            continue
        record = json.loads(line)
        for token in record["tokens"]:
            _add_to_set(found, token)
        for lemma in record["lemmas"]:
            _add_to_set(found, lemma.split(":", 1)[0])
    return BIT_NKJP1M, found


def _worker_nkjp_gz(gz_path: Path) -> tuple[int, set[str]]:
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        return BIT_NKJP1M, _collect_nkjp_stream(handle)


def _merge_results(
    results: list[tuple[int, set[str]]],
) -> dict[str, int]:
    words: dict[str, int] = {}
    for bit, found in results:
        for token in found:
            words[token] = words.get(token, 0) | bit
    return words


def _build_tasks(
    cfg: Stage01Paths,
    workers: int,
) -> list[tuple[object, ...]]:
    """Build worker task tuples across all 5 sources."""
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
            offset = _find_tab_data_offset(plain)
            tasks.extend(
                ("tab_chunk", plain, start, end, bit)
                for start, end in _split_byte_ranges(plain, offset, tab_chunks)
            )
        elif gz.is_file():
            tasks.append(("tab_gz", gz, bit))
        else:
            msg = f"Neither {plain} nor {gz} exists"
            raise FileNotFoundError(msg)

    nkjp_dir = cfg.downloads_dir / "nkjp1m"
    for split in ("train", "dev", "test"):
        plain = nkjp_dir / f"nkjp1m_{split}.jsonl"
        gz = nkjp_dir / f"nkjp1m_{split}.jsonl.gz"
        if plain.is_file():
            tasks.extend(
                ("nkjp_chunk", plain, start, end)
                for start, end in _split_byte_ranges(plain, 0, nkjp_chunks)
            )
        elif gz.is_file():
            tasks.append(("nkjp_gz", gz))
        else:
            msg = f"Neither {plain} nor {gz} exists"
            raise FileNotFoundError(msg)
    return tasks


def _run_task(task: tuple[object, ...]) -> tuple[int, set[str]]:
    kind = task[0]
    if kind == "morphynet" and isinstance(task[1], Path):
        return _worker_morphynet(task[1])
    if kind == "metamorphosis" and isinstance(task[1], Path):
        return _worker_metamorphosis(task[1])
    if (
        kind == "tab_chunk"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], int)
        and isinstance(task[4], int)
    ):
        return _worker_tab_chunk(task[1], task[2], task[3], task[4])
    if (
        kind == "tab_gz"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
    ):
        return _worker_tab_gz(task[1], task[2])
    if (
        kind == "nkjp_chunk"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], int)
    ):
        return _worker_nkjp_chunk(task[1], task[2], task[3])
    if kind == "nkjp_gz" and isinstance(task[1], Path):
        return _worker_nkjp_gz(task[1])
    msg = f"Invalid stage01 task: {task!r}"
    raise ValueError(msg)


def _collect_all_words(
    cfg: Stage01Paths,
    workers: int,
) -> dict[str, int]:
    tasks = _build_tasks(cfg, workers)
    if workers <= 1:
        return _merge_results([_run_task(task) for task in tasks])
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return _merge_results(list(pool.map(_run_task, tasks)))


def _mask_label(mask: int) -> str:
    return "+".join(name for name, bit in SOURCE_BITS if mask & bit)


def _compute_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def build_stage01(
    paths: Stage01Paths | None = None,
    *,
    workers: int | None = None,
) -> Stage01Result:
    """Collect unique words across all 5 sources and write outputs."""
    t0 = time.perf_counter()
    cfg = paths if paths is not None else Stage01Paths()
    worker_count = (
        max(1, workers) if workers is not None else max(1, os.cpu_count() or 1)
    )
    words = _collect_all_words(cfg, worker_count)

    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    words_path = cfg.output_dir / "words.tsv"
    summary_path = cfg.output_dir / "SUMMARY.yaml"

    per_source: Counter[str] = Counter()
    by_source_count: Counter[int] = Counter()
    by_combination: Counter[int] = Counter()
    lower_set: set[str] = set()

    ordered = sorted(
        words.items(), key=lambda pair: (pair[0].lower(), pair[0])
    )

    with words_path.open("w", encoding="utf-8", newline="\n") as out:
        out.write(
            "word\tword_lower\tin_morphynet\tin_metamorphosis\t"
            "in_sgjp\tin_polimorf\tin_nkjp1m\tsource_count\n"
        )
        for word, mask in ordered:
            lower = word.lower()
            lower_set.add(lower)
            count = mask.bit_count()
            by_source_count[count] += 1
            by_combination[mask] += 1
            for name, bit in SOURCE_BITS:
                if mask & bit:
                    per_source[name] += 1
            out.write(
                f"{word}\t{lower}\t"
                f"{1 if mask & BIT_MORPHYNET else 0}\t"
                f"{1 if mask & BIT_METAMORPHOSIS else 0}\t"
                f"{1 if mask & BIT_SGJP else 0}\t"
                f"{1 if mask & BIT_POLIMORF else 0}\t"
                f"{1 if mask & BIT_NKJP1M else 0}\t"
                f"{count}\n"
            )

    words_sha256 = _compute_sha256(words_path)
    elapsed = round(time.perf_counter() - t0, 2)
    summary = {
        "stage": "01_unique_words",
        "description": (
            "All unique alphabetic words (forms and base lemmas, exact case) "
            "collected across all 5 imported Polish datasets."
        ),
        "output_file": {
            "path": words_path.name,
            "format": "tsv",
            "encoding": "utf-8",
            "bytes": words_path.stat().st_size,
            "sha256": words_sha256,
            "columns": [
                "word",
                "word_lower",
                "in_morphynet",
                "in_metamorphosis",
                "in_sgjp",
                "in_polimorf",
                "in_nkjp1m",
                "source_count",
            ],
        },
        "stats": {
            "total_unique_words": len(ordered),
            "total_unique_lower": len(lower_set),
            "per_source": {name: per_source[name] for name, _ in SOURCE_BITS},
            "by_source_count": {
                str(k): by_source_count[k] for k in sorted(by_source_count)
            },
            "by_source_combination": {
                _mask_label(mask): count
                for mask, count in by_combination.most_common()
            },
        },
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    return Stage01Result(
        words_path=words_path,
        summary_path=summary_path,
        total_unique_words=len(ordered),
        total_unique_lower=len(lower_set),
        words_sha256=words_sha256,
        elapsed_seconds=elapsed,
        workers=worker_count,
    )


def main() -> None:
    """Run Stage 01 builder with default repository paths."""
    result = build_stage01()
    sys.stdout.write(
        f"Stage 01 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): "
        f"{result.total_unique_words} unique words "
        f"({result.total_unique_lower} lowercase) -> {result.words_path}\n"
        f"Summary written to {result.summary_path}\n"
    )


if __name__ == "__main__":
    main()
