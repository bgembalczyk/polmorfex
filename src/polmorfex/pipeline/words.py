"""Collect every word of every source with its merged metadata.

Workers gather ``word -> {(column, value)}`` per input and spill it
into buckets by word; each bucket is then merged and sorted on its own,
so memory stays bounded. Values of open-licensed sources are merged a
second time on their own: only they reach the committed sample.
"""

import gc
import heapq
import pickle
import re
import tempfile
import time
import zlib
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.filters import WORD_LIST_FILTERS
from polmorfex.core.io import (
    SampledTsvWriter,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.morphology import is_word
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
    WORDS_DIRNAME,
    WORDS_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.parsed_sources import parsed_word_inputs
from polmorfex.readers import coarse_pos, reader_inputs

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.readers import Entry, EntryReader

# Two thousand or so of several million words, under the 512 kB limit.
DEFAULT_WORD_LIST_MODULUS = 3000
BUCKETS = 64
_PART_SEPARATOR = "\x1e"
# Soft hyphens and zero-width characters make look-alike duplicates.
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\ufe0f]")
_GLUED = '?!…:;,)]}/("'
# Words a worker holds before writing them out; bounds its memory, or
# the workers together swap.
_FLUSH_WORDS = 200_000
# A word one of these lists is spared by some filters.
_DICTIONARIES = frozenset(
    {
        "sgjp",
        "polimorf",
        "polish_wfn",
        "morphynet",
        "unisegments_metamorphosis",
        "kaikki_plwiktionary",
        "kaikki_enwiktionary",
        "plwordnet",
    }
)
# Set-valued columns, in table order.
_SET_COLUMNS = (
    "sources",
    "lemma_in",
    "lemmas",
    "pos",
    "name_types",
    "qualifiers",
    "segmentations",
    "affixes",
    "formations",
    "origin",
    "casing",
)
WORD_COLUMNS = ("word", *_SET_COLUMNS, "freq")
_SOURCE_COLUMNS = ("sources", "lemma_in")

type Facts = defaultdict[str, set[tuple[str, str]]]
type Counts = Counter[tuple[str, str]]
type Removed = dict[str, list[tuple[str, str, str]]]


@dataclass(frozen=True, slots=True)
class WordsOptions:
    """Paths and parameters for the word list."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORDS_DIR
    sample_modulus: int = DEFAULT_WORD_LIST_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path | None = None


@dataclass(frozen=True, slots=True)
class WordsResult:
    """Summary of a completed word collection."""

    data_path: Path
    sample_path: Path
    summary_path: Path
    total_words: int
    total_removed: int
    sample_rows: int
    elapsed_seconds: float
    workers: int


def _casing(token: str) -> str:
    if token.islower():
        return "lower"
    if token.isupper() and len(token) > 1:
        return "upper"
    return "title" if token.istitle() else "mixed"


def _clean(value: str) -> str:
    """Drop invisible characters, collapse line breaks and tabs."""
    return " ".join(_INVISIBLE.sub("", value).split())


def clean_word(value: str) -> str:
    """Clean a word and cut what a source glued to its end."""
    return _clean(value).partition("{{")[0].rstrip(_GLUED)


def _record(
    entry: Entry, source_id: str, facts: Facts, counts: Counts
) -> None:
    lemma = clean_word(entry.lemma)
    if lemma and is_word(lemma):
        facts[lemma.lower()].update(
            (("sources", source_id), ("lemma_in", source_id))
        )
    token = clean_word(entry.form)
    # Agglutinates (``m``, ``śmy``) are pieces of words, not words.
    if not token or not is_word(token) or entry.pos.startswith("aglt"):
        return
    word = token.lower()
    found = facts[word]
    found.add(("sources", source_id))
    found.add(("casing", _casing(token)))
    if lemma and is_word(lemma):
        found.add(("lemmas", intern(lemma.lower())))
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
                for item in _clean(value).split("|")
                if item
            )
    if entry.token:
        counts[word, source_id] += 1


def bucket_of(word: str) -> int:
    """Return the bucket a word's rows are spilled into."""
    return zlib.crc32(word.encode("utf-8")) % BUCKETS


def _dump(directory: Path, name: str, facts: Facts, counts: Counts) -> None:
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


def _spill(directory: Path, item: tuple[int, tuple[str, EntryReader]]) -> None:
    number, (source_id, reader) = item
    # No reference cycles here; scanning millions of sets wastes time.
    gc.disable()
    facts: Facts = defaultdict(set)
    counts: Counts = Counter()
    flushed = 0
    for entry in reader():
        _record(entry, source_id, facts, counts)
        if len(facts) >= _FLUSH_WORDS:
            name = f"{number:04}.{flushed}-{source_id}"
            _dump(directory, name, facts, counts)
            flushed += 1
            facts, counts = defaultdict(set), Counter()
    _dump(directory, f"{number:04}.{flushed}-{source_id}", facts, counts)
    gc.enable()


def _render(
    word: str,
    found: set[tuple[str, str]],
    freq: dict[str, int],
) -> str:
    columns: defaultdict[str, set[str]] = defaultdict(set)
    for column, value in found:
        columns[column].add(value)
    # A coarse N/J/R/V says nothing next to a full tag of that class.
    tags = {value for value in columns["pos"] if len(value) > 1}
    columns["pos"] -= {coarse_pos(tag) for tag in tags}
    cells = [
        ("," if column in _SOURCE_COLUMNS else "|").join(
            sorted(columns[column])
        )
        or EMPTY_CELL
        for column in _SET_COLUMNS
    ]
    counted = "|".join(f"{source}={freq[source]}" for source in sorted(freq))
    return "\t".join((word, *cells, counted or EMPTY_CELL))


def _merge_bucket(
    directory: Path,
    public: frozenset[str],
    bucket: int,
) -> tuple[Path, Removed, Counter[str]]:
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
            row = _render(word, facts[word], freq.get(word, {}))
            found = public_facts.get(word)
            shown = (
                _render(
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
            listed = not _DICTIONARIES.isdisjoint(sources.split(","))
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
            out.write(f"{row}{_PART_SEPARATOR}{shown}\n")
    gc.enable()
    return part, removed, stats


def _rows(part: Path) -> Iterator[list[str]]:
    with part.open(encoding="utf-8", newline="\n") as handle:
        for line in handle:
            yield line.rstrip("\n").split(_PART_SEPARATOR)


def _word_of(row: list[str]) -> str:
    return row[0].split("\t", 1)[0]


def _write_table(
    paths: tuple[Path, Path],
    columns: Iterable[str],
    rows: Iterable[tuple[str, str]],
    modulus: int,
    root: Path,
) -> tuple[dict[str, object], int]:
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


def _counted(stats: Counter[str], prefix: str) -> dict[str, int]:
    return {
        key.removeprefix(prefix): count
        for key, count in sorted(stats.items())
        if key.startswith(prefix)
    }


def collect_words(options: WordsOptions | None = None) -> WordsResult:
    """Collect the words of every source and write their artifacts."""
    t0 = time.perf_counter()
    opts = options if options is not None else WordsOptions()
    workers = worker_count(opts.workers)
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    inputs = (
        parsed_word_inputs(opts.parsed_sources_dir, workers)
        if opts.parsed_sources_dir is not None
        else reader_inputs(opts.sources_dir, opts.downloads_dir, workers)
    )
    public = public_source_ids(opts.sources_dir)
    data_path = out / WORDS_FILENAME
    sample_path = sample_path_of(out / WORDS_FILENAME)

    removed: Removed = {rule.name: [] for rule in WORD_LIST_FILTERS}
    stats: Counter[str] = Counter()
    parts: list[Path] = []
    with tempfile.TemporaryDirectory(dir=out) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(_spill, tmp), list(enumerate(inputs)), workers
        ):
            pass
        for part, found, counted in parallel_map(
            partial(_merge_bucket, tmp, public), list(range(BUCKETS)), workers
        ):
            parts.append(part)
            stats.update(counted)
            for name_of_rule, rows in found.items():
                removed[name_of_rule].extend(rows)
        merged = heapq.merge(*(_rows(part) for part in parts), key=_word_of)
        table, sample_rows = _write_table(
            (data_path, sample_path),
            WORD_COLUMNS,
            ((row, shown) for row, shown in merged),
            opts.sample_modulus,
            out,
        )

    rule_summaries = []
    for rule in WORD_LIST_FILTERS:
        rows = sorted(removed[rule.name])
        summary, _ = _write_table(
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
    total_removed = len({row[0] for rows in removed.values() for row in rows})
    total_words = table["rows"]
    assert isinstance(total_words, int)  # noqa: S101
    write_summary_yaml(
        summary_path,
        {
            "stage": WORDS_DIRNAME,
            "description": (
                "Every unique lowercased word of every source, with the "
                "metadata of all sources merged: one column per kind of "
                "information, values joined by '|'."
            ),
            "tables": {"words": table},
            "stats": {
                "total_words": total_words,
                "words_listed_as_lemma": stats["lemmas"],
                "total_removed_unique": total_removed,
                "per_source": _counted(stats, "source:"),
                "only_in_source": _counted(stats, "only:"),
            },
            "removed": {"rules": rule_summaries},
        },
        # Counts only, so the effect of a source shows in Git.
        public_keys=("stats",),
    )
    return WordsResult(
        data_path=data_path,
        sample_path=sample_path,
        summary_path=summary_path,
        total_words=total_words,
        total_removed=total_removed,
        sample_rows=sample_rows,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
        workers=workers,
    )
