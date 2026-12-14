"""Stage 02: build inflection, derivation, and ambiguous pair tables."""

import gzip
import json
import os
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from itertools import chain
from operator import itemgetter
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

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
    LEMMAS_FILENAME,
    STANDARD_FILTERS,
    RemovedRule,
    apply_filters,
    find_tab_data_offset,
    format_sources,
    in_canary_sample,
    is_word,
    load_stage_tsv,
    split_byte_ranges,
    split_lines,
    write_removed_logs,
)
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE01_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

DEFAULT_OUTPUT_DIR = Path("data/stages/02_word_relations")
DEFAULT_INFLECTION_MODULUS = 1500
DEFAULT_IDENTITY_MODULUS = 100
DEFAULT_MULTI_LEMMA_MODULUS = 150
DEFAULT_DERIVATION_MODULUS = 20
DEFAULT_AMBIGUOUS_MODULUS = 5
_MORPHYNET_COLUMNS = 6

type Pair = tuple[str, str]
type WorkerOutput = tuple[int, set[Pair], set[Pair]]

_INFLECTION_SOURCE_BITS: tuple[tuple[str, int], ...] = (
    ("unisegments_metamorphosis", BIT_METAMORPHOSIS),
    ("sgjp", BIT_SGJP),
    ("polimorf", BIT_POLIMORF),
    ("nkjp1m", BIT_NKJP1M),
)

_WORKER_STATE: dict[str, frozenset[str]] = {}


class DerivMeta(NamedTuple):
    """One derivational annotation of a pair."""

    morpheme: str
    affix_type: str
    source_pos: str
    target_pos: str


class DeferredRow(NamedTuple):
    """A pair set aside because its annotations conflict."""

    pair: Pair
    origin: str
    inflection_mask: int
    derivation_mask: int
    metas: set[DerivMeta]


@dataclass(frozen=True, slots=True)
class TableInfo:
    """One written table."""

    path: Path
    rows: int
    sha256: str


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
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class Stage02Result:
    """Summary of a completed Stage 02 build."""

    inflections: TableInfo
    identity_forms: TableInfo
    derivations: TableInfo
    ambiguous: TableInfo
    deferred_morphemes: TableInfo
    deferred_pos: TableInfo
    deferred_multi_lemma: TableInfo
    summary_path: Path
    removed_by_rule: dict[str, int]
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
    return in_canary_sample(f"{word}\t{base_lemma}", modulus)


def _init_allowed_lemmas(allowed: frozenset[str]) -> None:
    _WORKER_STATE["allowed"] = allowed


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
                meta = DerivMeta(morph, atype, sp, tp)
                if pair not in kept:
                    kept[pair] = (BIT_MORPHYNET, {meta})
                else:
                    mask, metas = kept[pair]
                    metas.add(meta)
                    kept[pair] = (mask | BIT_MORPHYNET, metas)
            elif source_lemma != target_lemma:
                rejected[pair] = rejected.get(pair, 0) | BIT_MORPHYNET
    return kept, rejected


def _format_deriv_meta(metas: set[DerivMeta]) -> str:
    """Return the four annotation columns, tab-separated."""
    columns = zip(*sorted(metas), strict=True)
    return "\t".join(",".join(dict.fromkeys(column)) for column in columns)


def _collect_inflections(
    opts: Stage02Options,
    allowed: frozenset[str],
    worker_count: int,
) -> tuple[dict[Pair, int], dict[Pair, int]]:
    tasks = _build_tasks(opts.sources_dir, opts.downloads_dir, worker_count)
    if worker_count <= 1:
        _init_allowed_lemmas(allowed)
        outputs = [_run_task(task) for task in tasks]
    else:
        with ProcessPoolExecutor(
            max_workers=worker_count,
            initializer=_init_allowed_lemmas,
            initargs=(allowed,),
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


_INFLECTION_FLAG_COLUMNS = [
    "in_metamorphosis",
    "in_sgjp",
    "in_polimorf",
    "in_nkjp1m",
    "source_count",
]
_INFLECTION_COLUMNS = ["word", "base_lemma", *_INFLECTION_FLAG_COLUMNS]
_DERIVATION_COLUMNS = [
    "word",
    "base_lemma",
    "morpheme",
    "affix_type",
    "source_pos",
    "target_pos",
]
_PAIR_SELECTION = "blake2b(word + tab + base_lemma) % {} == 0"


def _flags(mask: int) -> str:
    bits = "\t".join(
        "1" if mask & bit else "0" for _, bit in _INFLECTION_SOURCE_BITS
    )
    return f"{bits}\t{mask.bit_count()}"


def _per_source(masks: Iterable[int]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for mask in masks:
        for name, bit in _INFLECTION_SOURCE_BITS:
            if mask & bit:
                counts[name] += 1
    return {name: counts[name] for name, _ in _INFLECTION_SOURCE_BITS}


def _write_tsv(path: Path, columns: list[str], rows: Iterable[str]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(columns) + "\n")
        out.writelines(f"{row}\n" for row in rows)


def _sample_info(
    path: Path,
    label: str,
    selection: str,
    columns: list[str],
    rows: list[str],
) -> dict[str, object]:
    _write_tsv(path, columns, rows)
    return {
        "path": label,
        "storage": "git",
        "selection": selection,
        "columns": list(columns),
        "rows": len(rows),
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
    }


def _table_info(path: Path, rows: int) -> TableInfo:
    return TableInfo(path, rows, compute_sha256(path))


def _write_inflection_files(
    data_path: Path,
    pairs: dict[Pair, int],
    modulus: int,
    sample_prefix: str = "",
) -> tuple[TableInfo, dict[str, object]]:
    ordered = sorted(pairs.items())
    _write_tsv(
        data_path,
        _INFLECTION_COLUMNS,
        (f"{word}\t{lemma}\t{_flags(m)}" for (word, lemma), m in ordered),
    )
    sample_path = data_path.with_name(f"sample_{data_path.name}")
    sample = _sample_info(
        sample_path,
        sample_prefix + sample_path.name,
        _PAIR_SELECTION.format(modulus),
        ["word", "base_lemma", "sources"],
        [
            f"{word}\t{lemma}\t{format_sources(mask)}"
            for (word, lemma), mask in ordered
            if in_pair_sample(word, lemma, modulus)
        ],
    )
    return _table_info(data_path, len(pairs)), sample


def _write_inflections_table(
    output_dir: Path,
    pairs: dict[Pair, int],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    info, sample = _write_inflection_files(
        output_dir / "inflections.tsv", pairs, modulus
    )
    return info, {
        "path": info.path.name,
        "storage": "local",
        "rows": info.rows,
        "bytes": info.path.stat().st_size,
        "sha256": info.sha256,
        "columns": list(_INFLECTION_COLUMNS),
        "per_source": _per_source(pairs.values()),
        "sample_file": sample,
    }


def _write_multi_lemma_inflections_file(
    output_dir: Path,
    pairs: dict[Pair, int],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    deferred_dir = output_dir / "deferred"
    deferred_dir.mkdir(parents=True, exist_ok=True)
    info, sample = _write_inflection_files(
        deferred_dir / "multi_lemma_inflections.tsv",
        pairs,
        modulus,
        "deferred/",
    )
    return info, {
        "name": "multi_lemma_inflections",
        "description": (
            "Non-identity inflectional pairs whose word maps to more than "
            "one base_lemma (homographs, gendered surname pairs, "
            "participle/adjective doublets, abbreviations, and corpus "
            "artifacts), set aside for later disambiguation."
        ),
        "storage": "local",
        "file": f"deferred/{info.path.name}",
        "columns": list(_INFLECTION_COLUMNS),
        "deferred_count": info.rows,
        "unique_words": len({word for word, _ in pairs}),
        "bytes": info.path.stat().st_size,
        "sha256": info.sha256,
        "per_source": _per_source(pairs.values()),
        "sample_file": sample,
    }


def _write_identity_forms_table(
    output_dir: Path,
    forms: dict[str, int],
    modulus: int,
    related_words: set[str],
) -> tuple[TableInfo, dict[str, object]]:
    data_path = output_dir / "identity_forms.tsv"
    ordered = sorted(forms.items())
    columns = ["word", *_INFLECTION_FLAG_COLUMNS]
    _write_tsv(
        data_path,
        columns,
        (f"{word}\t{_flags(mask)}" for word, mask in ordered),
    )
    sample_path = output_dir / f"sample_{data_path.name}"
    sample = _sample_info(
        sample_path,
        sample_path.name,
        f"blake2b(word.lower()) % {modulus} == 0",
        ["word", "sources"],
        [
            f"{word}\t{format_sources(mask)}"
            for word, mask in ordered
            if in_canary_sample(word, modulus)
        ],
    )
    info = _table_info(data_path, len(forms))
    related = len(forms.keys() & related_words)
    return info, {
        "path": data_path.name,
        "storage": "local",
        "rows": info.rows,
        "isolated_without_other_relations": info.rows - related,
        "also_in_relations": related,
        "bytes": data_path.stat().st_size,
        "sha256": info.sha256,
        "columns": columns,
        "per_source": _per_source(forms.values()),
        "sample_file": sample,
    }


def _write_relation_table(
    data_path: Path,
    columns: list[str],
    rows: list[tuple[Pair, str]],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    """Write a derivation-like table whose sample repeats whole rows."""
    _write_tsv(data_path, columns, (row for _, row in rows))
    sample_path = data_path.with_name(f"sample_{data_path.name}")
    sample = _sample_info(
        sample_path,
        sample_path.name,
        _PAIR_SELECTION.format(modulus),
        columns,
        [row for pair, row in rows if in_pair_sample(*pair, modulus)],
    )
    info = _table_info(data_path, len(rows))
    return info, {
        "path": data_path.name,
        "storage": "local",
        "rows": info.rows,
        "bytes": data_path.stat().st_size,
        "sha256": info.sha256,
        "columns": columns,
        "sample_file": sample,
    }


def _write_derivations_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, set[DerivMeta]]],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    rows = [
        (
            pair,
            "\t".join(
                (*pair, _format_deriv_meta(metas), format_sources(mask))
            ),
        )
        for pair, (mask, metas) in sorted(pairs.items())
    ]
    columns = [*_DERIVATION_COLUMNS, "sources"]
    return _write_relation_table(
        output_dir / "derivations.tsv", columns, rows, modulus
    )


def _write_ambiguous_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, int, set[DerivMeta]]],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    rows = [
        (
            pair,
            "\t".join(
                (
                    *pair,
                    _format_deriv_meta(metas),
                    format_sources(inflection_mask),
                    format_sources(derivation_mask),
                )
            ),
        )
        for pair, (inflection_mask, derivation_mask, metas) in sorted(
            pairs.items()
        )
    ]
    columns = [
        *_DERIVATION_COLUMNS,
        "inflection_sources",
        "derivation_sources",
    ]
    return _write_relation_table(
        output_dir / "ambiguous.tsv", columns, rows, modulus
    )


def _has_conflicting_morpheme(metas: set[DerivMeta]) -> bool:
    morphemes = {meta.morpheme for meta in metas}
    affix_types = {meta.affix_type for meta in metas}
    return len(morphemes) > 1 or len(affix_types) > 1


def _has_conflicting_pos(metas: set[DerivMeta]) -> bool:
    source_poses = {meta.source_pos for meta in metas}
    target_poses = {meta.target_pos for meta in metas}
    return len(source_poses) > 1 or len(target_poses) > 1


def _write_deferred_file(
    output_dir: Path,
    name: str,
    description: str,
    deferred_rows: list[DeferredRow],
) -> tuple[TableInfo, dict[str, object]]:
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
    _write_tsv(
        out_path,
        columns,
        (
            "\t".join(
                (
                    *row.pair,
                    row.origin,
                    _format_deriv_meta(row.metas),
                    format_sources(row.inflection_mask),
                    format_sources(row.derivation_mask),
                )
            )
            for row in sorted(deferred_rows, key=lambda row: row.pair)
        ),
    )
    by_origin = Counter(row.origin for row in deferred_rows)
    info = _table_info(out_path, len(deferred_rows))
    return info, {
        "name": name,
        "description": description,
        "storage": "git",
        "file": f"deferred/{out_path.name}",
        "columns": columns,
        "deferred_count": info.rows,
        "by_origin_table": {
            "derivations": by_origin["derivations"],
            "ambiguous": by_origin["ambiguous"],
        },
        "bytes": out_path.stat().st_size,
        "sha256": info.sha256,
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
            deferred_morph.append(
                DeferredRow(pair, origin, infl_mask, deriv_mask, metas)
            )
        elif _has_conflicting_pos(metas):
            deferred_pos.append(
                DeferredRow(pair, origin, infl_mask, deriv_mask, metas)
            )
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
    pairs = chain(
        part.inflections,
        part.deferred_multi_lemma_infl,
        part.derivations,
        part.ambiguous,
        (row.pair for row in part.deferred_morph),
        (row.pair for row in part.deferred_pos),
    )
    return set(chain.from_iterable(pairs))


@dataclass(frozen=True, slots=True)
class _Written:
    """Table handles and their ``SUMMARY.yaml`` sections."""

    inflections: tuple[TableInfo, dict[str, object]]
    identity_forms: tuple[TableInfo, dict[str, object]]
    derivations: tuple[TableInfo, dict[str, object]]
    ambiguous: tuple[TableInfo, dict[str, object]]
    deferred_morphemes: tuple[TableInfo, dict[str, object]]
    deferred_pos: tuple[TableInfo, dict[str, object]]
    deferred_multi_lemma: tuple[TableInfo, dict[str, object]]


def _write_tables(
    opts: Stage02Options, part: _PartitionedRelations
) -> _Written:
    out = opts.output_dir
    return _Written(
        deferred_morphemes=_write_deferred_file(
            out,
            "conflicting_morphemes",
            (
                "Pairs with multiple conflicting morpheme or affix_type "
                "annotations in derivational sources, set aside for later "
                "resolution rather than deleted."
            ),
            part.deferred_morph,
        ),
        deferred_pos=_write_deferred_file(
            out,
            "conflicting_pos",
            (
                "Pairs with matching morpheme and affix_type but multiple "
                "source_pos or target_pos annotations in derivational "
                "sources, set aside for later resolution."
            ),
            part.deferred_pos,
        ),
        deferred_multi_lemma=_write_multi_lemma_inflections_file(
            out,
            part.deferred_multi_lemma_infl,
            opts.multi_lemma_sample_modulus,
        ),
        inflections=_write_inflections_table(
            out, part.inflections, opts.inflection_sample_modulus
        ),
        identity_forms=_write_identity_forms_table(
            out,
            part.identity_forms,
            opts.identity_sample_modulus,
            _collect_related_words(part),
        ),
        derivations=_write_derivations_table(
            out, part.derivations, opts.derivation_sample_modulus
        ),
        ambiguous=_write_ambiguous_table(
            out, part.ambiguous, opts.ambiguous_sample_modulus
        ),
    )


def _write_summary(
    summary_path: Path,
    stage01_path: Path,
    lemma_count: int,
    written: _Written,
    rule_summaries: list[dict[str, object]],
) -> None:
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
            "lemmas": lemma_count,
            "sha256": compute_sha256(stage01_path),
        },
        "tables": {
            "inflections": written.inflections[1],
            "identity_forms": written.identity_forms[1],
            "derivations": written.derivations[1],
            "ambiguous": written.ambiguous[1],
        },
        "deferred": {
            "rules": [
                written.deferred_morphemes[1],
                written.deferred_pos[1],
                written.deferred_multi_lemma[1],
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


def build_stage02(options: Stage02Options | None = None) -> Stage02Result:
    """Build Stage 02 inflection, derivation, and ambiguous tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage02Options()
    worker_count = (
        max(1, opts.workers)
        if opts.workers is not None
        else max(1, os.cpu_count() or 1)
    )
    stage01_path = opts.stage01_dir / LEMMAS_FILENAME
    allowed = load_stage_tsv(stage01_path)

    raw_infl, rej_infl = _collect_inflections(opts, allowed, worker_count)
    raw_deriv, rej_deriv = _load_morphynet_derivations(
        opts.sources_dir, allowed
    )
    kept, removed = apply_filters(
        raw_infl.items(), STANDARD_FILTERS, itemgetter(0)
    )
    for rule in removed:
        rule.matches.sort()
    rejected = dict(rej_infl)
    for pair, mask in rej_deriv.items():
        rejected[pair] = rejected.get(pair, 0) | mask
    removed.append(
        RemovedRule(
            "lemma_not_in_stage01",
            "Exclude pairs whose word or base lemma was not accepted "
            "in Stage 01.",
            sorted(rejected.items()),
        )
    )
    part = _partition_relations(dict(kept), raw_deriv)

    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / "SUMMARY.yaml"
    # ponytail: an interrupted run has no SUMMARY.yaml, but its tables
    # may be a mix of old and new; swap files atomically if it matters.
    summary_path.unlink(missing_ok=True)
    removed_by_rule, rule_summaries = write_removed_logs(
        opts.output_dir,
        removed,
        key_header="word\tbase_lemma",
        key_text="\t".join,
        max_rows=opts.max_removed_rows,
    )
    written = _write_tables(opts, part)
    _write_summary(
        summary_path, stage01_path, len(allowed), written, rule_summaries
    )

    return Stage02Result(
        inflections=written.inflections[0],
        identity_forms=written.identity_forms[0],
        derivations=written.derivations[0],
        ambiguous=written.ambiguous[0],
        deferred_morphemes=written.deferred_morphemes[0],
        deferred_pos=written.deferred_pos[0],
        deferred_multi_lemma=written.deferred_multi_lemma[0],
        summary_path=summary_path,
        removed_by_rule=removed_by_rule,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=worker_count,
    )
