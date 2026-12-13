"""Stage 02: expand Stage 01 base lemmas into all unique word forms."""

import gzip
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from polmorfex.stages.common import (
    BIT_METAMORPHOSIS,
    BIT_NKJP1M,
    BIT_POLIMORF,
    BIT_SGJP,
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    STANDARD_FILTERS,
    StageConfig,
    StageResult,
    StageWriteRequest,
    compute_sha256,
    find_tab_data_offset,
    is_word,
    load_stage_tsv,
    split_byte_ranges,
    write_stage_outputs,
)
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE01_DIR,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/02_unique_words")
DEFAULT_SAMPLE_MODULUS = 1500

_WORKER_STATE: dict[str, frozenset[str]] = {}


def _init_allowed_lemmas(stage01_lemmas_path: Path) -> None:
    lemmas: set[str] = set()
    with stage01_lemmas_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            lemmas.add(line.split("\t", 1)[0])
    _WORKER_STATE["allowed"] = frozenset(lemmas)


def _record_form(
    raw_form: str,
    kept: set[str],
    rejected: set[str],
    exact: set[str],
    *,
    lemma_allowed: bool,
) -> None:
    token = raw_form.strip()
    if not token or not is_word(token):
        return
    exact.add(token)
    lower = token.lower()
    if lemma_allowed:
        kept.add(lower)
    else:
        rejected.add(lower)


def _worker_metamorphosis(
    useg_path: Path,
    allowed: frozenset[str],
) -> tuple[int, set[str], set[str], set[str]]:
    kept: set[str] = set()
    rejected: set[str] = set()
    exact: set[str] = set()
    with useg_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            lemma_parts = [
                part.strip().lower()
                for part in parts[1].split("|")
                if part.strip()
            ]
            lemma_allowed = bool(lemma_parts) and all(
                part in allowed for part in lemma_parts
            )
            _record_form(
                parts[0],
                kept,
                rejected,
                exact,
                lemma_allowed=lemma_allowed,
            )
    return BIT_METAMORPHOSIS, kept, rejected, exact


def _worker_tab_chunk(
    plain_path: Path,
    start: int,
    end: int,
    bit: int,
    allowed: frozenset[str],
) -> tuple[int, set[str], set[str], set[str]]:
    kept: set[str] = set()
    rejected: set[str] = set()
    exact: set[str] = set()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in raw_block.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        base_lemma = parts[1].split(":", 1)[0].strip().lower()
        _record_form(
            parts[0],
            kept,
            rejected,
            exact,
            lemma_allowed=base_lemma in allowed,
        )
    return bit, kept, rejected, exact


def _worker_tab_gz(
    gz_path: Path,
    bit: int,
    allowed: frozenset[str],
) -> tuple[int, set[str], set[str], set[str]]:
    kept: set[str] = set()
    rejected: set[str] = set()
    exact: set[str] = set()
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
            base_lemma = parts[1].split(":", 1)[0].strip().lower()
            _record_form(
                parts[0],
                kept,
                rejected,
                exact,
                lemma_allowed=base_lemma in allowed,
            )
    return bit, kept, rejected, exact


def _worker_nkjp_chunk(
    plain_path: Path,
    start: int,
    end: int,
    allowed: frozenset[str],
) -> tuple[int, set[str], set[str], set[str]]:
    kept: set[str] = set()
    rejected: set[str] = set()
    exact: set[str] = set()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in raw_block.decode("utf-8").splitlines():
        if not line:
            continue
        record = json.loads(line)
        for token, lemma in zip(
            record["tokens"],
            record["lemmas"],
            strict=True,
        ):
            base_lemma = lemma.split(":", 1)[0].strip().lower()
            _record_form(
                token,
                kept,
                rejected,
                exact,
                lemma_allowed=base_lemma in allowed,
            )
    return BIT_NKJP1M, kept, rejected, exact


def _worker_nkjp_gz(
    gz_path: Path,
    allowed: frozenset[str],
) -> tuple[int, set[str], set[str], set[str]]:
    kept: set[str] = set()
    rejected: set[str] = set()
    exact: set[str] = set()
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            for token, lemma in zip(
                record["tokens"],
                record["lemmas"],
                strict=True,
            ):
                base_lemma = lemma.split(":", 1)[0].strip().lower()
                _record_form(
                    token,
                    kept,
                    rejected,
                    exact,
                    lemma_allowed=base_lemma in allowed,
                )
    return BIT_NKJP1M, kept, rejected, exact


def _build_tasks(
    sources_dir: Path,
    downloads_dir: Path,
    workers: int,
) -> list[tuple[object, ...]]:
    tasks: list[tuple[object, ...]] = [
        (
            "metamorphosis",
            sources_dir
            / "unisegments_metamorphosis"
            / "pol-Metamorphosis.useg",
        ),
    ]
    tab_chunks = max(1, workers // 2) if workers > 1 else 1
    nkjp_chunks = max(1, workers // 4) if workers > 1 else 1

    for plain, gz, bit in (
        (
            downloads_dir / "sgjp" / "sgjp-20261115.tab",
            downloads_dir / "sgjp" / "sgjp-20261115.tab.gz",
            BIT_SGJP,
        ),
        (
            downloads_dir / "polimorf" / "polimorf-20261115.tab",
            downloads_dir / "polimorf" / "polimorf-20261115.tab.gz",
            BIT_POLIMORF,
        ),
    ):
        if plain.is_file():
            offset = find_tab_data_offset(plain)
            tasks.extend(
                ("tab_chunk", plain, start, end, bit)
                for start, end in split_byte_ranges(plain, offset, tab_chunks)
            )
        elif gz.is_file():
            tasks.append(("tab_gz", gz, bit))
        else:
            msg = f"Neither {plain} nor {gz} exists"
            raise FileNotFoundError(msg)

    nkjp_dir = downloads_dir / "nkjp1m"
    for split in ("train", "dev", "test"):
        plain = nkjp_dir / f"nkjp1m_{split}.jsonl"
        gz = nkjp_dir / f"nkjp1m_{split}.jsonl.gz"
        if plain.is_file():
            tasks.extend(
                ("nkjp_chunk", plain, start, end)
                for start, end in split_byte_ranges(plain, 0, nkjp_chunks)
            )
        elif gz.is_file():
            tasks.append(("nkjp_gz", gz))
        else:
            msg = f"Neither {plain} nor {gz} exists"
            raise FileNotFoundError(msg)
    return tasks


def _run_task(
    task: tuple[object, ...],
) -> tuple[int, set[str], set[str], set[str]]:
    allowed = _WORKER_STATE["allowed"]
    kind = task[0]
    if kind == "metamorphosis" and isinstance(task[1], Path):
        return _worker_metamorphosis(task[1], allowed)
    if (
        kind == "tab_chunk"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], int)
        and isinstance(task[4], int)
    ):
        return _worker_tab_chunk(task[1], task[2], task[3], task[4], allowed)
    if (
        kind == "tab_gz"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
    ):
        return _worker_tab_gz(task[1], task[2], allowed)
    if (
        kind == "nkjp_chunk"
        and isinstance(task[1], Path)
        and isinstance(task[2], int)
        and isinstance(task[3], int)
    ):
        return _worker_nkjp_chunk(task[1], task[2], task[3], allowed)
    if kind == "nkjp_gz" and isinstance(task[1], Path):
        return _worker_nkjp_gz(task[1], allowed)
    msg = f"Invalid stage02 task: {task!r}"
    raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Stage02Options:
    """Paths and sampling parameters for Stage 02."""

    stage01_dir: Path = DEFAULT_STAGE01_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS


def build_stage02(
    options: Stage02Options | None = None,
    *,
    workers: int | None = None,
) -> StageResult:
    """Build Stage 02 words derived from Stage 01 base lemmas."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage02Options()
    worker_count = (
        max(1, workers) if workers is not None else max(1, os.cpu_count() or 1)
    )
    stage01_path = opts.stage01_dir / "lemmas.tsv"
    stage01_items = load_stage_tsv(stage01_path)
    stage01_sha256 = compute_sha256(stage01_path)

    tasks = _build_tasks(opts.sources_dir, opts.downloads_dir, worker_count)
    if worker_count <= 1:
        _init_allowed_lemmas(stage01_path)
        worker_outputs = [_run_task(task) for task in tasks]
    else:
        with ProcessPoolExecutor(
            max_workers=worker_count,
            initializer=_init_allowed_lemmas,
            initargs=(stage01_path,),
        ) as pool:
            worker_outputs = list(pool.map(_run_task, tasks))

    words: dict[str, int] = dict(stage01_items)
    rejected_candidates: dict[str, int] = {}
    exact_seen: set[str] = set(stage01_items)

    for bit, kept, rejected, exact in worker_outputs:
        exact_seen.update(exact)
        for form in kept:
            words[form] = words.get(form, 0) | bit
        for form in rejected:
            rejected_candidates[form] = rejected_candidates.get(form, 0) | bit

    # Keep only forms that never appeared under an accepted lemma.
    orphan_removed = {
        form: mask
        for form, mask in rejected_candidates.items()
        if form not in words
    }

    cfg = StageConfig(
        stage_name="02_unique_words",
        description=(
            "All unique lowercase alphabetic words (Stage 01 base lemmas "
            "plus inflected forms whose base lemma is in Stage 01), "
            "applying the same non-Latin, punctuation, and symbol filters."
        ),
        mode="words",
        item_column="word",
        output_filename="words.tsv",
        sample_modulus=opts.sample_modulus,
        sources_dir=opts.sources_dir,
        downloads_dir=opts.downloads_dir,
        output_dir=opts.output_dir,
        filters=STANDARD_FILTERS,
    )
    return write_stage_outputs(
        StageWriteRequest(
            cfg=cfg,
            items=words,
            total_exact_case=len(exact_seen),
            extra_removed={
                "lemma_not_in_stage01": (
                    (
                        "Exclude inflected forms whose base lemma was not "
                        "accepted in Stage 01."
                    ),
                    orphan_removed,
                ),
            },
            upstream_stage={
                "stage": "01_base_lemmas",
                "file": str(stage01_path),
                "lemmas": len(stage01_items),
                "sha256": stage01_sha256,
            },
            elapsed_start=t0,
            worker_count=worker_count,
        )
    )


def main() -> None:
    """Run Stage 02 builder with default repository paths."""
    result = build_stage02()
    sys.stdout.write(
        f"Stage 02 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): "
        f"{result.total_unique} unique words "
        f"(merged {result.case_variants_merged} case variants, "
        f"removed {result.total_removed}) -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


if __name__ == "__main__":
    main()
