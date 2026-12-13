"""Stage 02: expand Stage 01 lemmas into unique words with origins."""

import gzip
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from polmorfex.stages.common import (
    BIT_METAMORPHOSIS,
    BIT_MORPHYNET,
    BIT_NKJP1M,
    BIT_POLIMORF,
    BIT_SGJP,
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_MAX_REMOVED_ROWS,
    DEFAULT_SOURCES_DIR,
    SOURCE_BITS,
    STANDARD_FILTERS,
    StageResult,
    compute_sha256,
    find_tab_data_offset,
    in_canary_sample,
    is_word,
    load_stage_tsv,
    split_byte_ranges,
)
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE01_DIR,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/02_unique_words")
DEFAULT_SAMPLE_MODULUS = 1500

type LemmaValue = str | set[str]
type WorkerOutput = tuple[int, dict[str, LemmaValue], set[str], set[str]]

_WORKER_STATE: dict[str, frozenset[str]] = {}


@dataclass(frozen=True, slots=True)
class Stage02Options:
    """Paths and sampling parameters for Stage 02."""

    stage01_dir: Path = DEFAULT_STAGE01_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS
    max_removed_rows: int = DEFAULT_MAX_REMOVED_ROWS


@dataclass(slots=True)
class _FormAccumulator:
    """Per-worker accumulator for kept, rejected, and exact forms."""

    kept: dict[str, LemmaValue] = field(default_factory=dict)
    rejected: set[str] = field(default_factory=set)
    exact: set[str] = field(default_factory=set)

    def record(
        self,
        raw_form: str,
        lemmas: list[str],
        *,
        lemma_allowed: bool,
    ) -> None:
        token = raw_form.strip()
        if not token or not is_word(token):
            return
        self.exact.add(token)
        lower = token.lower()
        if lemma_allowed:
            for lemma in lemmas:
                _add_form_lemma(self.kept, lower, lemma)
        else:
            self.rejected.add(lower)


@dataclass(frozen=True, slots=True)
class _WriteStats:
    """Aggregated counts computed while writing Stage 02 outputs."""

    per_source: Counter[str]
    by_source_count: Counter[int]
    by_combination: Counter[int]
    sample_rows: int
    multi_lemma_words: int
    with_deriv_parents: int


def _init_allowed_lemmas(stage01_lemmas_path: Path) -> None:
    lemmas: set[str] = set()
    with stage01_lemmas_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            lemmas.add(line.split("\t", 1)[0])
    _WORKER_STATE["allowed"] = frozenset(lemmas)


def _add_form_lemma(
    mapping: dict[str, LemmaValue],
    form: str,
    lemma: str,
) -> None:
    existing = mapping.get(form)
    if existing is None:
        mapping[form] = lemma
    elif isinstance(existing, str):
        if existing != lemma:
            mapping[form] = {existing, lemma}
    else:
        existing.add(lemma)


def _merge_lemma_value(
    mapping: dict[str, LemmaValue],
    form: str,
    value: LemmaValue,
) -> None:
    if isinstance(value, str):
        _add_form_lemma(mapping, form, value)
        return
    for lemma in value:
        _add_form_lemma(mapping, form, lemma)


def _worker_metamorphosis(
    useg_path: Path,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _FormAccumulator()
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
            acc.record(parts[0], lemma_parts, lemma_allowed=lemma_allowed)
    return BIT_METAMORPHOSIS, acc.kept, acc.rejected, acc.exact


def _worker_tab_chunk(
    plain_path: Path,
    start: int,
    end: int,
    bit: int,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _FormAccumulator()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in raw_block.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        base_lemma = parts[1].split(":", 1)[0].strip().lower()
        acc.record(
            parts[0],
            [base_lemma],
            lemma_allowed=base_lemma in allowed,
        )
    return bit, acc.kept, acc.rejected, acc.exact


def _worker_tab_gz(
    gz_path: Path,
    bit: int,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _FormAccumulator()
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
            acc.record(
                parts[0],
                [base_lemma],
                lemma_allowed=base_lemma in allowed,
            )
    return bit, acc.kept, acc.rejected, acc.exact


def _worker_nkjp_chunk(
    plain_path: Path,
    start: int,
    end: int,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _FormAccumulator()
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
            acc.record(
                token,
                [base_lemma],
                lemma_allowed=base_lemma in allowed,
            )
    return BIT_NKJP1M, acc.kept, acc.rejected, acc.exact


def _worker_nkjp_gz(
    gz_path: Path,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _FormAccumulator()
    with gzip.open(gz_path, "rt", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            for token, lemma in zip(
                record["tokens"],
                record["lemmas"],
                strict=True,
            ):
                base_lemma = lemma.split(":", 1)[0].strip().lower()
                acc.record(
                    token,
                    [base_lemma],
                    lemma_allowed=base_lemma in allowed,
                )
    return BIT_NKJP1M, acc.kept, acc.rejected, acc.exact


def _load_morphynet_parents(
    sources_dir: Path,
    allowed: frozenset[str],
) -> dict[str, set[str]]:
    parents: dict[str, set[str]] = {}
    tsv_path = sources_dir / "morphynet" / "pol.derivational.v1.tsv"
    with tsv_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            source_lemma = parts[0].strip().lower()
            target_lemma = parts[1].strip().lower()
            if (
                source_lemma
                and target_lemma
                and source_lemma != target_lemma
                and source_lemma in allowed
                and target_lemma in allowed
            ):
                parents.setdefault(target_lemma, set()).add(source_lemma)
    return parents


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


def _run_task(task: tuple[object, ...]) -> WorkerOutput:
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


def _format_sources(mask: int) -> str:
    return ",".join(sorted(name for name, bit in SOURCE_BITS if mask & bit))


def _mask_label(mask: int) -> str:
    return "+".join(name for name, bit in SOURCE_BITS if mask & bit)


def _format_lemmas_and_derivs(
    word: str,
    lemma_val: LemmaValue,
    deriv_map: dict[str, set[str]],
) -> tuple[str, str, int]:
    if isinstance(lemma_val, str):
        parents = deriv_map.get(lemma_val)
        deriv_str = (
            ",".join(sorted(p for p in parents if p != word))
            if parents
            else ""
        )
        return lemma_val, deriv_str, 1

    sorted_lemmas = sorted(lemma_val)
    all_parents: set[str] = set()
    for lem in sorted_lemmas:
        parents = deriv_map.get(lem)
        if parents:
            all_parents.update(parents)
    all_parents.discard(word)
    deriv_str = ",".join(sorted(all_parents)) if all_parents else ""
    return ",".join(sorted_lemmas), deriv_str, len(sorted_lemmas)


def _filter_kept_words(
    ordered_all: list[tuple[str, int]],
) -> tuple[list[tuple[str, int]], dict[str, list[tuple[str, int]]]]:
    matched_by_rule: dict[str, list[tuple[str, int]]] = {
        rule.name: [] for rule in STANDARD_FILTERS
    }
    kept_items: list[tuple[str, int]] = []
    for word, mask in ordered_all:
        excluded = False
        for rule in STANDARD_FILTERS:
            if rule.matches(word):
                matched_by_rule[rule.name].append((word, mask))
                excluded = True
        if not excluded:
            kept_items.append((word, mask))
    return kept_items, matched_by_rule


def _write_removed_logs(
    output_dir: Path,
    matched_by_rule: dict[str, list[tuple[str, int]]],
    orphan_removed: dict[str, int],
    max_rows: int,
) -> tuple[dict[str, int], list[dict[str, object]]]:
    removed_dir = output_dir / "removed"
    removed_dir.mkdir(parents=True, exist_ok=True)
    all_rules: list[tuple[str, str, list[tuple[str, int]]]] = [
        (rule.name, rule.description, matched_by_rule[rule.name])
        for rule in STANDARD_FILTERS
    ]
    all_rules.append(
        (
            "lemma_not_in_stage01",
            (
                "Exclude inflected forms whose base lemma was not accepted "
                "in Stage 01."
            ),
            sorted(orphan_removed.items()),
        )
    )
    expected_names = {f"{name}.tsv" for name, _, _ in all_rules}
    for existing in removed_dir.glob("*.tsv"):
        if existing.name not in expected_names:
            existing.unlink()

    removed_counts: dict[str, int] = {}
    rule_summaries: list[dict[str, object]] = []
    for name, description, matches in all_rules:
        removed_counts[name] = len(matches)
        out_path = removed_dir / f"{name}.tsv"
        written = matches[:max_rows]
        with out_path.open("w", encoding="utf-8", newline="\n") as out:
            out.write("word\tsources\n")
            for item, mask in written:
                out.write(f"{item}\t{_format_sources(mask)}\n")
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
    return removed_counts, rule_summaries


def _collect_stage02_data(
    opts: Stage02Options,
    stage01_path: Path,
    stage01_items: dict[str, int],
    worker_count: int,
) -> tuple[dict[str, int], dict[str, LemmaValue], dict[str, int], int]:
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
    word_lemmas: dict[str, LemmaValue] = {
        lemma: lemma for lemma in stage01_items
    }
    rejected_candidates: dict[str, int] = {}
    exact_seen: set[str] = set(stage01_items)

    for bit, kept, rejected, exact in worker_outputs:
        exact_seen.update(exact)
        for form, lemma_val in kept.items():
            words[form] = words.get(form, 0) | bit
            _merge_lemma_value(word_lemmas, form, lemma_val)
        for form in rejected:
            rejected_candidates[form] = rejected_candidates.get(form, 0) | bit

    orphan_removed = {
        form: mask
        for form, mask in rejected_candidates.items()
        if form not in words
    }
    return words, word_lemmas, orphan_removed, len(exact_seen)


_DATA_COLUMNS = [
    "word",
    "lemmas",
    "deriv_parents",
    "in_morphynet",
    "in_metamorphosis",
    "in_sgjp",
    "in_polimorf",
    "in_nkjp1m",
    "source_count",
]
_SAMPLE_COLUMNS = ["word", "lemmas", "deriv_parents", "sources"]


def _write_word_files(
    opts: Stage02Options,
    kept_items: list[tuple[str, int]],
    word_lemmas: dict[str, LemmaValue],
    deriv_map: dict[str, set[str]],
) -> _WriteStats:
    data_path = opts.output_dir / "words.tsv"
    sample_path = opts.output_dir / "sample.tsv"
    per_source: Counter[str] = Counter()
    by_source_count: Counter[int] = Counter()
    by_combination: Counter[int] = Counter()
    sample_rows = 0
    multi_lemma_words = 0
    with_deriv_parents = 0

    with (
        data_path.open("w", encoding="utf-8", newline="\n") as data_out,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_out,
    ):
        data_out.write("\t".join(_DATA_COLUMNS) + "\n")
        sample_out.write("\t".join(_SAMPLE_COLUMNS) + "\n")
        for word, mask in kept_items:
            count = mask.bit_count()
            by_source_count[count] += 1
            by_combination[mask] += 1
            for name, bit in SOURCE_BITS:
                if mask & bit:
                    per_source[name] += 1

            lemmas_str, deriv_str, lemma_count = _format_lemmas_and_derivs(
                word,
                word_lemmas[word],
                deriv_map,
            )
            if lemma_count > 1:
                multi_lemma_words += 1
            if deriv_str:
                with_deriv_parents += 1

            data_out.write(
                f"{word}\t{lemmas_str}\t{deriv_str}\t"
                f"{1 if mask & BIT_MORPHYNET else 0}\t"
                f"{1 if mask & BIT_METAMORPHOSIS else 0}\t"
                f"{1 if mask & BIT_SGJP else 0}\t"
                f"{1 if mask & BIT_POLIMORF else 0}\t"
                f"{1 if mask & BIT_NKJP1M else 0}\t"
                f"{count}\n"
            )
            if in_canary_sample(word, opts.sample_modulus):
                sample_out.write(
                    f"{word}\t{lemmas_str}\t{deriv_str}\t"
                    f"{_format_sources(mask)}\n"
                )
                sample_rows += 1

    return _WriteStats(
        per_source=per_source,
        by_source_count=by_source_count,
        by_combination=by_combination,
        sample_rows=sample_rows,
        multi_lemma_words=multi_lemma_words,
        with_deriv_parents=with_deriv_parents,
    )


def build_stage02(
    options: Stage02Options | None = None,
    *,
    workers: int | None = None,
) -> StageResult:
    """Build Stage 02 words with inflectional and derivational links."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage02Options()
    worker_count = (
        max(1, workers) if workers is not None else max(1, os.cpu_count() or 1)
    )
    stage01_path = opts.stage01_dir / "lemmas.tsv"
    stage01_items = load_stage_tsv(stage01_path)
    deriv_map = _load_morphynet_parents(
        opts.sources_dir,
        frozenset(stage01_items),
    )

    words, word_lemmas, orphan_removed, total_exact_case = (
        _collect_stage02_data(opts, stage01_path, stage01_items, worker_count)
    )
    ordered_all = sorted(words.items())
    kept_items, matched_by_rule = _filter_kept_words(ordered_all)

    opts.output_dir.mkdir(parents=True, exist_ok=True)
    removed_by_rule, rule_summaries = _write_removed_logs(
        opts.output_dir,
        matched_by_rule,
        orphan_removed,
        opts.max_removed_rows,
    )
    stats = _write_word_files(opts, kept_items, word_lemmas, deriv_map)

    data_path = opts.output_dir / "words.tsv"
    sample_path = opts.output_dir / "sample.tsv"
    summary_path = opts.output_dir / "SUMMARY.yaml"
    data_sha256 = compute_sha256(data_path)
    sample_sha256 = compute_sha256(sample_path)
    total_before_filter = len(ordered_all) + len(orphan_removed)
    total_removed = total_before_filter - len(kept_items)
    case_variants_merged = max(0, total_exact_case - len(ordered_all))

    summary = {
        "stage": "02_unique_words",
        "mode": "words",
        "case_normalization": "lowercase",
        "description": (
            "All unique lowercase alphabetic words derived from Stage 01 "
            "base lemmas, annotated with inflectional base lemma(s) and "
            "MorphyNet derivational parent lemma(s)."
        ),
        "upstream_stage": {
            "stage": "01_base_lemmas",
            "file": str(stage01_path),
            "lemmas": len(stage01_items),
            "sha256": compute_sha256(stage01_path),
        },
        "output_file": {
            "path": data_path.name,
            "storage": "local",
            "format": "tsv",
            "encoding": "utf-8",
            "bytes": data_path.stat().st_size,
            "sha256": data_sha256,
            "columns": _DATA_COLUMNS,
        },
        "sample_file": {
            "path": sample_path.name,
            "storage": "git",
            "selection": f"blake2b(item.lower()) % {opts.sample_modulus} == 0",
            "columns": _SAMPLE_COLUMNS,
            "rows": stats.sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": sample_sha256,
        },
        "stats": {
            "total_exact_case": total_exact_case,
            "case_variants_merged": case_variants_merged,
            "total_before_filter": total_before_filter,
            "total_removed_unique": total_removed,
            "total_unique": len(kept_items),
            "words_with_lemmas": len(kept_items),
            "words_with_multiple_lemmas": stats.multi_lemma_words,
            "words_with_deriv_parents": stats.with_deriv_parents,
            "per_source": {
                name: stats.per_source[name] for name, _ in SOURCE_BITS
            },
            "by_source_count": {
                str(k): stats.by_source_count[k]
                for k in sorted(stats.by_source_count)
            },
            "by_source_combination": {
                _mask_label(mask): count
                for mask, count in stats.by_combination.most_common()
            },
        },
        "filtering": {
            "total_before_filter": total_before_filter,
            "total_removed_unique": total_removed,
            "total_after_filter": len(kept_items),
            "rules": rule_summaries,
        },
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
        total_unique=len(kept_items),
        sample_rows=stats.sample_rows,
        removed_by_rule=removed_by_rule,
        data_sha256=data_sha256,
        sample_sha256=sample_sha256,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=worker_count,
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
