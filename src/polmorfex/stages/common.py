"""Shared filtering, sampling, and summary helpers."""

import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.filters import FilterRule, apply_filters
from polmorfex.stages.output import (
    DEFAULT_MAX_REMOVED_ROWS,
    write_removed_logs,
)
from polmorfex.stages.parallel import parallel_map, worker_count
from polmorfex.stages.readers import SourceInput, find_inputs
from polmorfex.stages.sampling import in_canary_sample
from polmorfex.stages.source_flags import (
    ALL_SOURCES,
    flag_columns,
    format_flags,
    format_sources,
    source_names,
)

if TYPE_CHECKING:
    from collections.abc import Iterable


DEFAULT_SOURCES_DIR = Path("data/sources")
DEFAULT_DOWNLOADS_DIR = Path("data/downloads")


@dataclass(frozen=True, slots=True)
class StageConfig:
    """Configuration for building the base-lemma stage."""

    stage_name: str
    description: str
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


def _collect_items_from(source: SourceInput) -> tuple[int, set[str]]:
    found: set[str] = set()
    for _, lemmas in source.records():
        for lemma in lemmas:
            _add_to_set(found, lemma)
    return source.source, found


def _merge_results(
    results: Iterable[tuple[int, set[str]]],
) -> tuple[dict[str, int], int]:
    exact_seen: set[str] = set()
    merged: dict[str, int] = {}
    for bit, found in results:
        exact_seen.update(found)
        for token in found:
            key = token.lower()
            merged[key] = merged.get(key, 0) | bit
    return merged, len(exact_seen)


def _collect_items(
    cfg: StageConfig,
    workers: int,
) -> tuple[dict[str, int], int]:
    inputs = find_inputs(
        cfg.sources_dir, cfg.downloads_dir, workers, ALL_SOURCES
    )
    return _merge_results(parallel_map(_collect_items_from, inputs, workers))


def _format_compact_row(item: str, mask: int) -> str:
    return f"{item}\t{format_sources(mask)}\n"


def write_stage_outputs(
    cfg: StageConfig,
    items: dict[str, int],
    *,
    total_exact_case: int,
    elapsed_start: float,
    worker_count: int,
) -> StageResult:
    """Filter items and write TSV, sample, removed logs, and summary."""
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    data_path = cfg.output_dir / cfg.output_filename
    sample_path = cfg.output_dir / "sample.tsv"
    summary_path = cfg.output_dir / "SUMMARY.yaml"
    # ponytail: an interrupted run has no SUMMARY.yaml, but its tables
    # may be a mix of old and new; swap files atomically if it matters.
    summary_path.unlink(missing_ok=True)

    columns = [cfg.item_column, *flag_columns(ALL_SOURCES)]
    header_line = "\t".join(columns) + "\n"
    compact_columns = [cfg.item_column, "sources"]
    compact_header = "\t".join(compact_columns) + "\n"

    ordered_all = sorted(items.items())
    total_before_filter = len(ordered_all)
    case_variants_merged = max(0, total_exact_case - total_before_filter)
    ordered, removed = apply_filters(ordered_all, cfg.filters, str)
    removed_by_rule, rule_summaries = write_removed_logs(
        cfg.output_dir,
        removed,
        key_header=cfg.item_column,
        key_text=str,
        max_rows=cfg.max_removed_rows,
    )
    total_removed = total_before_filter - len(ordered)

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
            per_source.update(source_names(mask))
            data_out.write(f"{item}\t{format_flags(mask, ALL_SOURCES)}\n")
            if in_canary_sample(item, cfg.sample_modulus):
                sample_out.write(_format_compact_row(item, mask))
                sample_rows += 1

    data_sha256 = compute_sha256(data_path)
    sample_sha256 = compute_sha256(sample_path)
    elapsed = round(time.perf_counter() - elapsed_start, 2)

    summary: dict[str, object] = {
        "stage": cfg.stage_name,
        "mode": "lemmas",
        "case_normalization": "lowercase",
        "description": cfg.description,
    }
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
        "total_exact_case": total_exact_case,
        "case_variants_merged": case_variants_merged,
        "total_before_filter": total_before_filter,
        "total_removed_unique": total_removed,
        "total_unique": len(ordered),
        "per_source": {
            source.source_id: per_source[source.source_id]
            for source in ALL_SOURCES
        },
        "by_source_count": {
            str(k): by_source_count[k] for k in sorted(by_source_count)
        },
        "by_source_combination": {
            "+".join(source_names(mask)): count
            for mask, count in by_combination.most_common()
        },
    }
    if rule_summaries:
        summary["filtering"] = {
            "total_before_filter": total_before_filter,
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
        total_exact_case=total_exact_case,
        case_variants_merged=case_variants_merged,
        total_before_filter=total_before_filter,
        total_removed=total_removed,
        total_unique=len(ordered),
        sample_rows=sample_rows,
        removed_by_rule=removed_by_rule,
        data_sha256=data_sha256,
        sample_sha256=sample_sha256,
        elapsed_seconds=elapsed,
        workers=worker_count,
    )


def build_vocabulary_stage(
    cfg: StageConfig,
    *,
    workers: int | None = None,
) -> StageResult:
    """Collect unique base lemmas and write stage artifacts."""
    t0 = time.perf_counter()
    count = worker_count(workers)
    items, total_exact_case = _collect_items(cfg, count)
    return write_stage_outputs(
        cfg,
        items,
        total_exact_case=total_exact_case,
        elapsed_start=t0,
        worker_count=count,
    )
