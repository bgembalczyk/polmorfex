"""Functions of the ``word_relations`` stage."""

import time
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
    TsvSampling,
    atomic_stage,
    load_lemma_masks,
    prepare_output_dir,
    write_removed_logs,
)
from polmorfex.core.morphology import Pair, canonical_word, clean
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    WORDS_FILENAME,
)
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    SourceFlag,
    public_source_mask,
)
from polmorfex.pipeline.parsed_sources import parsed_word_inputs
from polmorfex.pipeline.polish_wfn import (
    AFFIX_LISTS,
    merge_polish_wfn,
    write_wfn_deferred,
)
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

    from polmorfex.pipeline.relation_partition import PartitionedRelations
    from polmorfex.pipeline.relation_tables import WrittenRelationTables
    from polmorfex.pipeline.types import WorkerOutput
    from polmorfex.readers import EntryReader, RichRecord
from polmorfex.pipeline.word_relations.constants import (
    MORPHYNET_COLUMNS,
    WORKER_STATE,
)
from polmorfex.pipeline.word_relations.dataclasses import (
    PairAccumulator,
    RunSummary,
    WordRelationsOptions,
    WordRelationsResult,
)


def init_allowed_lemmas(allowed: frozenset[str]) -> None:
    """Store the allowed lemmas in the state of a worker."""
    WORKER_STATE["allowed"] = allowed


def rich_records(reader: EntryReader) -> Iterator[RichRecord]:
    """Yield the form, lemmas, meta and tag of the inflected entries."""
    for entry in reader():
        if entry.inflection is not None:
            lemmas, meta, tag = entry.inflection
            yield entry.form, list(lemmas), meta, tag


def collect_pairs(
    item: tuple[SourceFlag, Callable[[], Iterator[RichRecord]]],
) -> WorkerOutput:
    """Collect the inflection pairs of one source in a worker."""
    source, reader = item
    allowed = WORKER_STATE["allowed"]
    acc = PairAccumulator(count_freq=source == SourceFlag.NKJP1M)
    for form, raw_lemmas, meta, raw_tag in reader():
        # A lemma that is not a word makes the pair unallowed, and the
        # report of rejections still names it.
        named = [lemma for lemma in raw_lemmas if lemma.strip()]
        keys = [canonical_word(lemma) for lemma in named]
        pairs = zip(keys, named, strict=True)
        lemmas = [key or clean(lemma).lower() for key, lemma in pairs]
        lemma_allowed = bool(keys) and all(key in allowed for key in keys)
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


def read_morphynet_rows(sources_dir: Path) -> Iterator[tuple[str, ...]]:
    """Yield the validated rows of the MorphyNet table."""
    manifest = find_manifest(sources_dir, SourceFlag.MORPHYNET.source_id)
    (tsv_path,) = declared_files(manifest, sources_dir, ".tsv")
    with tsv_path.open("r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            parts = split_tsv_line(line)
            if len(parts) != MORPHYNET_COLUMNS:
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield tuple(parts)


def parsed_morphynet_rows(
    readers: Iterable[EntryReader],
) -> Iterator[tuple[str, ...]]:
    """Yield MorphyNet-like rows from the parsed source entries."""
    for reader in readers:
        for entry in reader():
            for word, base, _ in entry.links:
                morph, atype = entry.affix.rsplit(":", 1)
                yield base, word, entry.base_pos, entry.pos, morph, atype


def parsed_wfn_links(readers: Iterable[EntryReader]) -> Iterator[Pair]:
    """Yield the lowercase ``(word, base)`` links of WFN."""
    for reader in readers:
        for entry in reader():
            for word, base, _ in entry.links:
                yield canonical_word(word), canonical_word(base)


def load_morphynet_derivations(
    rows: Iterable[tuple[str, ...]],
    allowed: frozenset[str],
) -> tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, int]]:
    """Split MorphyNet rows into kept and rejected pairs."""
    kept: dict[Pair, tuple[int, set[DerivMeta]]] = {}
    rejected: dict[Pair, int] = {}
    for sw, tw, sp, tp, morph, atype in rows:
        source_lemma = canonical_word(sw)
        target_lemma = canonical_word(tw)
        if not target_lemma:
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


def merge_tag_strings(left: str, right: str) -> str:
    """Merge two ``|``-separated tag strings into a sorted one."""
    if left == right:
        return left
    merged = set(left.split("|"))
    merged.update(right.split("|"))
    return intern("|".join(sorted(merged)))


def collect_inflections(
    opts: WordRelationsOptions,
    allowed: frozenset[str],
    workers: int,
) -> tuple[
    dict[Pair, int],
    dict[Pair, int],
    PairAnnotations,
    dict[Pair, int],
]:
    """Collect the inflection pairs of all the sources."""
    inputs: list[tuple[SourceFlag, Callable[[], Iterator[RichRecord]]]]
    if opts.parsed_sources_dir is not None:
        flags = {source.source_id: source for source in INFLECTION_SOURCES}
        inputs = [
            (flags[source], partial(rich_records, reader))
            for source, reader in parsed_word_inputs(
                opts.parsed_sources_dir,
                workers,
                columns=("form", "inflection"),
                source_ids=flags,
            )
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
        collect_pairs,
        inputs,
        workers,
        setup=(init_allowed_lemmas, (allowed,)),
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
                else merge_tag_strings(prev, tag_str)
            )
        for pair in rejected:
            rejected_pairs[pair] = rejected_pairs.get(pair, 0) | bit
    return (
        kept_pairs,
        kept_meta,
        PairAnnotations(kept_freq, kept_tags),
        rejected_pairs,
    )


def split_abbreviations(
    kept: list[tuple[Pair, int]],
    infl_meta: dict[Pair, int],
) -> tuple[dict[Pair, int], list[tuple[Pair, int]]]:
    """Split ``kept`` pairs into regular and abbreviation-only ones."""
    non_abbrev: dict[Pair, int] = {}
    abbrevs: list[tuple[Pair, int]] = []
    for pair, mask in kept:
        if is_abbreviation_only(infl_meta.get(pair, 0)):
            abbrevs.append((pair, mask))
        else:
            non_abbrev[pair] = mask
    abbrevs.sort()
    return non_abbrev, abbrevs


def load_derivations(
    opts: WordRelationsOptions,
    allowed: frozenset[str],
    workers: int,
) -> tuple[
    dict[Pair, tuple[int, set[DerivMeta]]],
    dict[Pair, int],
    list[tuple[Pair, str]],
]:
    """Load the derivation pairs of MorphyNet and Polish WFN.

    Return the kept pairs, the rejected ones, and the WFN links that
    were set aside.
    """
    morphynet_rows = read_morphynet_rows(opts.sources_dir)
    wfn_links = None
    source_ids = None
    if opts.parsed_sources_dir is not None:
        inputs = parsed_word_inputs(
            opts.parsed_sources_dir,
            workers,
            columns=("links", "affix", "base_pos", "pos"),
            source_ids={
                "morphynet",
                "polish_wfn",
                *(s for s, _ in AFFIX_LISTS),
            },
        )
        source_ids = frozenset(source for source, _ in inputs)
        morphynet_rows = parsed_morphynet_rows(
            reader for source, reader in inputs if source == "morphynet"
        )
        wfn_links = parsed_wfn_links(
            reader for source, reader in inputs if source == "polish_wfn"
        )
    raw_deriv, rej_deriv = load_morphynet_derivations(morphynet_rows, allowed)
    wfn_deferred = merge_polish_wfn(
        raw_deriv,
        opts.sources_dir,
        opts.downloads_dir,
        allowed,
        links=wfn_links,
        source_ids=source_ids,
    )
    return raw_deriv, rej_deriv, wfn_deferred


def filter_inflections(
    raw_infl: dict[Pair, int],
    infl_meta: dict[Pair, int],
    rejected: dict[Pair, int],
) -> tuple[dict[Pair, int], list[RemovedRule[Pair]]]:
    """Drop the pairs the standard filters and the rejections remove.

    Return the pairs that remain and the removed ones by rule.
    """
    kept, removed = apply_filters(
        raw_infl.items(), STANDARD_FILTERS, itemgetter(0)
    )
    for rule in removed:
        rule.matches.sort()
    removed.append(
        RemovedRule(
            "lemma_not_in_stage01",
            "Exclude pairs whose word or base lemma was not accepted "
            "in Stage 01.",
            sorted(rejected.items()),
        )
    )
    clean_infl, abbrev_matches = split_abbreviations(kept, infl_meta)
    removed.append(
        RemovedRule(
            "abbreviation",
            "Exclude inflectional pairs whose POS tag is exclusively brev.",
            abbrev_matches,
        )
    )
    return clean_infl, removed


def partition_removed_rules(
    part: PartitionedRelations,
) -> list[RemovedRule[Pair]]:
    """Describe the pairs the partition took out of the tables."""
    return [
        RemovedRule(
            "nkjp1m_only_conflict",
            "Exclude NKJP1M-only inflectional pairs conflicting with a "
            "dictionary source on the same word.",
            sorted(part.removed_nkjp_conflicts.items()),
        ),
        RemovedRule(
            "participle_gerund_shortcut",
            "Exclude direct verb->form participle/gerund shortcuts when an "
            "unambiguous intermediate lemma exists in Stage 02.",
            sorted(part.removed_participle_gerund_shortcuts.items()),
        ),
    ]


def merge_rejected(
    rej_infl: dict[Pair, int],
    rej_deriv: dict[Pair, int],
) -> dict[Pair, int]:
    """Combine the pairs rejected in the inflections and derivations."""
    rejected = dict(rej_infl)
    for pair, mask in rej_deriv.items():
        rejected[pair] = rejected.get(pair, 0) | mask
    return rejected


def word_relations_result(
    written: WrittenRelationTables,
    run: RunSummary,
) -> WordRelationsResult:
    """Collect the table handles and the run summary into a result."""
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
        summary_path=run.summary_path,
        removed_by_rule=run.removed_by_rule,
        relations=run.relations,
        elapsed_seconds=run.elapsed_seconds,
        workers=run.workers,
    )


@atomic_stage(WordRelationsOptions)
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

    raw_infl, infl_meta, annotations, rej_infl = collect_inflections(
        opts, allowed, count
    )
    raw_deriv, rej_deriv, wfn_deferred = load_derivations(opts, allowed, count)
    clean_infl, removed = filter_inflections(
        raw_infl, infl_meta, merge_rejected(rej_infl, rej_deriv)
    )
    part = partition_word_relations(clean_infl, raw_deriv, infl_meta)
    removed.extend(partition_removed_rules(part))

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
    return word_relations_result(
        written,
        RunSummary(
            summary_path,
            removed_by_rule,
            relations.stats,
            round(time.perf_counter() - t0, 2),
            count,
        ),
    )
