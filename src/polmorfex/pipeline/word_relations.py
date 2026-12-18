"""Build inflection, derivation, and ambiguous word-relation tables."""

import time
from dataclasses import dataclass, field
from functools import partial
from operator import itemgetter
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.filters import (
    STANDARD_FILTERS,
    RemovedRule,
    apply_filters,
)
from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    TableInfo,
    TsvSampling,
    load_lemma_masks,
    prepare_output_dir,
    write_removed_logs,
)
from polmorfex.core.morphology import Pair, is_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DEFAULT_WORDS_DIR,
    WORDS_FILENAME,
)
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    SourceFlag,
    public_source_mask,
)
from polmorfex.pipeline.parsed_sources import parsed_word_inputs
from polmorfex.pipeline.polish_wfn import merge_polish_wfn, write_wfn_deferred
from polmorfex.pipeline.relation_partition import (
    DerivMeta,
    is_abbreviation_only,
    partition_word_relations,
)
from polmorfex.pipeline.relation_tables import (
    PairAnnotations,
    write_relation_tables,
    write_relations_summary,
)
from polmorfex.pipeline.relations import build_relations, write_outside_log
from polmorfex.readers import declared_files, find_inputs
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from polmorfex.readers import EntryReader, RichRecord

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
# Millions of pairs: a couple of thousand reach the committed sample.
DEFAULT_RELATION_MODULUS = 3000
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
class WordRelationsOptions:
    """Paths and sampling parameters for the word relations."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORD_RELATIONS_DIR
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
    relation_sample_modulus: int = DEFAULT_RELATION_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path | None = None


@dataclass(frozen=True, slots=True)
class WordRelationsResult:
    """Summary of a completed word-relations build."""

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
    relations: dict[str, object]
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


def _rich_records(reader: EntryReader) -> Iterator[RichRecord]:
    for entry in reader():
        if entry.inflection is not None:
            lemmas, meta, tag = entry.inflection
            yield entry.form, list(lemmas), meta, tag


def _collect_pairs(
    item: tuple[SourceFlag, Callable[[], Iterator[RichRecord]]],
) -> WorkerOutput:
    source, reader = item
    allowed = _WORKER_STATE["allowed"]
    acc = _PairAccumulator(count_freq=source == SourceFlag.NKJP1M)
    for form, raw_lemmas, meta, raw_tag in reader():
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
    return source, acc.kept, acc.freq, packed_tags, acc.rejected


def _morphynet_rows(sources_dir: Path) -> Iterator[tuple[str, ...]]:
    manifest = find_manifest(sources_dir, SourceFlag.MORPHYNET.source_id)
    (tsv_path,) = declared_files(manifest, sources_dir, ".tsv")
    with tsv_path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            parts = split_tsv_line(line)
            if len(parts) != _MORPHYNET_COLUMNS:
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield tuple(parts)


def _parsed_morphynet_rows(
    readers: Iterable[EntryReader],
) -> Iterator[tuple[str, ...]]:
    for reader in readers:
        for entry in reader():
            for word, base, _ in entry.links:
                morph, atype = entry.affix.rsplit(":", 1)
                yield base, word, entry.base_pos, entry.pos, morph, atype


def _parsed_wfn_links(readers: Iterable[EntryReader]) -> Iterator[Pair]:
    for reader in readers:
        for entry in reader():
            for word, base, _ in entry.links:
                yield word.lower(), base.lower()


def _load_morphynet_derivations(
    rows: Iterable[tuple[str, ...]],
    allowed: frozenset[str],
) -> tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, int]]:
    kept: dict[Pair, tuple[int, set[DerivMeta]]] = {}
    rejected: dict[Pair, int] = {}
    for sw, tw, sp, tp, morph, atype in rows:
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
    opts: WordRelationsOptions,
    allowed: frozenset[str],
    workers: int,
) -> tuple[
    dict[Pair, int],
    dict[Pair, int],
    PairAnnotations,
    dict[Pair, int],
]:
    inputs: list[tuple[SourceFlag, Callable[[], Iterator[RichRecord]]]]
    if opts.parsed_sources_dir is not None:
        flags = {source.source_id: source for source in INFLECTION_SOURCES}
        inputs = [
            (flags[source], partial(_rich_records, reader))
            for source, reader in parsed_word_inputs(
                opts.parsed_sources_dir, workers
            )
            if source in flags
        ]
    else:
        inputs = [
            (source.source, source.rich_records)
            for source in find_inputs(
                opts.sources_dir,
                opts.downloads_dir,
                workers,
                INFLECTION_SOURCES,
            )
        ]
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


def build_word_relations(
    options: WordRelationsOptions | None = None,
) -> WordRelationsResult:
    """Build the inflection, derivation, and ambiguous tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else WordRelationsOptions()
    count = worker_count(opts.workers)
    words_path = opts.words_dir / WORDS_FILENAME
    allowed = frozenset(load_lemma_masks(words_path))
    summary_path = prepare_output_dir(opts.output_dir)
    # Run first: it frees its memory before the pair tables are built.
    relations = build_relations(opts, words_path, count)

    raw_infl, infl_meta, annotations, rej_infl = _collect_inflections(
        opts, allowed, count
    )
    morphynet_rows = _morphynet_rows(opts.sources_dir)
    wfn_links = None
    source_ids = None
    if opts.parsed_sources_dir is not None:
        inputs = parsed_word_inputs(opts.parsed_sources_dir, count)
        source_ids = frozenset(source for source, _ in inputs)
        morphynet_rows = _parsed_morphynet_rows(
            reader for source, reader in inputs if source == "morphynet"
        )
        wfn_links = _parsed_wfn_links(
            reader for source, reader in inputs if source == "polish_wfn"
        )
    raw_deriv, rej_deriv = _load_morphynet_derivations(morphynet_rows, allowed)
    wfn_deferred = merge_polish_wfn(
        raw_deriv,
        opts.sources_dir,
        opts.downloads_dir,
        allowed,
        links=wfn_links,
        source_ids=source_ids,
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
    part = partition_word_relations(clean_infl, raw_deriv, infl_meta)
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

    public_sources = public_source_mask(opts.sources_dir)
    removed_by_rule, rule_summaries = write_removed_logs(
        opts.output_dir,
        removed,
        key_header="word\tbase_lemma",
        key_text="\t".join,
        sampling=TsvSampling(
            public_sources, opts.inflection_sample_modulus, key_columns=2
        ),
    )
    rule_summaries.append(
        write_outside_log(opts.output_dir, relations.outside)
    )
    written = write_relation_tables(opts, part, annotations, public_sources)
    wfn_summary = write_wfn_deferred(
        opts.output_dir, wfn_deferred, public_sources
    )
    write_relations_summary(
        summary_path,
        (words_path, len(allowed)),
        written,
        rule_summaries,
        (wfn_summary, relations),
    )

    return WordRelationsResult(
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
        relations=relations.stats,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=count,
    )
