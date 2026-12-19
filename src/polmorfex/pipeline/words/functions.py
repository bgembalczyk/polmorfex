"""Collect every word of every source with its merged metadata."""

import gc
import heapq
import pickle
import tempfile
import time
import zlib
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.filters import WORD_LIST_FILTERS
from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.morphology import canonical_word, clean, clean_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import WORDS_DIRNAME, WORDS_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.parsed_sources import parsed_word_inputs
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
from polmorfex.pipeline.words.facts import grouped_words, write_facts
from polmorfex.readers import coarse_pos, reader_inputs

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.types import Counts, Facts, Removed
    from polmorfex.pipeline.words.facts import WordFacts
    from polmorfex.readers import Entry, EntryReader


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
    if entry.token:
        counts[word, source_id] += 1


def bucket_of(word: str) -> int:
    """Return the bucket a word's rows are spilled into."""
    return zlib.crc32(word.encode("utf-8")) % BUCKETS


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
    for bucket in range(BUCKETS):
        path = directory / f"{bucket:02}-{name}.pkl"
        with path.open("wb") as handle:
            pickle.dump((facts_of[bucket], counts_of[bucket]), handle)


def spill(directory: Path, item: tuple[int, tuple[str, EntryReader]]) -> None:
    """Read one source and flush its facts to ``directory``."""
    number, (source_id, reader) = item
    # No reference cycles here; scanning millions of sets wastes time.
    gc.disable()
    facts: Facts = defaultdict(set)
    counts: Counts = Counter()
    flushed = 0
    for entry in reader():
        record(entry, source_id, facts, counts)
        if len(facts) >= FLUSH_WORDS:
            name = f"{number:04}.{flushed}-{source_id}"
            dump(directory, name, facts, counts)
            flushed += 1
            facts, counts = defaultdict(set), Counter()
    dump(directory, f"{number:04}.{flushed}-{source_id}", facts, counts)
    gc.enable()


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
    gc.disable()
    facts: Facts = defaultdict(set)
    public_facts: Facts = defaultdict(set)
    freq: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for path in sorted(directory.glob(f"{bucket:02}-*.pkl")):
        source_id = path.stem.split("-", 2)[2]
        # Written by this run into its own temporary directory.
        with path.open("rb") as handle:
            found, counts = pickle.load(handle)  # noqa: S301
        for word, values in found.items():
            facts[word] |= values
            if source_id in public:
                public_facts[word] |= values
        for (word, source), count in counts.items():
            freq[word][source] += count
        path.unlink()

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
                if not (listed and rule.spares_listed) and rule.matches(word)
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
    gc.enable()
    return part, removed, stats


def read_part_rows(part: Path) -> Iterator[list[str]]:
    """Yield the split lines of one part file."""
    with part.open(encoding="utf-8", newline="\n") as handle:
        for line in handle:
            yield line.rstrip("\n").split(PART_SEPARATOR)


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
            values = tuple(row.split("\t"))
            table.write_public(
                values,
                shown.split("\t") if shown else None,
                sampled=in_canary_sample(values[0], modulus),
            )
    return table.summary(root), table.sample_rows


def counts_with_prefix(stats: Counter[str], prefix: str) -> dict[str, int]:
    """Return the counts whose key has ``prefix``, without it."""
    return {
        key.removeprefix(prefix): count
        for key, count in sorted(stats.items())
        if key.startswith(prefix)
    }


def merge_sources(
    opts: WordsOptions,
    inputs: Iterable[tuple[str, EntryReader]],
    workers: int,
    public: frozenset[str],
) -> MergedWords:
    """Spill every source into buckets, merge them, write the table."""
    if opts.aggregation_engine == "duckdb":
        return merge_columnar(opts, inputs, workers, public)
    out = opts.output_dir
    removed: Removed = {rule.name: [] for rule in WORD_LIST_FILTERS}
    stats: Counter[str] = Counter()
    parts: list[Path] = []
    with tempfile.TemporaryDirectory(dir=out) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(spill, tmp), list(enumerate(inputs)), workers
        ):
            pass
        for part, found, counted in parallel_map(
            partial(merge_bucket, tmp, public), list(range(BUCKETS)), workers
        ):
            parts.append(part)
            stats.update(counted)
            for name_of_rule, rows in found.items():
                removed[name_of_rule].extend(rows)
        merged = heapq.merge(
            *(read_part_rows(part) for part in parts), key=word_of
        )
        table, sample_rows = write_table(
            (out / WORDS_FILENAME, sample_path_of(out / WORDS_FILENAME)),
            WORD_COLUMNS,
            ((row, shown) for row, shown in merged),
            opts.sample_modulus,
            out,
        )
    return MergedWords(table, sample_rows, stats, removed)


def spill_columnar(
    directory: Path, item: tuple[int, tuple[str, EntryReader]]
) -> None:
    """Write bounded shards of source facts, deduplicated per shard."""
    number, (source_id, reader) = item
    facts: Facts = defaultdict(set)
    counts: Counts = Counter()
    flushed = 0
    gc.disable()
    try:
        for entry in reader():
            record(entry, source_id, facts, counts)
            if len(facts) >= FLUSH_WORDS:
                path = directory / f"{number:04}.{flushed}.parquet"
                write_facts(path, source_id, facts, counts)
                flushed += 1
                facts, counts = defaultdict(set), Counter()
        path = directory / f"{number:04}.{flushed}.parquet"
        write_facts(path, source_id, facts, counts)
    finally:
        gc.enable()


def filtered_rows(
    rows: Iterable[WordFacts], removed: Removed, stats: Counter[str]
) -> Iterator[tuple[str, str]]:
    """Apply the word filters and render full and public TSV rows."""
    for word, sources, public_sources, has_lemma, row, shown in rows:
        names = sources.split(",")
        listed = not DICTIONARIES.isdisjoint(names)
        rules = [
            rule
            for rule in WORD_LIST_FILTERS
            if not (listed and rule.spares_listed) and rule.matches(word)
        ]
        if rules:
            keep = not any(rule.local_only for rule in rules)
            for rule in rules:
                removed[rule.name].append(
                    (word, sources, (public_sources or "") if keep else "")
                )
            continue
        stats.update(f"source:{name}" for name in names)
        if len(names) == 1:
            stats[f"only:{names[0]}"] += 1
        stats["lemmas"] += has_lemma
        yield row, shown if public_sources else ""


def merge_columnar(
    opts: WordsOptions,
    inputs: Iterable[tuple[str, EntryReader]],
    workers: int,
    public: frozenset[str],
) -> MergedWords:
    """Aggregate source facts and stream the final word table."""
    out = opts.output_dir
    removed: Removed = {rule.name: [] for rule in WORD_LIST_FILTERS}
    stats: Counter[str] = Counter()
    with tempfile.TemporaryDirectory(dir=out) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(spill_columnar, tmp), list(enumerate(inputs)), workers
        ):
            pass
        rows = filtered_rows(
            grouped_words(tmp, public, workers), removed, stats
        )
        table, sample_rows = write_table(
            (out / WORDS_FILENAME, sample_path_of(out / WORDS_FILENAME)),
            WORD_COLUMNS,
            rows,
            opts.sample_modulus,
            out,
        )
    return MergedWords(table, sample_rows, stats, removed)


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
    inputs = (
        parsed_word_inputs(
            opts.parsed_sources_dir,
            workers,
            columns=(
                "form",
                "lemma",
                "pos",
                "name_type",
                "qualifiers",
                "segmentation",
                "affix",
                "token",
                "formation",
                "origin",
            ),
        )
        if opts.parsed_sources_dir is not None
        else reader_inputs(opts.sources_dir, opts.downloads_dir, workers)
    )
    merged = merge_sources(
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
