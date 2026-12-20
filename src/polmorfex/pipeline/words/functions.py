"""Collect every word of every source with its merged metadata."""

import heapq
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import partial
from operator import itemgetter
from pathlib import Path
from sys import intern
from typing import TYPE_CHECKING, cast

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.filters import WORD_LIST_FILTERS
from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    prepare_output_dir,
    sample_path_of,
    write_lemma_index,
    write_summary_yaml,
)
from polmorfex.core.morphology import canonical_word, clean, clean_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    LEMMA_INDEX_FILENAME,
    WORDS_DIRNAME,
    WORDS_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    LEMMA_SOURCES,
    mask_from_csv,
    public_source_ids,
)
from polmorfex.pipeline.bucket_spill import (
    bucket_of,
    gc_disabled,
    iter_bucket_payloads,
    read_part_rows,
    spill_name,
    write_bucket_payloads,
)
from polmorfex.pipeline.parsed_parquet import HINTS, decode_nested
from polmorfex.pipeline.parsed_sources import parsed_word_batch_inputs
from polmorfex.pipeline.words.constants import (
    BUCKETS,
    DICTIONARIES,
    FLUSH_WORDS,
    PART_SEPARATOR,
    SET_COLUMNS,
    SOURCE_COLUMNS,
    WORD_COLUMNS,
)
from polmorfex.pipeline.words.dataclasses import (
    MergedWords,
    WordsOptions,
    WordsResult,
)
from polmorfex.readers import coarse_pos

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    import pyarrow as pa

    from polmorfex.pipeline.parsed_parquet import BatchReader
    from polmorfex.pipeline.types import Counts, Facts, Removed
    from polmorfex.readers import Entry, EntryReader
    from polmorfex.readers.base.entry import Analysis

LEMMA_IN_COL = WORD_COLUMNS.index("lemma_in")
HOMONYMS_COL = WORD_COLUMNS.index("homonyms")
ACCEPTED_LEMMA_MASK = sum(LEMMA_SOURCES)
BATCH_EXTRA_COLUMNS = (
    ("pos", "pos"),
    ("name_types", "name_type"),
    ("qualifiers", "qualifiers"),
    ("segmentations", "segmentation"),
    ("affixes", "affix"),
    ("formations", "formation"),
    ("origin", "origin"),
)


def casing(token: str) -> str:
    """Return the casing class of ``token``."""
    if token.islower():
        return "lower"
    if token.isupper() and len(token) > 1:
        return "upper"
    return "title" if token.istitle() else "mixed"


def record(entry: Entry, source_id: str, facts: Facts, counts: Counts) -> None:
    """Record the facts and counts of one ``entry``."""
    lemma = canonical_word(entry.lemma)
    if lemma:
        facts[lemma].update((("sources", source_id), ("lemma_in", source_id)))
    word = canonical_word(entry.form)
    # Agglutinates (``m``, ``śmy``) are pieces of words, not words.
    if not word or entry.pos.startswith("aglt"):
        return
    found = facts[word]
    found.add(("sources", source_id))
    found.add(("casing", casing(clean_word(entry.form))))
    if lemma:
        found.add(("lemmas", intern(lemma)))
    for column, value in (
        ("pos", entry.pos),
        ("name_types", entry.name_type),
        ("qualifiers", entry.qualifiers),
        ("segmentations", entry.segmentation),
        ("affixes", entry.affix),
        ("formations", entry.formation),
        ("origin", entry.origin),
    ):
        if value:
            found.update(
                (column, intern(item))
                for item in clean(value).split("|")
                if item
            )
    record_analyses(entry, word, source_id, facts)
    if entry.token:
        counts[word, source_id] += 1


def record_analysis_items(
    analyses: tuple[Analysis, ...],
    row_info: tuple[str, str, bool],
    source_id: str,
    facts: Facts,
) -> None:
    """Record ``analyses`` for one row into ``facts``."""
    form, word, is_token = row_info
    found = facts[word]
    for analysis in analyses:
        # An analysis of another form (a phrase) is not of this word.
        if analysis.form not in {"", form}:
            continue
        if lemma := canonical_word(analysis.lemma):
            facts[lemma].update(
                (("sources", source_id), ("lemma_in", source_id))
            )
            found.add(("lemmas", intern(lemma)))
            if analysis.homonym:
                facts[lemma].add(("homonyms", intern(clean(analysis.homonym))))
        if is_token and analysis.tag:
            found.add(("pos", intern(clean(analysis.tag))))
        for value in (analysis.pos, analysis.coarse_pos):
            if value:
                found.add(("source_pos", intern(clean(value))))


def record_analyses(
    entry: Entry, word: str, source_id: str, facts: Facts
) -> None:
    """Record what the analyses and the homonym of ``entry`` say.

    A corpus token can have several analyses, each with its own lemma
    and tag; each one counts. The lemmas keep the homonym marks of the
    source, and the parts of speech are kept as the source writes them.
    """
    if entry.homonym and (lemma := canonical_word(entry.lemma)):
        facts[lemma].add(("homonyms", intern(clean(entry.homonym))))
    if entry.analyses:
        record_analysis_items(
            entry.analyses,
            (entry.form, word, entry.token),
            source_id,
            facts,
        )


def _record_batch_extras(
    batch: pa.RecordBatch,
    names: set[str],
    row_words: list[str | None],
    facts: Facts,
) -> None:
    """Add present optional text columns of ``batch`` to ``facts``."""
    for target_col, src_col in BATCH_EXTRA_COLUMNS:
        if src_col not in names:
            continue
        values = cast("list[str]", batch[src_col].to_pylist())
        for word, value in zip(row_words, values, strict=True):
            if not word or not value:
                continue
            found = facts[word]
            for item in clean(value).split("|"):
                if item:
                    found.add((target_col, intern(item)))


def record_batch(
    batch: pa.RecordBatch, source_id: str, facts: Facts, counts: Counts
) -> None:
    """Record one Arrow ``RecordBatch`` directly without ``Entry``."""
    names = set(batch.schema.names)
    forms = cast("list[str]", batch["form"].to_pylist())
    words = cast("list[str]", batch["form_key"].to_pylist())
    tokens = cast("list[bool]", batch["token"].to_pylist())
    lemmas = (
        cast("list[str]", batch["lemma_key"].to_pylist())
        if "lemma_key" in names
        else None
    )
    pos_col = (
        cast("list[str]", batch["pos"].to_pylist()) if "pos" in names else None
    )
    homonyms = (
        cast("list[str]", batch["homonym"].to_pylist())
        if "homonym" in names
        else None
    )
    src_fact = ("sources", source_id)
    lemma_facts = (src_fact, ("lemma_in", source_id))
    row_words: list[str | None] = [None] * batch.num_rows
    for idx, word in enumerate(words):
        lemma = lemmas[idx] if lemmas is not None else ""
        if lemma:
            facts[lemma].update(lemma_facts)
        if not word or (
            pos_col is not None and pos_col[idx].startswith("aglt")
        ):
            continue
        row_words[idx] = word
        found = facts[word]
        found.add(src_fact)
        found.add(("casing", casing(clean_word(forms[idx]))))
        if lemma:
            found.add(("lemmas", intern(lemma)))
            if homonyms is not None and homonyms[idx]:
                facts[lemma].add(("homonyms", intern(clean(homonyms[idx]))))
        if tokens[idx]:
            counts[word, source_id] += 1
    _record_batch_extras(batch, names, row_words, facts)
    if "analyses" in names:
        analyses_iter = cast(
            "Iterable[tuple[Analysis, ...]]",
            decode_nested(HINTS["analyses"], batch["analyses"]),
        )
        for row_word, form, is_token, analyses in zip(
            row_words, forms, tokens, analyses_iter, strict=True
        ):
            if row_word and analyses:
                record_analysis_items(
                    analyses, (form, row_word, is_token), source_id, facts
                )


def dump(directory: Path, name: str, facts: Facts, counts: Counts) -> None:
    """Write what was gathered into one file per bucket."""
    facts_of: list[dict[str, set[tuple[str, str]]]] = [
        {} for _ in range(BUCKETS)
    ]
    for word, found in facts.items():
        facts_of[bucket_of(word)][word] = found
    counts_of: list[Counts] = [Counter() for _ in range(BUCKETS)]
    for (word, source), count in counts.items():
        counts_of[bucket_of(word)][word, source] = count
    payloads = [
        (facts_of[bucket], counts_of[bucket]) for bucket in range(BUCKETS)
    ]
    write_bucket_payloads(directory, name, payloads)


def spill(directory: Path, item: tuple[int, tuple[str, EntryReader]]) -> None:
    """Read one source and flush its facts to ``directory``."""
    number, (source_id, reader) = item
    # No reference cycles here; scanning millions of sets wastes time.
    with gc_disabled():
        facts: Facts = defaultdict(set)
        counts: Counts = Counter()
        flushed = 0
        for entry in reader():
            record(entry, source_id, facts, counts)
            if len(facts) >= FLUSH_WORDS:
                dump(
                    directory,
                    spill_name(number, flushed, source_id),
                    facts,
                    counts,
                )
                flushed += 1
                facts, counts = defaultdict(set), Counter()
        dump(directory, spill_name(number, flushed, source_id), facts, counts)


def spill_batches(
    directory: Path, item: tuple[int, tuple[str, BatchReader]]
) -> None:
    """Read Arrow batches of one source and flush facts."""
    number, (source_id, reader) = item
    with gc_disabled():
        facts: Facts = defaultdict(set)
        counts: Counts = Counter()
        flushed = 0
        for batch in reader():
            record_batch(batch, source_id, facts, counts)
            if len(facts) >= FLUSH_WORDS:
                dump(
                    directory,
                    spill_name(number, flushed, source_id),
                    facts,
                    counts,
                )
                flushed += 1
                facts, counts = defaultdict(set), Counter()
        dump(directory, spill_name(number, flushed, source_id), facts, counts)


def render(
    word: str,
    found: set[tuple[str, str]],
    freq: dict[str, int],
) -> str:
    """Render the table row of ``word`` from its facts."""
    columns: defaultdict[str, set[str]] = defaultdict(set)
    for column, value in found:
        columns[column].add(value)
    # A coarse N/J/R/V says nothing next to a full tag of that class.
    tags = {value for value in columns["pos"] if len(value) > 1}
    columns["pos"] -= {coarse_pos(tag) for tag in tags}
    cells = [
        ("," if column in SOURCE_COLUMNS else "|").join(
            sorted(columns[column])
        )
        or EMPTY_CELL
        for column in SET_COLUMNS
    ]
    counted = "|".join(f"{source}={freq[source]}" for source in sorted(freq))
    return "\t".join((word, *cells, counted or EMPTY_CELL))


def merge_bucket(
    directory: Path,
    public: frozenset[str],
    bucket: int,
) -> tuple[Path, Removed, Counter[str]]:
    """Merge the spilled files of one bucket into a part file."""
    with gc_disabled():
        facts: Facts = defaultdict(set)
        public_facts: Facts = defaultdict(set)
        freq: defaultdict[str, Counter[str]] = defaultdict(Counter)
        for source_id, (found, counts) in iter_bucket_payloads(
            directory, bucket
        ):
            for word, values in found.items():
                facts[word] |= values
                if source_id in public:
                    public_facts[word] |= values
            for (word, source), count in counts.items():
                freq[word][source] += count

        removed: Removed = {rule.name: [] for rule in WORD_LIST_FILTERS}
        stats: Counter[str] = Counter()
        part = directory / f"{bucket:02}.tsv"
        with part.open("w", encoding="utf-8", newline="\n") as out:
            for word in sorted(facts):
                row = render(word, facts[word], freq.get(word, {}))
                found = public_facts.get(word)
                shown = (
                    render(
                        word,
                        found,
                        {
                            source: count
                            for source, count in freq.get(word, {}).items()
                            if source in public
                        },
                    )
                    if found
                    else ""
                )
                sources = row.split("\t")[1]
                listed = not DICTIONARIES.isdisjoint(sources.split(","))
                rules = [
                    rule
                    for rule in WORD_LIST_FILTERS
                    if not (listed and rule.spares_listed)
                    and rule.matches(word)
                ]
                hidden = not shown or any(rule.local_only for rule in rules)
                public_sources = "" if hidden else shown.split("\t")[1]
                for rule in rules:
                    removed[rule.name].append((word, sources, public_sources))
                if rules:
                    continue
                names = sources.split(",")
                stats.update(f"source:{name}" for name in names)
                if len(names) == 1:
                    stats[f"only:{names[0]}"] += 1
                stats["lemmas"] += row.split("\t")[2] != EMPTY_CELL
                out.write(f"{row}{PART_SEPARATOR}{shown}\n")
    return part, removed, stats


def word_of(row: list[str]) -> str:
    """Return the word of a part row."""
    return row[0].split("\t", 1)[0]


def write_table(
    paths: tuple[Path, Path],
    columns: Iterable[str],
    rows: Iterable[tuple[str, str]],
    modulus: int,
    root: Path,
) -> tuple[dict[str, object], int]:
    """Write a words table with its sample and return its summary."""
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack, paths, tuple(columns), public_sources=0
        )
        for row, shown in rows:
            word = row.partition("\t")[0]
            table.write_raw_public(
                row,
                shown or None,
                sampled=in_canary_sample(word, modulus),
                key=word,
            )
    return table.summary(root), table.sample_rows


def counts_with_prefix(stats: Counter[str], prefix: str) -> dict[str, int]:
    """Return the counts whose key has ``prefix``, without it."""
    return {
        key.removeprefix(prefix): count
        for key, count in sorted(stats.items())
        if key.startswith(prefix)
    }


def iter_with_lemma_index(
    merged: Iterable[tuple[str, str, str]],
    lemma_rows: list[tuple[str, int, str]],
) -> Iterator[tuple[str, str]]:
    """Yield rows for ``write_table`` and collect lemma index rows."""
    for word, row, shown in merged:
        head = row.split("\t", LEMMA_IN_COL + 1)
        listed = head[LEMMA_IN_COL]
        if listed != EMPTY_CELL:
            mask = mask_from_csv(listed) & ACCEPTED_LEMMA_MASK
            if mask:
                homonyms = row.split("\t")[HOMONYMS_COL]
                lemma_rows.append((word, mask, homonyms))
        yield row, shown


def _merge_buckets_and_write(
    opts: WordsOptions,
    tmp: Path,
    workers: int,
    public: frozenset[str],
) -> MergedWords:
    """Merge spilled buckets in ``tmp`` and write Stage 01 tables."""
    out = opts.output_dir
    removed: Removed = {rule.name: [] for rule in WORD_LIST_FILTERS}
    stats: Counter[str] = Counter()
    parts: list[Path] = []
    lemma_rows: list[tuple[str, int, str]] = []
    for part, found, counted in parallel_map(
        partial(merge_bucket, tmp, public), list(range(BUCKETS)), workers
    ):
        parts.append(part)
        stats.update(counted)
        for name_of_rule, rows in found.items():
            removed[name_of_rule].extend(rows)
    merged = heapq.merge(
        *(
            (
                (row.partition("\t")[0], row, shown)
                for row, shown in read_part_rows(part)
            )
            for part in parts
        ),
        key=itemgetter(0),
    )
    table, sample_rows = write_table(
        (out / WORDS_FILENAME, sample_path_of(out / WORDS_FILENAME)),
        WORD_COLUMNS,
        iter_with_lemma_index(merged, lemma_rows),
        opts.sample_modulus,
        out,
    )
    write_lemma_index(out / LEMMA_INDEX_FILENAME, lemma_rows)
    return MergedWords(table, sample_rows, stats, removed)


def merge_sources(
    opts: WordsOptions,
    inputs: Iterable[tuple[str, EntryReader]],
    workers: int,
    public: frozenset[str],
) -> MergedWords:
    """Spill every source into buckets, merge them, write the table."""
    with tempfile.TemporaryDirectory(dir=opts.output_dir) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(spill, tmp), list(enumerate(inputs)), workers
        ):
            pass
        return _merge_buckets_and_write(opts, tmp, workers, public)


def merge_source_batches(
    opts: WordsOptions,
    inputs: Iterable[tuple[str, BatchReader]],
    workers: int,
    public: frozenset[str],
) -> MergedWords:
    """Spill Arrow batch sources, merge buckets, write the table."""
    with tempfile.TemporaryDirectory(dir=opts.output_dir) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(spill_batches, tmp), list(enumerate(inputs)), workers
        ):
            pass
        return _merge_buckets_and_write(opts, tmp, workers, public)


def write_removed_tables(
    opts: WordsOptions,
    removed: Removed,
) -> list[dict[str, object]]:
    """Write the words each filter removed; return their summaries."""
    out = opts.output_dir
    rule_summaries: list[dict[str, object]] = []
    for rule in WORD_LIST_FILTERS:
        rows = sorted(removed[rule.name])
        summary, _ = write_table(
            (
                out / "removed" / f"{rule.name}.tsv",
                sample_path_of(out / "removed" / f"{rule.name}.tsv"),
            ),
            ("word", "sources"),
            (
                (f"{word}\t{sources}", f"{word}\t{shown}" if shown else "")
                for word, sources, shown in rows
            ),
            opts.sample_modulus,
            out,
        )
        rule_summaries.append(
            {
                "name": rule.name,
                "description": rule.description,
                "removed_count": len(rows),
                **summary,
            }
        )
    return rule_summaries


def words_summary(
    merged: MergedWords,
    total_words: int,
    total_removed: int,
    rule_summaries: list[dict[str, object]],
) -> dict[str, object]:
    """Build the ``SUMMARY.yaml`` content of the stage."""
    return {
        "stage": WORDS_DIRNAME,
        "description": (
            "Every unique lowercased word of every source, with the "
            "metadata of all sources merged: one column per kind of "
            "information, values joined by '|'."
        ),
        "tables": {"words": merged.table},
        "stats": {
            "total_words": total_words,
            "words_listed_as_lemma": merged.stats["lemmas"],
            "total_removed_unique": total_removed,
            "per_source": counts_with_prefix(merged.stats, "source:"),
            "only_in_source": counts_with_prefix(merged.stats, "only:"),
        },
        "removed": {"rules": rule_summaries},
    }


@atomic_stage(WordsOptions)
def collect_words(options: WordsOptions | None = None) -> WordsResult:
    """Collect the words of every source and write their artifacts."""
    t0 = time.perf_counter()
    opts = options if options is not None else WordsOptions()
    workers = worker_count(opts.workers)
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    inputs = parsed_word_batch_inputs(
        opts.parsed_sources_dir,
        workers,
        columns=(
            "form",
            "form_key",
            "lemma_key",
            "pos",
            "name_type",
            "qualifiers",
            "segmentation",
            "affix",
            "token",
            "formation",
            "origin",
            "homonym",
            "analyses",
        ),
    )
    merged = merge_source_batches(
        opts, inputs, workers, public_source_ids(opts.sources_dir)
    )
    rule_summaries = write_removed_tables(opts, merged.removed)
    total_removed = len(
        {row[0] for rows in merged.removed.values() for row in rows}
    )
    total_words = merged.table["rows"]
    assert isinstance(total_words, int)  # noqa: S101
    write_summary_yaml(
        summary_path,
        words_summary(merged, total_words, total_removed, rule_summaries),
        # Counts only, so the effect of a source shows in Git.
        public_keys=("stats",),
    )
    return WordsResult(
        data_path=out / WORDS_FILENAME,
        sample_path=sample_path_of(out / WORDS_FILENAME),
        summary_path=summary_path,
        total_words=total_words,
        total_removed=total_removed,
        sample_rows=merged.sample_rows,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=workers,
    )
