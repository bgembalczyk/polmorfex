"""Stage 02: build inflection, derivation, and ambiguous pair tables."""

import gzip
import hashlib
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from polmorfex.sources import compute_sha256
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
    find_tab_data_offset,
    in_canary_sample,
    is_word,
    load_stage_tsv,
    split_byte_ranges,
    split_lines,
)
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE01_DIR,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/02_word_relations")
DEFAULT_INFLECTION_MODULUS = 1500
DEFAULT_IDENTITY_MODULUS = 100
DEFAULT_MULTI_LEMMA_MODULUS = 150
DEFAULT_DERIVATION_MODULUS = 20
DEFAULT_AMBIGUOUS_MODULUS = 5
_MORPHYNET_COLUMNS = 6

type Pair = tuple[str, str]
type DerivMeta = tuple[str, str, str, str]
type WorkerOutput = tuple[int, set[Pair], set[Pair]]

_INFLECTION_SOURCE_BITS: tuple[tuple[str, int], ...] = (
    ("unisegments_metamorphosis", BIT_METAMORPHOSIS),
    ("sgjp", BIT_SGJP),
    ("polimorf", BIT_POLIMORF),
    ("nkjp1m", BIT_NKJP1M),
)

_WORKER_STATE: dict[str, frozenset[str]] = {}


@dataclass(frozen=True, slots=True)
class Stage02Options:
    """Paths and sampling parameters for Stage 02."""

    stage01_dir: Path = DEFAULT_STAGE01_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    inflection_sample_modulus: int = DEFAULT_INFLECTION_MODULUS
    identity_sample_modulus: int = DEFAULT_IDENTITY_MODULUS
    multi_lemma_sample_modulus: int = DEFAULT_MULTI_LEMMA_MODULUS
    derivation_sample_modulus: int = DEFAULT_DERIVATION_MODULUS
    ambiguous_sample_modulus: int = DEFAULT_AMBIGUOUS_MODULUS
    max_removed_rows: int = DEFAULT_MAX_REMOVED_ROWS


@dataclass(frozen=True, slots=True)
class Stage02Result:
    """Summary of a completed Stage 02 build."""

    inflections_path: Path
    identity_forms_path: Path
    derivations_path: Path
    ambiguous_path: Path
    deferred_morphemes_path: Path
    deferred_pos_path: Path
    deferred_multi_lemma_path: Path
    summary_path: Path
    inflection_pairs: int
    identity_forms: int
    derivation_pairs: int
    ambiguous_pairs: int
    deferred_conflicting_morphemes: int
    deferred_conflicting_pos: int
    deferred_multi_lemma_inflections: int
    removed_by_rule: dict[str, int]
    inflections_sha256: str
    identity_forms_sha256: str
    derivations_sha256: str
    ambiguous_sha256: str
    deferred_multi_lemma_sha256: str
    elapsed_seconds: float
    workers: int


@dataclass(slots=True)
class _PairAccumulator:
    """Per-worker accumulator of kept and rejected word-lemma pairs."""

    kept: set[Pair] = field(default_factory=set)
    rejected: set[Pair] = field(default_factory=set)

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
        lower = token.lower()
        target = self.kept if lemma_allowed else self.rejected
        for lemma in lemmas:
            if lemma:
                target.add((lower, lemma))


def in_pair_sample(word: str, base_lemma: str, modulus: int) -> bool:
    """Return True if ``(word, base_lemma)`` is in the canary sample."""
    if modulus <= 1:
        return True
    key = f"{word.lower()}\t{base_lemma.lower()}".encode()
    digest = hashlib.blake2b(key, digest_size=8).digest()
    return int.from_bytes(digest, "big") % modulus == 0


def _init_allowed_lemmas(stage01_lemmas_path: Path) -> None:
    lemmas: set[str] = set()
    with stage01_lemmas_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            lemmas.add(line.split("\t", 1)[0])
    _WORKER_STATE["allowed"] = frozenset(lemmas)


def _worker_metamorphosis(
    useg_path: Path,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _PairAccumulator()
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
    return BIT_METAMORPHOSIS, acc.kept, acc.rejected


def _worker_tab_chunk(
    plain_path: Path,
    start: int,
    end: int,
    bit: int,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _PairAccumulator()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in split_lines(raw_block):
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        base_lemma = parts[1].split(":", 1)[0].strip().lower()
        acc.record(
            parts[0],
            [base_lemma],
            lemma_allowed=base_lemma in allowed,
        )
    return bit, acc.kept, acc.rejected


def _worker_tab_gz(
    gz_path: Path,
    bit: int,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _PairAccumulator()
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
    return bit, acc.kept, acc.rejected


def _worker_nkjp_chunk(
    plain_path: Path,
    start: int,
    end: int,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _PairAccumulator()
    with plain_path.open("rb") as handle:
        handle.seek(start)
        raw_block = handle.read(end - start)
    for line in split_lines(raw_block):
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
    return BIT_NKJP1M, acc.kept, acc.rejected


def _worker_nkjp_gz(
    gz_path: Path,
    allowed: frozenset[str],
) -> WorkerOutput:
    acc = _PairAccumulator()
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
    return BIT_NKJP1M, acc.kept, acc.rejected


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
    try:
        return _dispatch_task(task)
    except (IndexError, KeyError, ValueError) as exc:
        msg = f"Malformed input in task {task!r}: {exc!r}"
        raise ValueError(msg) from exc


def _dispatch_task(task: tuple[object, ...]) -> WorkerOutput:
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


def _load_morphynet_derivations(
    sources_dir: Path,
    allowed: frozenset[str],
) -> tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, int]]:
    kept: dict[Pair, tuple[int, set[DerivMeta]]] = {}
    rejected: dict[Pair, int] = {}
    tsv_path = sources_dir / "morphynet" / "pol.derivational.v1.tsv"
    with tsv_path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != _MORPHYNET_COLUMNS:
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            sw, tw, sp, tp, morph, atype = parts
            source_lemma = sw.strip().lower()
            target_lemma = tw.strip().lower()
            if not target_lemma or not is_word(target_lemma):
                continue
            pair: Pair = (target_lemma, source_lemma)
            if (
                source_lemma
                and source_lemma != target_lemma
                and source_lemma in allowed
                and target_lemma in allowed
            ):
                meta: DerivMeta = (morph, atype, sp, tp)
                if pair not in kept:
                    kept[pair] = (BIT_MORPHYNET, {meta})
                else:
                    mask, metas = kept[pair]
                    metas.add(meta)
                    kept[pair] = (mask | BIT_MORPHYNET, metas)
            elif source_lemma != target_lemma:
                rejected[pair] = rejected.get(pair, 0) | BIT_MORPHYNET
    return kept, rejected


def _format_sources(mask: int) -> str:
    return ",".join(sorted(name for name, bit in SOURCE_BITS if mask & bit))


def _format_deriv_meta(metas: set[DerivMeta]) -> tuple[str, str, str, str]:
    ordered = sorted(metas)
    morphemes = ",".join(dict.fromkeys(m[0] for m in ordered))
    affix_types = ",".join(dict.fromkeys(m[1] for m in ordered))
    source_pos = ",".join(dict.fromkeys(m[2] for m in ordered))
    target_pos = ",".join(dict.fromkeys(m[3] for m in ordered))
    return morphemes, affix_types, source_pos, target_pos


def _collect_inflections(
    opts: Stage02Options,
    stage01_path: Path,
    worker_count: int,
) -> tuple[dict[Pair, int], dict[Pair, int]]:
    tasks = _build_tasks(opts.sources_dir, opts.downloads_dir, worker_count)
    if worker_count <= 1:
        _init_allowed_lemmas(stage01_path)
        outputs = [_run_task(task) for task in tasks]
    else:
        with ProcessPoolExecutor(
            max_workers=worker_count,
            initializer=_init_allowed_lemmas,
            initargs=(stage01_path,),
        ) as pool:
            outputs = list(pool.map(_run_task, tasks))

    kept_pairs: dict[Pair, int] = {}
    rejected_pairs: dict[Pair, int] = {}
    for bit, kept, rejected in outputs:
        for pair in kept:
            kept_pairs[pair] = kept_pairs.get(pair, 0) | bit
        for pair in rejected:
            rejected_pairs[pair] = rejected_pairs.get(pair, 0) | bit
    return kept_pairs, rejected_pairs


def _filter_inflection_pairs(
    infl_pairs: dict[Pair, int],
) -> tuple[dict[Pair, int], dict[str, list[tuple[Pair, int]]]]:
    matched_by_rule: dict[str, list[tuple[Pair, int]]] = {
        rule.name: [] for rule in STANDARD_FILTERS
    }
    filtered: dict[Pair, int] = {}
    for pair, mask in infl_pairs.items():
        word = pair[0]
        excluded = False
        for rule in STANDARD_FILTERS:
            if rule.matches(word):
                matched_by_rule[rule.name].append((pair, mask))
                excluded = True
        if not excluded:
            filtered[pair] = mask
    for matches in matched_by_rule.values():
        matches.sort()
    return filtered, matched_by_rule


def _write_removed_logs(
    output_dir: Path,
    matched_by_rule: dict[str, list[tuple[Pair, int]]],
    rejected_lemmas: dict[Pair, int],
    max_rows: int,
) -> tuple[dict[str, int], list[dict[str, object]]]:
    removed_dir = output_dir / "removed"
    removed_dir.mkdir(parents=True, exist_ok=True)
    all_rules: list[tuple[str, str, list[tuple[Pair, int]]]] = [
        (rule.name, rule.description, matched_by_rule[rule.name])
        for rule in STANDARD_FILTERS
    ]
    all_rules.append(
        (
            "lemma_not_in_stage01",
            (
                "Exclude pairs whose word or base lemma was not accepted "
                "in Stage 01."
            ),
            sorted(rejected_lemmas.items()),
        )
    )
    expected = {f"{name}.tsv" for name, _, _ in all_rules}
    for existing in removed_dir.glob("*.tsv"):
        if existing.name not in expected:
            existing.unlink()

    removed_counts: dict[str, int] = {}
    summaries: list[dict[str, object]] = []
    for name, description, matches in all_rules:
        removed_counts[name] = len(matches)
        out_path = removed_dir / f"{name}.tsv"
        written = matches[:max_rows]
        with out_path.open("w", encoding="utf-8", newline="\n") as out:
            out.write("word\tbase_lemma\tsources\n")
            for (word, lemma), mask in written:
                out.write(f"{word}\t{lemma}\t{_format_sources(mask)}\n")
        summaries.append(
            {
                "name": name,
                "description": description,
                "removed_count": len(matches),
                "file": f"removed/{out_path.name}",
                "written_rows": len(written),
                "truncated": len(matches) > len(written),
            }
        )
    return removed_counts, summaries


_INFLECTION_COLUMNS = [
    "word",
    "base_lemma",
    "in_metamorphosis",
    "in_sgjp",
    "in_polimorf",
    "in_nkjp1m",
    "source_count",
]
_INFLECTION_SAMPLE_COLUMNS = ["word", "base_lemma", "sources"]


def _write_inflection_tsv(
    data_path: Path,
    sample_path: Path,
    pairs: dict[Pair, int],
    sample_modulus: int,
) -> tuple[Counter[str], int]:
    per_source: Counter[str] = Counter()
    sample_rows = 0
    with (
        data_path.open("w", encoding="utf-8", newline="\n") as data_out,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_out,
    ):
        data_out.write("\t".join(_INFLECTION_COLUMNS) + "\n")
        sample_out.write("\t".join(_INFLECTION_SAMPLE_COLUMNS) + "\n")
        for (word, lemma), mask in sorted(pairs.items()):
            for name, bit in _INFLECTION_SOURCE_BITS:
                if mask & bit:
                    per_source[name] += 1
            count = mask.bit_count()
            data_out.write(
                f"{word}\t{lemma}\t"
                f"{1 if mask & BIT_METAMORPHOSIS else 0}\t"
                f"{1 if mask & BIT_SGJP else 0}\t"
                f"{1 if mask & BIT_POLIMORF else 0}\t"
                f"{1 if mask & BIT_NKJP1M else 0}\t"
                f"{count}\n"
            )
            if in_pair_sample(word, lemma, sample_modulus):
                sample_out.write(f"{word}\t{lemma}\t{_format_sources(mask)}\n")
                sample_rows += 1
    return per_source, sample_rows


def _write_inflections_table(
    output_dir: Path,
    pairs: dict[Pair, int],
    sample_modulus: int,
) -> dict[str, object]:
    data_path = output_dir / "inflections.tsv"
    sample_path = output_dir / "sample_inflections.tsv"
    per_source, sample_rows = _write_inflection_tsv(
        data_path,
        sample_path,
        pairs,
        sample_modulus,
    )
    return {
        "path": data_path.name,
        "storage": "local",
        "rows": len(pairs),
        "bytes": data_path.stat().st_size,
        "sha256": compute_sha256(data_path),
        "columns": list(_INFLECTION_COLUMNS),
        "per_source": {
            name: per_source[name] for name, _ in _INFLECTION_SOURCE_BITS
        },
        "sample_file": {
            "path": sample_path.name,
            "storage": "git",
            "selection": (
                f"blake2b(word + tab + base_lemma) % {sample_modulus} == 0"
            ),
            "columns": list(_INFLECTION_SAMPLE_COLUMNS),
            "rows": sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": compute_sha256(sample_path),
        },
    }


def _write_multi_lemma_inflections_file(
    output_dir: Path,
    pairs: dict[Pair, int],
    sample_modulus: int,
) -> dict[str, object]:
    deferred_dir = output_dir / "deferred"
    deferred_dir.mkdir(parents=True, exist_ok=True)
    data_path = deferred_dir / "multi_lemma_inflections.tsv"
    sample_path = deferred_dir / "sample_multi_lemma_inflections.tsv"
    per_source, sample_rows = _write_inflection_tsv(
        data_path,
        sample_path,
        pairs,
        sample_modulus,
    )
    unique_words = len({word for word, _ in pairs})
    return {
        "name": "multi_lemma_inflections",
        "description": (
            "Non-identity inflectional pairs whose word maps to more than "
            "one base_lemma (homographs, gendered surname pairs, "
            "participle/adjective doublets, abbreviations, and corpus "
            "artifacts), set aside for later disambiguation."
        ),
        "storage": "local",
        "file": f"deferred/{data_path.name}",
        "columns": list(_INFLECTION_COLUMNS),
        "deferred_count": len(pairs),
        "unique_words": unique_words,
        "bytes": data_path.stat().st_size,
        "sha256": compute_sha256(data_path),
        "per_source": {
            name: per_source[name] for name, _ in _INFLECTION_SOURCE_BITS
        },
        "sample_file": {
            "path": f"deferred/{sample_path.name}",
            "storage": "git",
            "selection": (
                f"blake2b(word + tab + base_lemma) % {sample_modulus} == 0"
            ),
            "columns": list(_INFLECTION_SAMPLE_COLUMNS),
            "rows": sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": compute_sha256(sample_path),
        },
    }


def _write_identity_forms_table(
    output_dir: Path,
    forms: dict[str, int],
    sample_modulus: int,
    related_words: set[str],
) -> dict[str, object]:
    data_path = output_dir / "identity_forms.tsv"
    sample_path = output_dir / "sample_identity_forms.tsv"
    columns = [
        "word",
        "in_metamorphosis",
        "in_sgjp",
        "in_polimorf",
        "in_nkjp1m",
        "source_count",
    ]
    sample_columns = ["word", "sources"]
    per_source: Counter[str] = Counter()
    isolated = 0
    also_in_relations = 0
    sample_rows = 0

    with (
        data_path.open("w", encoding="utf-8", newline="\n") as data_out,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_out,
    ):
        data_out.write("\t".join(columns) + "\n")
        sample_out.write("\t".join(sample_columns) + "\n")
        for word, mask in sorted(forms.items()):
            if word in related_words:
                also_in_relations += 1
            else:
                isolated += 1
            for name, bit in _INFLECTION_SOURCE_BITS:
                if mask & bit:
                    per_source[name] += 1
            count = mask.bit_count()
            data_out.write(
                f"{word}\t"
                f"{1 if mask & BIT_METAMORPHOSIS else 0}\t"
                f"{1 if mask & BIT_SGJP else 0}\t"
                f"{1 if mask & BIT_POLIMORF else 0}\t"
                f"{1 if mask & BIT_NKJP1M else 0}\t"
                f"{count}\n"
            )
            if in_canary_sample(word, sample_modulus):
                sample_out.write(f"{word}\t{_format_sources(mask)}\n")
                sample_rows += 1

    return {
        "path": data_path.name,
        "storage": "local",
        "rows": len(forms),
        "isolated_without_other_relations": isolated,
        "also_in_relations": also_in_relations,
        "bytes": data_path.stat().st_size,
        "sha256": compute_sha256(data_path),
        "columns": columns,
        "per_source": {
            name: per_source[name] for name, _ in _INFLECTION_SOURCE_BITS
        },
        "sample_file": {
            "path": sample_path.name,
            "storage": "git",
            "selection": f"blake2b(word.lower()) % {sample_modulus} == 0",
            "columns": sample_columns,
            "rows": sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": compute_sha256(sample_path),
        },
    }


def _write_derivations_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, set[DerivMeta]]],
    sample_modulus: int,
) -> dict[str, object]:
    data_path = output_dir / "derivations.tsv"
    sample_path = output_dir / "sample_derivations.tsv"
    columns = [
        "word",
        "base_lemma",
        "morpheme",
        "affix_type",
        "source_pos",
        "target_pos",
        "sources",
    ]
    sample_rows = 0

    with (
        data_path.open("w", encoding="utf-8", newline="\n") as data_out,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_out,
    ):
        header = "\t".join(columns) + "\n"
        data_out.write(header)
        sample_out.write(header)
        for (word, lemma), (mask, metas) in sorted(pairs.items()):
            morph, atype, src_pos, tgt_pos = _format_deriv_meta(metas)
            row = (
                f"{word}\t{lemma}\t{morph}\t{atype}\t"
                f"{src_pos}\t{tgt_pos}\t{_format_sources(mask)}\n"
            )
            data_out.write(row)
            if in_pair_sample(word, lemma, sample_modulus):
                sample_out.write(row)
                sample_rows += 1

    return {
        "path": data_path.name,
        "storage": "local",
        "rows": len(pairs),
        "bytes": data_path.stat().st_size,
        "sha256": compute_sha256(data_path),
        "columns": columns,
        "sample_file": {
            "path": sample_path.name,
            "storage": "git",
            "selection": (
                f"blake2b(word + tab + base_lemma) % {sample_modulus} == 0"
            ),
            "columns": list(columns),
            "rows": sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": compute_sha256(sample_path),
        },
    }


def _write_ambiguous_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, int, set[DerivMeta]]],
    sample_modulus: int,
) -> dict[str, object]:
    data_path = output_dir / "ambiguous.tsv"
    sample_path = output_dir / "sample_ambiguous.tsv"
    columns = [
        "word",
        "base_lemma",
        "morpheme",
        "affix_type",
        "source_pos",
        "target_pos",
        "inflection_sources",
        "derivation_sources",
    ]
    sample_rows = 0

    with (
        data_path.open("w", encoding="utf-8", newline="\n") as data_out,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_out,
    ):
        header = "\t".join(columns) + "\n"
        data_out.write(header)
        sample_out.write(header)
        for (word, lemma), (infl_mask, deriv_mask, metas) in sorted(
            pairs.items()
        ):
            morph, atype, src_pos, tgt_pos = _format_deriv_meta(metas)
            row = (
                f"{word}\t{lemma}\t{morph}\t{atype}\t{src_pos}\t{tgt_pos}\t"
                f"{_format_sources(infl_mask)}\t"
                f"{_format_sources(deriv_mask)}\n"
            )
            data_out.write(row)
            if in_pair_sample(word, lemma, sample_modulus):
                sample_out.write(row)
                sample_rows += 1

    return {
        "path": data_path.name,
        "storage": "local",
        "rows": len(pairs),
        "bytes": data_path.stat().st_size,
        "sha256": compute_sha256(data_path),
        "columns": columns,
        "sample_file": {
            "path": sample_path.name,
            "storage": "git",
            "selection": (
                f"blake2b(word + tab + base_lemma) % {sample_modulus} == 0"
            ),
            "columns": list(columns),
            "rows": sample_rows,
            "bytes": sample_path.stat().st_size,
            "sha256": compute_sha256(sample_path),
        },
    }


type DeferredRow = tuple[Pair, str, int, int, set[DerivMeta]]


def _has_conflicting_morpheme(metas: set[DerivMeta]) -> bool:
    morphemes = {meta[0] for meta in metas}
    affix_types = {meta[1] for meta in metas}
    return len(morphemes) > 1 or len(affix_types) > 1


def _has_conflicting_pos(metas: set[DerivMeta]) -> bool:
    source_poses = {meta[2] for meta in metas}
    target_poses = {meta[3] for meta in metas}
    return len(source_poses) > 1 or len(target_poses) > 1


def _write_deferred_file(
    output_dir: Path,
    name: str,
    description: str,
    deferred_rows: list[DeferredRow],
) -> dict[str, object]:
    deferred_dir = output_dir / "deferred"
    deferred_dir.mkdir(parents=True, exist_ok=True)
    out_path = deferred_dir / f"{name}.tsv"
    columns = [
        "word",
        "base_lemma",
        "origin_table",
        "morpheme",
        "affix_type",
        "source_pos",
        "target_pos",
        "inflection_sources",
        "derivation_sources",
    ]
    by_origin: Counter[str] = Counter()
    with out_path.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(columns) + "\n")
        for (word, lemma), origin, infl_mask, deriv_mask, metas in sorted(
            deferred_rows,
            key=lambda row: row[0],
        ):
            by_origin[origin] += 1
            morph, atype, src_pos, tgt_pos = _format_deriv_meta(metas)
            out.write(
                f"{word}\t{lemma}\t{origin}\t{morph}\t{atype}\t"
                f"{src_pos}\t{tgt_pos}\t{_format_sources(infl_mask)}\t"
                f"{_format_sources(deriv_mask)}\n"
            )

    return {
        "name": name,
        "description": description,
        "storage": "git",
        "file": f"deferred/{out_path.name}",
        "columns": columns,
        "deferred_count": len(deferred_rows),
        "by_origin_table": {
            "derivations": by_origin["derivations"],
            "ambiguous": by_origin["ambiguous"],
        },
        "bytes": out_path.stat().st_size,
        "sha256": compute_sha256(out_path),
    }


@dataclass(slots=True)
class _PartitionedRelations:
    """Disjoint Stage 02 tables and deferred queues."""

    inflections: dict[Pair, int]
    identity_forms: dict[str, int]
    derivations: dict[Pair, tuple[int, set[DerivMeta]]]
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]]
    deferred_morph: list[DeferredRow]
    deferred_pos: list[DeferredRow]
    deferred_multi_lemma_infl: dict[Pair, int]


def _partition_relations(
    clean_infl: dict[Pair, int],
    raw_deriv: dict[Pair, tuple[int, set[DerivMeta]]],
) -> _PartitionedRelations:
    overlap = set(clean_infl) & set(raw_deriv)
    non_identity_infl: dict[Pair, int] = {}
    identity_forms: dict[str, int] = {}
    for pair, mask in clean_infl.items():
        if pair in overlap:
            continue
        word, lemma = pair
        if word == lemma:
            identity_forms[word] = mask
        else:
            non_identity_infl[pair] = mask

    # Identity pairs deliberately do not count as a second lemma:
    # "rad" -> "rada" stays unambiguous next to "rad" -> "rad".
    word_counts = Counter(word for word, _ in non_identity_infl)
    only_infl: dict[Pair, int] = {}
    multi_lemma_infl: dict[Pair, int] = {}
    for pair, mask in non_identity_infl.items():
        if word_counts[pair[0]] > 1:
            multi_lemma_infl[pair] = mask
        else:
            only_infl[pair] = mask

    only_deriv: dict[Pair, tuple[int, set[DerivMeta]]] = {}
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]] = {}
    deferred_morph: list[DeferredRow] = []
    deferred_pos: list[DeferredRow] = []

    for pair, (deriv_mask, metas) in raw_deriv.items():
        origin = "ambiguous" if pair in overlap else "derivations"
        infl_mask = clean_infl[pair] if pair in overlap else 0
        if _has_conflicting_morpheme(metas):
            deferred_morph.append((pair, origin, infl_mask, deriv_mask, metas))
        elif _has_conflicting_pos(metas):
            deferred_pos.append((pair, origin, infl_mask, deriv_mask, metas))
        elif pair in overlap:
            ambiguous[pair] = (infl_mask, deriv_mask, metas)
        else:
            only_deriv[pair] = (deriv_mask, metas)

    return _PartitionedRelations(
        inflections=only_infl,
        identity_forms=identity_forms,
        derivations=only_deriv,
        ambiguous=ambiguous,
        deferred_morph=deferred_morph,
        deferred_pos=deferred_pos,
        deferred_multi_lemma_infl=multi_lemma_infl,
    )


def _collect_related_words(part: _PartitionedRelations) -> set[str]:
    related: set[str] = set()
    for word, lemma in part.inflections:
        related.add(word)
        related.add(lemma)
    for word, lemma in part.deferred_multi_lemma_infl:
        related.add(word)
        related.add(lemma)
    for word, lemma in part.derivations:
        related.add(word)
        related.add(lemma)
    for word, lemma in part.ambiguous:
        related.add(word)
        related.add(lemma)
    for (word, lemma), _, _, _, _ in part.deferred_morph:
        related.add(word)
        related.add(lemma)
    for (word, lemma), _, _, _, _ in part.deferred_pos:
        related.add(word)
        related.add(lemma)
    return related


def build_stage02(
    options: Stage02Options | None = None,
    *,
    workers: int | None = None,
) -> Stage02Result:
    """Build Stage 02 inflection, derivation, and ambiguous tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage02Options()
    worker_count = (
        max(1, workers) if workers is not None else max(1, os.cpu_count() or 1)
    )
    stage01_path = opts.stage01_dir / "lemmas.tsv"
    stage01_items = load_stage_tsv(stage01_path)
    allowed_lemmas = frozenset(stage01_items)

    raw_infl, rej_infl = _collect_inflections(opts, stage01_path, worker_count)
    raw_deriv, rej_deriv = _load_morphynet_derivations(
        opts.sources_dir,
        allowed_lemmas,
    )

    clean_infl, matched_by_rule = _filter_inflection_pairs(raw_infl)
    rejected_all = dict(rej_infl)
    for pair, mask in rej_deriv.items():
        rejected_all[pair] = rejected_all.get(pair, 0) | mask

    part = _partition_relations(clean_infl, raw_deriv)
    related_words = _collect_related_words(part)

    opts.output_dir.mkdir(parents=True, exist_ok=True)
    # ponytail: an interrupted run has no SUMMARY.yaml, but its tables
    # may be a mix of old and new; swap files atomically if it matters.
    (opts.output_dir / "SUMMARY.yaml").unlink(missing_ok=True)
    removed_by_rule, rule_summaries = _write_removed_logs(
        opts.output_dir,
        matched_by_rule,
        rejected_all,
        opts.max_removed_rows,
    )
    deferred_morph_summary = _write_deferred_file(
        opts.output_dir,
        "conflicting_morphemes",
        (
            "Pairs with multiple conflicting morpheme or affix_type "
            "annotations in derivational sources, set aside for later "
            "resolution rather than deleted."
        ),
        part.deferred_morph,
    )
    deferred_pos_summary = _write_deferred_file(
        opts.output_dir,
        "conflicting_pos",
        (
            "Pairs with matching morpheme and affix_type but multiple "
            "source_pos or target_pos annotations in derivational sources, "
            "set aside for later resolution."
        ),
        part.deferred_pos,
    )
    deferred_multi_summary = _write_multi_lemma_inflections_file(
        opts.output_dir,
        part.deferred_multi_lemma_infl,
        opts.multi_lemma_sample_modulus,
    )
    infl_summary = _write_inflections_table(
        opts.output_dir,
        part.inflections,
        opts.inflection_sample_modulus,
    )
    ident_summary = _write_identity_forms_table(
        opts.output_dir,
        part.identity_forms,
        opts.identity_sample_modulus,
        related_words,
    )
    deriv_summary = _write_derivations_table(
        opts.output_dir,
        part.derivations,
        opts.derivation_sample_modulus,
    )
    ambig_summary = _write_ambiguous_table(
        opts.output_dir,
        part.ambiguous,
        opts.ambiguous_sample_modulus,
    )

    summary_path = opts.output_dir / "SUMMARY.yaml"
    summary = {
        "stage": "02_word_relations",
        "case_normalization": "lowercase",
        "description": (
            "Disjoint relational pair tables derived from Stage 01 base "
            "lemmas: unambiguous non-identity inflectional pairs "
            "(inflections.tsv), self-referential identity forms where word "
            "== base_lemma (identity_forms.tsv), pure derivational pairs "
            "(derivations.tsv), and overlapping pairs present in both "
            "inflectional and derivational sources (ambiguous.tsv). "
            "Multi-lemma inflectional pairs and pairs with conflicting "
            "morpheme or POS annotations are deferred under deferred/."
        ),
        "upstream_stage": {
            "stage": "01_base_lemmas",
            "file": str(stage01_path),
            "lemmas": len(stage01_items),
            "sha256": compute_sha256(stage01_path),
        },
        "tables": {
            "inflections": infl_summary,
            "identity_forms": ident_summary,
            "derivations": deriv_summary,
            "ambiguous": ambig_summary,
        },
        "deferred": {
            "rules": [
                deferred_morph_summary,
                deferred_pos_summary,
                deferred_multi_summary,
            ],
        },
        "filtering": {
            "rules": rule_summaries,
        },
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    return Stage02Result(
        inflections_path=opts.output_dir / "inflections.tsv",
        identity_forms_path=opts.output_dir / "identity_forms.tsv",
        derivations_path=opts.output_dir / "derivations.tsv",
        ambiguous_path=opts.output_dir / "ambiguous.tsv",
        deferred_morphemes_path=(
            opts.output_dir / "deferred" / "conflicting_morphemes.tsv"
        ),
        deferred_pos_path=(
            opts.output_dir / "deferred" / "conflicting_pos.tsv"
        ),
        deferred_multi_lemma_path=(
            opts.output_dir / "deferred" / "multi_lemma_inflections.tsv"
        ),
        summary_path=summary_path,
        inflection_pairs=len(part.inflections),
        identity_forms=len(part.identity_forms),
        derivation_pairs=len(part.derivations),
        ambiguous_pairs=len(part.ambiguous),
        deferred_conflicting_morphemes=len(part.deferred_morph),
        deferred_conflicting_pos=len(part.deferred_pos),
        deferred_multi_lemma_inflections=len(part.deferred_multi_lemma_infl),
        removed_by_rule=removed_by_rule,
        inflections_sha256=str(infl_summary["sha256"]),
        identity_forms_sha256=str(ident_summary["sha256"]),
        derivations_sha256=str(deriv_summary["sha256"]),
        ambiguous_sha256=str(ambig_summary["sha256"]),
        deferred_multi_lemma_sha256=str(deferred_multi_summary["sha256"]),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=worker_count,
    )


def main() -> None:
    """Run Stage 02 builder with default repository paths."""
    result = build_stage02()
    sys.stdout.write(
        f"Stage 02 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers):\n"
        f"  inflections:          {result.inflection_pairs} -> "
        f"{result.inflections_path}\n"
        f"  identity_forms:       {result.identity_forms} -> "
        f"{result.identity_forms_path}\n"
        f"  derivations:          {result.derivation_pairs} -> "
        f"{result.derivations_path}\n"
        f"  ambiguous:            {result.ambiguous_pairs} -> "
        f"{result.ambiguous_path}\n"
        f"  deferred morphemes:   {result.deferred_conflicting_morphemes} -> "
        f"{result.deferred_morphemes_path}\n"
        f"  deferred pos:         {result.deferred_conflicting_pos} -> "
        f"{result.deferred_pos_path}\n"
        f"  deferred multi-lemma: {result.deferred_multi_lemma_inflections} "
        f"-> {result.deferred_multi_lemma_path}\n"
        f"  summary:              {result.summary_path}\n"
    )


if __name__ == "__main__":
    main()
