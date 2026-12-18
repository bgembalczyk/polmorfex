"""Relations between the words of Stage 01, one row per pair and kind.

Workers gather ``(word, other, relation)`` per input and spill them
into buckets by word; each bucket is merged and sorted on its own. The
tables that later stages read are built apart from this one.
"""

import gc
import heapq
import pickle
import tempfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import partial
from operator import itemgetter
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from polmorfex.core.io import SampledTsvWriter, read_column_set
from polmorfex.core.morphology import MORPH_SEPARATOR, is_word
from polmorfex.core.parallel import parallel_map
from polmorfex.core.sampling import in_pair_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.parsed_sources import parsed_word_inputs
from polmorfex.pipeline.words import BUCKETS, bucket_of, clean_word
from polmorfex.readers import reader_inputs

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.word_relations import WordRelationsOptions
    from polmorfex.readers import Entry, EntryReader

RELATIONS_FILENAME = "relations.tsv"
RELATION_COLUMNS = ("word", "other", "relation", "sources")
# The sources whose relations are read so far.
RELATION_SOURCES = frozenset(
    {
        "morphynet",
        "obserwatorium_uw",
        "polish_wfn",
        "sgjp",
        "polimorf",
        "nkjp1m",
        "korba",
        "ccpl",
        "kaikki_enwiktionary",
        "it_english_borrowings",
        "kaikki_plwiktionary",
        "klauze_dog_names",
        "plwordnet",
        "unisegments_metamorphosis",
    }
)
# Relations without a direction are stored once, in sorted order.
_SYMMETRIC = frozenset({"family", "synonym", "antonym", "variant", "see_also"})
_PART_SEPARATOR = "\x1e"
_FLUSH_PAIRS = 200_000

type Key = tuple[str, str, str]


type Outside = list[tuple[tuple[str, ...], list[str] | None, bool]]


class Relations(NamedTuple):
    """What was written, described for the stage summary."""

    table: dict[str, object]
    stats: dict[str, object]
    # Rows to log once the stage has cleared its ``removed`` folder.
    outside: Outside


def _word(value: str) -> str:
    """Return ``value`` as a word of the list, or nothing."""
    cleaned = clean_word(value)
    return cleaned.lower() if cleaned and is_word(cleaned) else ""


def entry_relations(entry: Entry) -> Iterator[Key]:
    """Yield what one occurrence says about two words."""
    # Agglutinates are pieces of words, not words.
    if entry.pos.startswith("aglt"):
        return
    word = _word(entry.form)
    lemma = _word(entry.lemma)
    if word and lemma and lemma != word:
        yield word, lemma, "inflection"
    # ``base+-suffix`` or ``prefix-+base``: the words are the bases.
    for formation in filter(None, entry.formation.split("|")):
        for part in formation.split(MORPH_SEPARATOR):
            base = "" if part.startswith("-") or part.endswith("-") else part
            if (base := _word(base)) and base != word:
                yield word, base, "derivation"
    for raw_word, raw_other, relation in entry.links:
        word, other = _word(raw_word), _word(raw_other)
        if word and other and word != other:
            if relation in _SYMMETRIC:
                word, other = sorted((word, other))
            yield word, other, relation


def _dump(directory: Path, name: str, keys: set[Key]) -> None:
    buckets: list[list[Key]] = [[] for _ in range(BUCKETS)]
    for key in keys:
        buckets[bucket_of(key[0])].append(key)
    for bucket, found in enumerate(buckets):
        with (directory / f"{bucket:02}-{name}.pkl").open("wb") as handle:
            pickle.dump(found, handle)


def _spill(directory: Path, item: tuple[int, tuple[str, EntryReader]]) -> None:
    number, (source_id, reader) = item
    gc.disable()
    keys: set[Key] = set()
    flushed = 0
    for entry in reader():
        keys.update(entry_relations(entry))
        if len(keys) >= _FLUSH_PAIRS:
            _dump(directory, f"{number:04}.{flushed}-{source_id}", keys)
            flushed += 1
            keys = set()
    _dump(directory, f"{number:04}.{flushed}-{source_id}", keys)


def _merge(directory: Path, public: frozenset[str], bucket: int) -> Path:
    gc.disable()
    found: defaultdict[Key, set[str]] = defaultdict(set)
    for path in sorted(directory.glob(f"{bucket:02}-*.pkl")):
        source_id = path.stem.split("-", 2)[2]
        # Written by this run into its own temporary directory.
        with path.open("rb") as handle:
            for key in pickle.load(handle):  # noqa: S301
                found[key].add(source_id)
        path.unlink()
    part = directory / f"{bucket:02}.tsv"
    with part.open("w", encoding="utf-8", newline="\n") as out:
        for key in sorted(found):
            sources = found[key]
            shown = ",".join(sorted(sources & public))
            row = "\t".join((*key, ",".join(sorted(sources))))
            out.write(f"{row}{_PART_SEPARATOR}{shown}\n")
    return part


def _rows(part: Path) -> Iterator[list[str]]:
    with part.open(encoding="utf-8", newline="\n") as handle:
        for line in handle:
            yield line.rstrip("\n").split(_PART_SEPARATOR)


def build_relations(
    opts: WordRelationsOptions,
    words_path: Path,
    workers: int,
) -> Relations:
    """Write ``relations.tsv`` for the words of Stage 01."""
    output_dir = opts.output_dir
    all_inputs = (
        parsed_word_inputs(opts.parsed_sources_dir, workers)
        if opts.parsed_sources_dir is not None
        else reader_inputs(opts.sources_dir, opts.downloads_dir, workers)
    )
    inputs = [item for item in all_inputs if item[0] in RELATION_SOURCES]
    public = public_source_ids(opts.sources_dir)
    words = read_column_set(words_path, "word")
    unrelated = set(words)
    kinds: Counter[str] = Counter()
    per_source: Counter[str] = Counter()
    outside: Outside = []
    with tempfile.TemporaryDirectory(dir=output_dir) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(_spill, tmp), list(enumerate(inputs)), workers
        ):
            pass
        parts = list(
            parallel_map(
                partial(_merge, tmp, public), list(range(BUCKETS)), workers
            )
        )
        with ExitStack() as stack:
            path = output_dir / RELATIONS_FILENAME
            table = SampledTsvWriter(
                stack,
                (path, path.with_name(f"sample_{path.name}")),
                RELATION_COLUMNS,
                public_sources=0,
            )
            for row, shown in heapq.merge(
                *map(_rows, parts), key=itemgetter(0)
            ):
                values = tuple(row.split("\t"))
                word, other, relation, sources = values
                public_values = (
                    [word, other, relation, shown] if shown else None
                )
                sampled = in_pair_sample(
                    word, other, opts.relation_sample_modulus
                )
                if word not in words or other not in words:
                    outside.append((values, public_values, sampled))
                    continue
                table.write_public(values, public_values, sampled=sampled)
                unrelated.discard(word)
                unrelated.discard(other)
                kinds[relation] += 1
                per_source.update(sources.split(","))
    return Relations(
        table.summary(output_dir),
        {
            "words": len(words),
            "words_with_relation": len(words) - len(unrelated),
            "per_relation": dict(sorted(kinds.items())),
            "per_source": dict(sorted(per_source.items())),
        },
        outside,
    )


def write_outside_log(output_dir: Path, outside: Outside) -> dict[str, object]:
    """Log the relations that name a word Stage 01 did not accept."""
    path = output_dir / "removed" / "relation_outside_word_list.tsv"
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (path, path.with_name(f"sample_{path.name}")),
            RELATION_COLUMNS,
            public_sources=0,
        )
        for values, public_values, sampled in outside:
            table.write_public(values, public_values, sampled=sampled)
    return {
        "name": "relation_outside_word_list",
        "description": (
            "Exclude relations naming a word that Stage 01 did not accept."
        ),
        "removed_count": len(outside),
        **table.summary(output_dir),
    }
