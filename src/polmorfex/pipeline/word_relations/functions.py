"""Functions of the ``word_relations`` stage."""

import tempfile
import time
from functools import partial
from operator import itemgetter
from pathlib import Path
from sys import intern
from typing import TYPE_CHECKING, cast

import pyarrow as pa
from pyarrow import feather

from polmorfex.core.filters import (
    STANDARD_FILTERS,
    RemovedRule,
    apply_filters,
)
from polmorfex.core.io import (
    TsvSampling,
    atomic_stage,
    load_words_and_lemma_masks,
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
    public_source_ids,
    public_source_mask,
)
from polmorfex.pipeline.bucket_spill import gc_disabled, spill_name
from polmorfex.pipeline.parsed_parquet import (
    batch_entries,
    decode_inflection,
    decode_links,
)
from polmorfex.pipeline.parsed_sources import (
    parsed_word_batch_inputs,
    parsed_word_inputs,
)
from polmorfex.pipeline.polish_wfn import (
    AFFIX_LISTS,
    merge_polish_wfn,
    parsed_affixes,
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
from polmorfex.pipeline.relations import (
    FLUSH_PAIRS,
    RELATION_SOURCES,
    merge_relation_buckets,
    record_batch_relations,
    write_outside_log,
)
from polmorfex.pipeline.relations import dump as dump_relations

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from polmorfex.pipeline.parsed_parquet import ArrowList, BatchReader
    from polmorfex.pipeline.relation_partition import PartitionedRelations
    from polmorfex.pipeline.relation_tables import WrittenRelationTables
    from polmorfex.pipeline.relations import Relations
    from polmorfex.pipeline.types import Detail, Key, WorkerOutput
    from polmorfex.readers import Entry, EntryReader, RichRecord
from polmorfex.pipeline.word_relations.constants import (
    WORKER_STATE,
)
from polmorfex.pipeline.word_relations.dataclasses import (
    PairAccumulator,
    RunSummary,
    UnifiedWorkerChunk,
    WordRelationsOptions,
    WordRelationsResult,
)

INFLECTION_FLAGS = {source.source_id: source for source in INFLECTION_SOURCES}
AFFIX_SOURCE_IDS = frozenset(source for source, _ in AFFIX_LISTS)
STAGE02_SOURCES = frozenset(
    (
        *RELATION_SOURCES,
        *INFLECTION_FLAGS,
        "morphynet",
        "polish_wfn",
        *AFFIX_SOURCE_IDS,
    )
)
RELATION_SCAN_COLUMNS = (
    "form",
    "lemma",
    "pos",
    "formation",
    "links",
    "analyses",
    "relations",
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
    inputs = parsed_word_inputs(
        opts.parsed_sources_dir,
        workers,
        columns=("links", "affix", "affix_info", "base_pos", "pos"),
        source_ids={"morphynet", "polish_wfn", *(s for s, _ in AFFIX_LISTS)},
    )
    source_ids = frozenset(source for source, _ in inputs)
    morphynet_rows = parsed_morphynet_rows(
        reader for source, reader in inputs if source == "morphynet"
    )
    lists = {source for source, _ in AFFIX_LISTS}
    affixes = parsed_affixes(
        entry
        for source, reader in inputs
        if source in lists
        for entry in reader()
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
        affixes=affixes,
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


def columns_for_source(source_id: str) -> tuple[str, ...]:
    """Return the minimal Stage 00c columns needed for ``source_id``."""
    cols: list[str] = []
    if source_id in RELATION_SOURCES:
        cols.extend((*RELATION_SCAN_COLUMNS, "form_key", "lemma_key"))
    if source_id in INFLECTION_FLAGS:
        cols.extend(("form", "inflection"))
    if source_id == "morphynet":
        cols.extend(("links", "affix", "base_pos", "pos"))
    elif source_id == "polish_wfn":
        cols.append("links")
    elif source_id in AFFIX_SOURCE_IDS:
        cols.extend(("affix", "affix_info"))
    return tuple(dict.fromkeys(cols))


def record_inflection_row(
    form: str,
    inflection: tuple[tuple[str, ...], int, str] | None,
    acc: PairAccumulator,
    allowed: frozenset[str],
) -> None:
    """Record one inflection struct into ``acc``."""
    if inflection is None:
        return
    raw_lemmas, meta, raw_tag = inflection
    named = [lemma for lemma in raw_lemmas if lemma.strip()]
    keys = [canonical_word(lemma) for lemma in named]
    lemmas = [
        key or clean(lemma).lower()
        for key, lemma in zip(keys, named, strict=True)
    ]
    lemma_allowed = bool(keys) and all(key in allowed for key in keys)
    acc.record(
        form,
        lemmas,
        (meta, raw_tag),
        lemma_allowed=lemma_allowed,
    )


def record_batch_derivations(
    source_id: str,
    batch: pa.RecordBatch,
    morphynet_rows: list[tuple[str, ...]],
    wfn_links: list[Pair],
    affix_entries: list[Entry],
) -> None:
    """Extract MorphyNet, WFN, or affix-list rows from a batch."""
    names = set(batch.schema.names)
    if source_id == "morphynet" and "links" in names:
        links_iter = decode_links(cast("ArrowList", batch["links"]))
        affixes = cast("list[str]", batch["affix"].to_pylist())
        base_pos = cast("list[str]", batch["base_pos"].to_pylist())
        pos_col = cast("list[str]", batch["pos"].to_pylist())
        for links, affix, bpos, pos in zip(
            links_iter, affixes, base_pos, pos_col, strict=True
        ):
            for word, base, _ in links:
                morph, atype = affix.rsplit(":", 1)
                morphynet_rows.append((base, word, bpos, pos, morph, atype))
    elif source_id == "polish_wfn" and "links" in names:
        for links in decode_links(cast("ArrowList", batch["links"])):
            for word, base, _ in links:
                wfn_links.append((canonical_word(word), canonical_word(base)))
    elif source_id in AFFIX_SOURCE_IDS:
        affix_entries.extend(batch_entries(batch))


INFLECTION_SPILL_SCHEMA = pa.schema(
    [
        pa.field("word", pa.string(), nullable=False),
        pa.field("lemma", pa.string(), nullable=False),
        pa.field("meta", pa.int64(), nullable=False),
        pa.field("freq", pa.int64(), nullable=False),
        pa.field("tag", pa.string(), nullable=False),
        pa.field("is_rejected", pa.bool_(), nullable=False),
    ]
)


def write_inflection_spill(
    tmp: Path,
    number: int,
    source_id: str,
    infl_flag: SourceFlag,
    acc: PairAccumulator,
) -> Path:
    """Write one worker's inflection accumulator as Arrow IPC (LZ4)."""
    words: list[str] = []
    lemmas: list[str] = []
    metas: list[int] = []
    freqs: list[int] = []
    tags: list[str] = []
    rejected_flags: list[bool] = []
    for (word, lemma), meta in acc.kept.items():
        words.append(word)
        lemmas.append(lemma)
        metas.append(meta)
        freqs.append(acc.freq.get((word, lemma), 0))
        tag_set = acc.tags.get((word, lemma))
        tags.append("|".join(sorted(tag_set)) if tag_set else "")
        rejected_flags.append(False)
    for word, lemma in acc.rejected:
        words.append(word)
        lemmas.append(lemma)
        metas.append(0)
        freqs.append(0)
        tags.append("")
        rejected_flags.append(True)
    schema = INFLECTION_SPILL_SCHEMA.with_metadata(
        {b"infl_flag": str(int(infl_flag)).encode("ascii")}
    )
    table = pa.table(
        {
            "word": pa.array(words, type=pa.string()),
            "lemma": pa.array(lemmas, type=pa.string()),
            "meta": pa.array(metas, type=pa.int64()),
            "freq": pa.array(freqs, type=pa.int64()),
            "tag": pa.array(tags, type=pa.string()),
            "is_rejected": pa.array(rejected_flags, type=pa.bool_()),
        },
        schema=schema,
    )
    infl_path = tmp / f"infl-{number:04d}-{source_id}.feather"
    feather.write_feather(table, infl_path, compression="lz4")
    return infl_path


def scan_unified_chunk(
    tmp: Path,
    item: tuple[int, tuple[str, BatchReader]],
) -> UnifiedWorkerChunk:
    """Scan one Stage 00c Arrow chunk once for all Stage 02 outputs."""
    number, (source_id, reader) = item
    want_rel = source_id in RELATION_SOURCES
    infl_flag = INFLECTION_FLAGS.get(source_id)
    allowed = WORKER_STATE["allowed"] if infl_flag is not None else frozenset()
    acc = (
        PairAccumulator(count_freq=infl_flag == SourceFlag.NKJP1M)
        if infl_flag is not None
        else None
    )
    morphynet_rows: list[tuple[str, ...]] = []
    wfn_links: list[Pair] = []
    affix_entries: list[Entry] = []
    with gc_disabled():
        keys: set[Key] = set()
        details: set[Detail] = set()
        flushed = 0
        for batch in reader():
            if want_rel:
                record_batch_relations(batch, keys, details)
                if len(keys) >= FLUSH_PAIRS:
                    dump_relations(
                        tmp,
                        spill_name(number, flushed, source_id),
                        keys,
                        details,
                    )
                    flushed += 1
                    keys, details = set(), set()
            if acc is not None and "inflection" in batch.schema.names:
                forms = cast("list[str]", batch["form"].to_pylist())
                infls = decode_inflection(
                    cast("pa.StructArray", batch["inflection"])
                )
                for form, infl in zip(forms, infls, strict=True):
                    record_inflection_row(form, infl, acc, allowed)
            record_batch_derivations(
                source_id, batch, morphynet_rows, wfn_links, affix_entries
            )
        if want_rel:
            dump_relations(
                tmp, spill_name(number, flushed, source_id), keys, details
            )
    infl_path = (
        write_inflection_spill(tmp, number, source_id, infl_flag, acc)
        if infl_flag is not None and acc is not None
        else None
    )
    return UnifiedWorkerChunk(
        source_id=source_id,
        inflection_spill=infl_path,
        morphynet_rows=morphynet_rows,
        wfn_links=wfn_links,
        affix_entries=affix_entries,
    )


def merge_inflection_chunks(
    paths: Iterable[Path],
) -> tuple[
    dict[Pair, int],
    dict[Pair, int],
    PairAnnotations,
    dict[Pair, int],
]:
    """Merge spilled per-worker inflection payloads and unlink each."""
    kept_pairs: dict[Pair, int] = {}
    kept_meta: dict[Pair, int] = {}
    kept_freq: dict[Pair, int] = {}
    kept_tags: dict[Pair, str] = {}
    rejected_pairs: dict[Pair, int] = {}
    for path in paths:
        table = feather.read_table(path)
        path.unlink()
        bit = int((table.schema.metadata or {})[b"infl_flag"])
        words = cast("list[str]", table["word"].to_pylist())
        lemmas = cast("list[str]", table["lemma"].to_pylist())
        metas = cast("list[int]", table["meta"].to_pylist())
        freqs = cast("list[int]", table["freq"].to_pylist())
        tags = cast("list[str]", table["tag"].to_pylist())
        flags = cast("list[bool]", table["is_rejected"].to_pylist())
        for word, lemma, meta, count, tag_str, is_rejected in zip(
            words, lemmas, metas, freqs, tags, flags, strict=True
        ):
            pair: Pair = (word, lemma)
            if is_rejected:
                rejected_pairs[pair] = rejected_pairs.get(pair, 0) | bit
                continue
            kept_pairs[pair] = kept_pairs.get(pair, 0) | bit
            kept_meta[pair] = kept_meta.get(pair, 0) | meta
            if count:
                kept_freq[pair] = kept_freq.get(pair, 0) + count
            if tag_str:
                prev = kept_tags.get(pair)
                kept_tags[pair] = (
                    intern(tag_str)
                    if prev is None
                    else merge_tag_strings(prev, tag_str)
                )
    return (
        kept_pairs,
        kept_meta,
        PairAnnotations(kept_freq, kept_tags),
        rejected_pairs,
    )


def unified_stage02_inputs(
    opts: WordRelationsOptions,
    workers: int,
) -> list[tuple[str, BatchReader]]:
    """Build per-source Stage 00c Arrow batch readers."""
    inputs: list[tuple[str, BatchReader]] = []
    for source_id in sorted(STAGE02_SOURCES):
        inputs.extend(
            parsed_word_batch_inputs(
                opts.parsed_sources_dir,
                workers,
                columns=columns_for_source(source_id),
                source_ids={source_id},
            )
        )
    return inputs


def run_unified_scan(
    opts: WordRelationsOptions,
    words: frozenset[str],
    allowed: frozenset[str],
    workers: int,
) -> tuple[
    Relations,
    tuple[dict[Pair, int], dict[Pair, int], PairAnnotations, dict[Pair, int]],
    tuple[
        dict[Pair, tuple[int, set[DerivMeta]]],
        dict[Pair, int],
        list[tuple[Pair, str]],
    ],
]:
    """Scan Stage 00c once for all Stage 02 relation tables."""
    inputs = unified_stage02_inputs(opts, workers)
    public = public_source_ids(opts.sources_dir)
    with tempfile.TemporaryDirectory(dir=opts.output_dir) as name:
        tmp = Path(name)
        chunks = list(
            parallel_map(
                partial(scan_unified_chunk, tmp),
                list(enumerate(inputs)),
                workers,
                setup=(init_allowed_lemmas, (allowed,)),
            )
        )
        relations = merge_relation_buckets(
            tmp,
            opts,
            words,
            public,
            workers,
        )
        infl_paths = [
            chunk.inflection_spill
            for chunk in chunks
            if chunk.inflection_spill is not None
        ]
        inflections = merge_inflection_chunks(infl_paths)
    source_ids = frozenset(chunk.source_id for chunk in chunks)
    morphynet_rows = [row for chunk in chunks for row in chunk.morphynet_rows]
    wfn_links = [link for chunk in chunks for link in chunk.wfn_links]
    affix_entries = [
        entry for chunk in chunks for entry in chunk.affix_entries
    ]
    affixes = parsed_affixes(affix_entries)
    raw_deriv, rej_deriv = load_morphynet_derivations(morphynet_rows, allowed)
    wfn_deferred = merge_polish_wfn(
        raw_deriv,
        opts.sources_dir,
        opts.downloads_dir,
        allowed,
        links=wfn_links,
        source_ids=source_ids,
        affixes=affixes,
    )
    return relations, inflections, (raw_deriv, rej_deriv, wfn_deferred)


@atomic_stage(WordRelationsOptions)
def build_word_relations(
    options: WordRelationsOptions | None = None,
) -> WordRelationsResult:
    """Build the inflection, derivation, and ambiguous tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else WordRelationsOptions()
    count = worker_count(opts.workers)
    words_path = opts.words_dir / WORDS_FILENAME
    words, lemma_masks = load_words_and_lemma_masks(words_path)
    allowed = frozenset(lemma_masks)
    summary_path = prepare_output_dir(opts.output_dir)
    relations, inflections, derivations = run_unified_scan(
        opts, words, allowed, count
    )
    raw_infl, infl_meta, annotations, rej_infl = inflections
    raw_deriv, rej_deriv, wfn_deferred = derivations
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
        sampling=TsvSampling(public_sources, opts.inflection_sample_modulus),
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
