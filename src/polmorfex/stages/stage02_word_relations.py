"""Stage 02: build inflection, derivation, and ambiguous pair tables."""

import time
from dataclasses import dataclass, field
from operator import itemgetter
from pathlib import Path
from sys import intern

from polmorfex.sources import load_manifest
from polmorfex.stages.common import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    is_word,
)
from polmorfex.stages.filters import (
    STANDARD_FILTERS,
    RemovedRule,
    apply_filters,
)
from polmorfex.stages.output import (
    DEFAULT_MAX_REMOVED_ROWS,
    LEMMAS_FILENAME,
    load_stage_tsv,
    write_removed_logs,
)
from polmorfex.stages.parallel import parallel_map, worker_count
from polmorfex.stages.readers import SourceInput, declared_files, find_inputs
from polmorfex.stages.source_flags import (
    INFLECTION_SOURCES,
    SourceFlag,
)
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE01_DIR,
)
from polmorfex.stages.stage02_partition import (
    DerivMeta,
    Pair,
    is_abbreviation_only,
    partition_relations,
)
from polmorfex.stages.stage02_tables import (
    PairAnnotations,
    TableInfo,
    write_summary,
    write_tables,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/02_word_relations")
DEFAULT_INFLECTION_MODULUS = 1500
DEFAULT_IDENTITY_MODULUS = 100
DEFAULT_PROPER_NAME_MODULUS = 1500
DEFAULT_ARCHAIC_MODULUS = 50
DEFAULT_DIALECT_MODULUS = 5
DEFAULT_RARE_MODULUS = 10
DEFAULT_POLIMORF_CONFLICT_MODULUS = 25
DEFAULT_MULTI_LEMMA_MODULUS = 150
DEFAULT_DERIVATION_MODULUS = 20
DEFAULT_AMBIGUOUS_MODULUS = 5
_MORPHYNET_COLUMNS = 6

type WorkerOutput = tuple[
    int,
    dict[Pair, int],
    dict[Pair, int],
    dict[Pair, str],
    set[Pair],
]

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
    proper_name_sample_modulus: int = DEFAULT_PROPER_NAME_MODULUS
    archaic_sample_modulus: int = DEFAULT_ARCHAIC_MODULUS
    dialect_sample_modulus: int = DEFAULT_DIALECT_MODULUS
    rare_sample_modulus: int = DEFAULT_RARE_MODULUS
    polimorf_conflict_sample_modulus: int = DEFAULT_POLIMORF_CONFLICT_MODULUS
    multi_lemma_sample_modulus: int = DEFAULT_MULTI_LEMMA_MODULUS
    derivation_sample_modulus: int = DEFAULT_DERIVATION_MODULUS
    ambiguous_sample_modulus: int = DEFAULT_AMBIGUOUS_MODULUS
    max_removed_rows: int = DEFAULT_MAX_REMOVED_ROWS
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class Stage02Result:
    """Summary of a completed Stage 02 build."""

    inflections: TableInfo
    proper_name_inflections: TableInfo
    identity_forms: TableInfo
    derivations: TableInfo
    ambiguous: TableInfo
    linguistic_morphemes: TableInfo
    linguistic_pos: TableInfo
    linguistic_multi_lemma: TableInfo
    deferred_proper_names: TableInfo
    deferred_archaic: TableInfo
    deferred_dialect: TableInfo
    deferred_rare: TableInfo
    deferred_polimorf_conflicts: TableInfo
    summary_path: Path
    removed_by_rule: dict[str, int]
    elapsed_seconds: float
    workers: int


@dataclass(slots=True)
class _PairAccumulator:
    """Per-worker accumulator of kept and rejected word-lemma pairs."""

    count_freq: bool = False
    kept: dict[Pair, int] = field(default_factory=dict)
    freq: dict[Pair, int] = field(default_factory=dict)
    tags: dict[Pair, set[str]] = field(default_factory=dict)
    rejected: set[Pair] = field(default_factory=set)

    def record(
        self,
        raw_form: str,
        lemmas: list[str],
        meta_and_tag: tuple[int, str],
        *,
        lemma_allowed: bool,
    ) -> None:
        token = raw_form.strip()
        if not token or not is_word(token):
            return
        lower = token.lower()
        meta, raw_tag = meta_and_tag
        tag = intern(raw_tag) if raw_tag else ""
        if lemma_allowed:
            for lemma in lemmas:
                if not lemma:
                    continue
                pair = (lower, lemma)
                self.kept[pair] = self.kept.get(pair, 0) | meta
                if self.count_freq:
                    self.freq[pair] = self.freq.get(pair, 0) + 1
                if tag:
                    existing = self.tags.get(pair)
                    if existing is None:
                        self.tags[pair] = {tag}
                    else:
                        existing.add(tag)
        else:
            for lemma in lemmas:
                if lemma:
                    self.rejected.add((lower, lemma))


def _init_allowed_lemmas(allowed: frozenset[str]) -> None:
    _WORKER_STATE["allowed"] = allowed


def _collect_pairs(source: SourceInput) -> WorkerOutput:
    allowed = _WORKER_STATE["allowed"]
    acc = _PairAccumulator(count_freq=source.source == SourceFlag.NKJP1M)
    for form, raw_lemmas, meta, raw_tag in source.rich_records():
        lemmas = [
            lemma.strip().lower() for lemma in raw_lemmas if lemma.strip()
        ]
        lemma_allowed = bool(lemmas) and all(
            lemma in allowed for lemma in lemmas
        )
        acc.record(
            form,
            lemmas,
            (meta, raw_tag),
            lemma_allowed=lemma_allowed,
        )
    packed_tags = {
        pair: intern("|".join(sorted(tag_set)))
        for pair, tag_set in acc.tags.items()
    }
    return source.source, acc.kept, acc.freq, packed_tags, acc.rejected


def _load_morphynet_derivations(
    sources_dir: Path,
    allowed: frozenset[str],
) -> tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, int]]:
    kept: dict[Pair, tuple[int, set[DerivMeta]]] = {}
    rejected: dict[Pair, int] = {}
    manifest = load_manifest(
        sources_dir / SourceFlag.MORPHYNET.source_id / "SOURCE.yaml"
    )
    # MorphyNet is committed, so no downloads directory is involved.
    (tsv_path,) = declared_files(manifest, sources_dir, ".tsv")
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
                    kept[pair] = (SourceFlag.MORPHYNET, {meta})
                else:
                    mask, metas = kept[pair]
                    metas.add(meta)
                    kept[pair] = (mask | SourceFlag.MORPHYNET, metas)
            elif source_lemma != target_lemma:
                rejected[pair] = rejected.get(pair, 0) | SourceFlag.MORPHYNET
    return kept, rejected


def _merge_tag_strings(left: str, right: str) -> str:
    if left == right:
        return left
    merged = set(left.split("|"))
    merged.update(right.split("|"))
    return intern("|".join(sorted(merged)))


def _collect_inflections(
    opts: Stage02Options,
    allowed: frozenset[str],
    workers: int,
) -> tuple[
    dict[Pair, int],
    dict[Pair, int],
    PairAnnotations,
    dict[Pair, int],
]:
    inputs = find_inputs(
        opts.sources_dir,
        opts.downloads_dir,
        workers,
        INFLECTION_SOURCES,
    )
    outputs = parallel_map(
        _collect_pairs,
        inputs,
        workers,
        setup=(_init_allowed_lemmas, (allowed,)),
    )

    kept_pairs: dict[Pair, int] = {}
    kept_meta: dict[Pair, int] = {}
    kept_freq: dict[Pair, int] = {}
    kept_tags: dict[Pair, str] = {}
    rejected_pairs: dict[Pair, int] = {}
    for bit, kept, freq, tags, rejected in outputs:
        for pair, meta in kept.items():
            kept_pairs[pair] = kept_pairs.get(pair, 0) | bit
            kept_meta[pair] = kept_meta.get(pair, 0) | meta
        for pair, count in freq.items():
            kept_freq[pair] = kept_freq.get(pair, 0) + count
        for pair, tag_str in tags.items():
            prev = kept_tags.get(pair)
            kept_tags[pair] = (
                intern(tag_str)
                if prev is None
                else _merge_tag_strings(prev, tag_str)
            )
        for pair in rejected:
            rejected_pairs[pair] = rejected_pairs.get(pair, 0) | bit
    return (
        kept_pairs,
        kept_meta,
        PairAnnotations(kept_freq, kept_tags),
        rejected_pairs,
    )


def _split_abbreviations(
    kept: list[tuple[Pair, int]],
    infl_meta: dict[Pair, int],
) -> tuple[dict[Pair, int], list[tuple[Pair, int]]]:
    non_abbrev: dict[Pair, int] = {}
    abbrevs: list[tuple[Pair, int]] = []
    for pair, mask in kept:
        if is_abbreviation_only(infl_meta.get(pair, 0)):
            abbrevs.append((pair, mask))
        else:
            non_abbrev[pair] = mask
    abbrevs.sort()
    return non_abbrev, abbrevs


def build_stage02(options: Stage02Options | None = None) -> Stage02Result:
    """Build Stage 02 inflection, derivation, and ambiguous tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage02Options()
    count = worker_count(opts.workers)
    stage01_path = opts.stage01_dir / LEMMAS_FILENAME
    allowed = load_stage_tsv(stage01_path)

    raw_infl, infl_meta, annotations, rej_infl = _collect_inflections(
        opts, allowed, count
    )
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
    clean_infl, abbrev_matches = _split_abbreviations(kept, infl_meta)
    removed.append(
        RemovedRule(
            "abbreviation",
            "Exclude inflectional pairs whose POS tag is exclusively brev.",
            abbrev_matches,
        )
    )
    part = partition_relations(clean_infl, raw_deriv, infl_meta)
    removed.append(
        RemovedRule(
            "nkjp1m_only_conflict",
            "Exclude NKJP1M-only inflectional pairs conflicting with a "
            "dictionary source on the same word.",
            sorted(part.removed_nkjp_conflicts.items()),
        )
    )
    removed.append(
        RemovedRule(
            "participle_gerund_shortcut",
            "Exclude direct verb->form participle/gerund shortcuts when an "
            "unambiguous intermediate lemma exists in Stage 02.",
            sorted(part.removed_participle_gerund_shortcuts.items()),
        )
    )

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
    written = write_tables(opts, part, annotations)
    write_summary(
        summary_path, stage01_path, len(allowed), written, rule_summaries
    )

    return Stage02Result(
        inflections=written.inflections[0],
        proper_name_inflections=written.proper_name_inflections[0],
        identity_forms=written.identity_forms[0],
        derivations=written.derivations[0],
        ambiguous=written.ambiguous[0],
        linguistic_morphemes=written.linguistic_morphemes[0],
        linguistic_pos=written.linguistic_pos[0],
        linguistic_multi_lemma=written.linguistic_multi_lemma[0],
        deferred_proper_names=written.deferred_proper_names[0],
        deferred_archaic=written.deferred_archaic[0],
        deferred_dialect=written.deferred_dialect[0],
        deferred_rare=written.deferred_rare[0],
        deferred_polimorf_conflicts=written.deferred_polimorf_conflicts[0],
        summary_path=summary_path,
        removed_by_rule=removed_by_rule,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=count,
    )
