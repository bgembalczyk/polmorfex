"""Collect all unique base lemmas across the imported sources."""

import time
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.filters import STANDARD_FILTERS, apply_filters
from polmorfex.core.io import (
    DEFAULT_MAX_REMOVED_ROWS,
    prepare_output_dir,
    write_removed_logs,
    write_summary_yaml,
)
from polmorfex.core.morphology import is_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    BASE_LEMMAS_DIRNAME,
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    LEMMAS_FILENAME,
)
from polmorfex.core.readers import SourceInput, find_inputs
from polmorfex.core.sampling import ITEM_SELECTION_FMT, in_canary_sample
from polmorfex.core.source_flags import (
    ALL_SOURCES,
    SourceFlag,
    flag_columns,
    format_flags,
    format_sources,
    source_names,
)
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

DEFAULT_SAMPLE_MODULUS = 100
_ITEM_COLUMN = "lemma"
_SAMPLE_FILENAME = "sample.tsv"


@dataclass(frozen=True, slots=True)
class BaseLemmasOptions:
    """Paths and parameters for the base-lemma collection."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS
    max_removed_rows: int = DEFAULT_MAX_REMOVED_ROWS
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class BaseLemmasResult:
    """Summary of a completed base-lemma collection."""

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


def _collect_lemmas_from(source: SourceInput) -> tuple[int, set[str]]:
    found: set[str] = set()
    for _, lemmas in source.records():
        for lemma in lemmas:
            token = lemma.strip()
            if token and is_word(token):
                found.add(token)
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


def _collect_lemmas(
    opts: BaseLemmasOptions,
    workers: int,
) -> tuple[dict[str, int], int]:
    inputs = find_inputs(
        opts.sources_dir, opts.downloads_dir, workers, ALL_SOURCES
    )
    return _merge_results(parallel_map(_collect_lemmas_from, inputs, workers))


def _description() -> str:
    return (
        "All unique lowercase alphabetic base lemmas (homonym suffixes "
        "stripped, case variants merged) collected across all "
        f"{len(SourceFlag)} imported "
        "Polish datasets, excluding entries with non-Latin letters "
        "(Cyrillic, Greek, etc.) or starting with punctuation or symbols."
    )


def collect_base_lemmas(
    options: BaseLemmasOptions | None = None,
) -> BaseLemmasResult:
    """Collect the unique base lemmas and write their artifacts."""
    t0 = time.perf_counter()
    opts = options if options is not None else BaseLemmasOptions()
    workers = worker_count(opts.workers)
    items, total_exact_case = _collect_lemmas(opts, workers)

    summary_path = prepare_output_dir(opts.output_dir)
    data_path = opts.output_dir / LEMMAS_FILENAME
    sample_path = opts.output_dir / _SAMPLE_FILENAME

    columns = [_ITEM_COLUMN, *flag_columns(ALL_SOURCES)]
    compact_columns = [_ITEM_COLUMN, "sources"]

    ordered_all = sorted(items.items())
    total_before_filter = len(ordered_all)
    case_variants_merged = max(0, total_exact_case - total_before_filter)
    ordered, removed = apply_filters(ordered_all, STANDARD_FILTERS, str)
    removed_by_rule, rule_summaries = write_removed_logs(
        opts.output_dir,
        removed,
        key_header=_ITEM_COLUMN,
        key_text=str,
        max_rows=opts.max_removed_rows,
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
        data_out.write("\t".join(columns) + "\n")
        sample_out.write("\t".join(compact_columns) + "\n")
        for item, mask in ordered:
            by_source_count[mask.bit_count()] += 1
            by_combination[mask] += 1
            per_source.update(source_names(mask))
            data_out.write(f"{item}\t{format_flags(mask, ALL_SOURCES)}\n")
            if in_canary_sample(item, opts.sample_modulus):
                sample_out.write(f"{item}\t{format_sources(mask)}\n")
                sample_rows += 1

    data_sha256 = compute_sha256(data_path)
    sample_sha256 = compute_sha256(sample_path)
    summary: dict[str, object] = {
        "stage": BASE_LEMMAS_DIRNAME,
        "mode": "lemmas",
        "case_normalization": "lowercase",
        "description": _description(),
        "output_file": {
            "path": data_path.name,
            "storage": "local",
            "format": "tsv",
            "encoding": "utf-8",
            "bytes": data_path.stat().st_size,
            "sha256": data_sha256,
            "columns": columns,
        },
        "sample_file": {
            "path": sample_path.name,
            "storage": "git",
            "selection": ITEM_SELECTION_FMT.format(
                item="item", modulus=opts.sample_modulus
            ),
            "columns": compact_columns,
            "rows": sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": sample_sha256,
        },
        "stats": {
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
        },
    }
    if rule_summaries:
        summary["filtering"] = {
            "total_before_filter": total_before_filter,
            "total_removed_unique": total_removed,
            "total_after_filter": len(ordered),
            "rules": rule_summaries,
        }
    write_summary_yaml(summary_path, summary)

    return BaseLemmasResult(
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
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=workers,
    )
