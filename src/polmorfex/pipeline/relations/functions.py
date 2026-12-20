"""Functions of the ``relations`` stage."""

import heapq
import tempfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import partial
from operator import itemgetter
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pyarrow as pa

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import SampledTsvWriter, read_column_set, sample_path_of
from polmorfex.core.morphology import MORPH_SEPARATOR, canonical_word
from polmorfex.core.parallel import parallel_map
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids
from polmorfex.pipeline.bucket_spill import (
    BUCKETS,
    bucket_of,
    gc_disabled,
    iter_bucket_tables,
    read_part_rows,
    spill_name,
    write_bucket_tables,
)
from polmorfex.pipeline.parsed_parquet import (
    HINTS,
    decode_links,
    decode_nested,
)
from polmorfex.pipeline.parsed_sources import parsed_word_batch_inputs

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.parsed_parquet import ArrowList, BatchReader
    from polmorfex.pipeline.types import Detail, Key, Outside
    from polmorfex.pipeline.word_relations import WordRelationsOptions
    from polmorfex.readers import Entry, EntryReader
    from polmorfex.readers.base.entry import Analysis, Relation
from polmorfex.pipeline.relations.constants import (
    FLUSH_PAIRS,
    PART_SEPARATOR,
    RELATION_COLUMNS,
    RELATION_SOURCES,
    RELATIONS_FILENAME,
    SYMMETRIC,
)
from polmorfex.pipeline.relations.relations import Relations


def analysis_relations(entry: Entry, word: str) -> Iterator[Key]:
    """Yield the inflection of ``word`` to each lemma of the analyses.

    A token can have several analyses, each with a lemma of its own.
    """
    for analysis in entry.analyses:
        if analysis.form in {"", entry.form}:
            lemma = canonical_word(analysis.lemma)
            if word and lemma and lemma != word:
                yield word, lemma, "inflection"


def entry_relations(entry: Entry) -> Iterator[Key]:
    """Yield what one occurrence says about two words."""
    # Agglutinates are pieces of words, not words.
    if entry.pos.startswith("aglt"):
        return
    word = canonical_word(entry.form)
    lemma = canonical_word(entry.lemma)
    if word and lemma and lemma != word:
        yield word, lemma, "inflection"
    yield from analysis_relations(entry, word)
    # ``base+-suffix`` or ``prefix-+base``: the words are the bases.
    for formation in filter(None, entry.formation.split("|")):
        for part in formation.split(MORPH_SEPARATOR):
            base = "" if part.startswith("-") or part.endswith("-") else part
            if (base := canonical_word(base)) and base != word:
                yield word, base, "derivation"
    for raw_word, raw_other, relation in entry.links:
        word, other = canonical_word(raw_word), canonical_word(raw_other)
        if word and other and word != other:
            if relation in SYMMETRIC:
                word, other = sorted((word, other))
            yield word, other, relation


def entry_details(entry: Entry) -> Iterator[Detail]:
    """Yield the names a source gives to the relations of ``entry``."""
    for relation in entry.relations:
        word = canonical_word(relation.word)
        other = canonical_word(relation.other)
        if relation.relation and word and other and word != other:
            if relation.relation in SYMMETRIC:
                word, other = sorted((word, other))
            yield word, other, relation.relation, relation.source


def _record_batch_formations(
    batch: pa.RecordBatch, row_words: list[str | None], keys: set[Key]
) -> None:
    """Add derivation relations from ``formation`` to ``keys``."""
    formations = cast("list[str]", batch["formation"].to_pylist())
    for word, formation_col in zip(row_words, formations, strict=True):
        if not word or not formation_col:
            continue
        for formation in filter(None, formation_col.split("|")):
            for part in formation.split(MORPH_SEPARATOR):
                base = (
                    "" if part.startswith("-") or part.endswith("-") else part
                )
                if (base := canonical_word(base)) and base != word:
                    keys.add((word, base, "derivation"))


def _record_batch_links(
    batch: pa.RecordBatch, row_words: list[str | None], keys: set[Key]
) -> None:
    """Add explicit ``links`` relations from ``batch`` to ``keys``."""
    links_iter = decode_links(cast("ArrowList", batch["links"]))
    for keep_word, links in zip(row_words, links_iter, strict=True):
        if keep_word is None or not links:
            continue
        for raw_word, raw_other, relation in links:
            w = canonical_word(raw_word)
            other = canonical_word(raw_other)
            if w and other and w != other:
                if relation in SYMMETRIC:
                    w, other = sorted((w, other))
                keys.add((w, other, relation))


def _record_batch_analyses(
    batch: pa.RecordBatch, row_words: list[str | None], keys: set[Key]
) -> None:
    """Add analysis inflection relations from ``batch`` to ``keys``."""
    forms = cast("list[str]", batch["form"].to_pylist())
    analyses_iter = cast(
        "Iterable[tuple[Analysis, ...]]",
        decode_nested(HINTS["analyses"], batch["analyses"]),
    )
    for word, form, analyses in zip(
        row_words, forms, analyses_iter, strict=True
    ):
        if not word or not analyses:
            continue
        for analysis in analyses:
            if analysis.form in {"", form}:
                lemma = canonical_word(analysis.lemma)
                if lemma and lemma != word:
                    keys.add((word, lemma, "inflection"))


def _record_batch_details(batch: pa.RecordBatch, details: set[Detail]) -> None:
    """Add source-named relation ``details`` from ``batch``."""
    rels_iter = cast(
        "Iterable[tuple[Relation, ...]]",
        decode_nested(HINTS["relations"], batch["relations"]),
    )
    for rels in rels_iter:
        for relation in rels:
            w = canonical_word(relation.word)
            other = canonical_word(relation.other)
            if relation.relation and w and other and w != other:
                if relation.relation in SYMMETRIC:
                    w, other = sorted((w, other))
                details.add((w, other, relation.relation, relation.source))


def record_batch_relations(
    batch: pa.RecordBatch, keys: set[Key], details: set[Detail]
) -> None:
    """Extract relation ``keys`` and ``details`` directly from Arrow."""
    names = set(batch.schema.names)
    words = cast("list[str]", batch["form_key"].to_pylist())
    lemmas = (
        cast("list[str]", batch["lemma_key"].to_pylist())
        if "lemma_key" in names
        else None
    )
    pos_col = (
        cast("list[str]", batch["pos"].to_pylist()) if "pos" in names else None
    )
    row_words: list[str | None] = [None] * batch.num_rows
    for idx, word in enumerate(words):
        if pos_col is not None and pos_col[idx].startswith("aglt"):
            continue
        row_words[idx] = word
        lemma = lemmas[idx] if lemmas is not None else ""
        if word and lemma and lemma != word:
            keys.add((word, lemma, "inflection"))
    if "analyses" in names:
        _record_batch_analyses(batch, row_words, keys)
    if "formation" in names:
        _record_batch_formations(batch, row_words, keys)
    if "links" in names:
        _record_batch_links(batch, row_words, keys)
    if "relations" in names:
        _record_batch_details(batch, details)


def spill_batches(
    directory: Path, item: tuple[int, tuple[str, BatchReader]]
) -> None:
    """Read Arrow batches of one source and flush relation keys."""
    number, (source_id, reader) = item
    with gc_disabled():
        keys: set[Key] = set()
        details: set[Detail] = set()
        flushed = 0
        for batch in reader():
            record_batch_relations(batch, keys, details)
            if len(keys) >= FLUSH_PAIRS:
                dump(
                    directory,
                    spill_name(number, flushed, source_id),
                    keys,
                    details,
                )
                flushed += 1
                keys, details = set(), set()
        dump(directory, spill_name(number, flushed, source_id), keys, details)


RELATION_SPILL_SCHEMA = pa.schema(
    [
        pa.field("word", pa.string(), nullable=False),
        pa.field("other", pa.string(), nullable=False),
        pa.field("relation", pa.string(), nullable=False),
        pa.field("name", pa.string(), nullable=False),
        pa.field("is_detail", pa.bool_(), nullable=False),
    ]
)


def dump(
    directory: Path, name: str, keys: set[Key], details: set[Detail]
) -> None:
    """Write ``keys`` and ``details`` as Arrow IPC (LZ4) buckets."""
    buckets: list[tuple[list[Key], list[Detail]]] = [
        ([], []) for _ in range(BUCKETS)
    ]
    for key in keys:
        buckets[bucket_of(key[0])][0].append(key)
    for detail in details:
        buckets[bucket_of(detail[0])][1].append(detail)
    tables: list[pa.Table] = []
    for bucket_keys, bucket_details in buckets:
        words = [k[0] for k in bucket_keys] + [d[0] for d in bucket_details]
        others = [k[1] for k in bucket_keys] + [d[1] for d in bucket_details]
        rels = [k[2] for k in bucket_keys] + [d[2] for d in bucket_details]
        names = [""] * len(bucket_keys) + [d[3] for d in bucket_details]
        flags = [False] * len(bucket_keys) + [True] * len(bucket_details)
        tables.append(
            pa.table(
                {
                    "word": pa.array(words, type=pa.string()),
                    "other": pa.array(others, type=pa.string()),
                    "relation": pa.array(rels, type=pa.string()),
                    "name": pa.array(names, type=pa.string()),
                    "is_detail": pa.array(flags, type=pa.bool_()),
                },
                schema=RELATION_SPILL_SCHEMA,
            )
        )
    write_bucket_tables(directory, name, tables)


def spill(directory: Path, item: tuple[int, tuple[str, EntryReader]]) -> None:
    """Read one source and flush its relation keys to ``directory``."""
    number, (source_id, reader) = item
    with gc_disabled():
        keys: set[Key] = set()
        details: set[Detail] = set()
        flushed = 0
        for entry in reader():
            keys.update(entry_relations(entry))
            details.update(entry_details(entry))
            if len(keys) >= FLUSH_PAIRS:
                dump(
                    directory,
                    spill_name(number, flushed, source_id),
                    keys,
                    details,
                )
                flushed += 1
                keys, details = set(), set()
        dump(directory, spill_name(number, flushed, source_id), keys, details)


def merge(directory: Path, public: frozenset[str], bucket: int) -> Path:
    """Merge the spilled files of one bucket into a relation table."""
    with gc_disabled():
        found: defaultdict[Key, set[str]] = defaultdict(set)
        named: defaultdict[Key, set[str]] = defaultdict(set)
        for source_id, table in iter_bucket_tables(directory, bucket):
            words = cast("list[str]", table["word"].to_pylist())
            others = cast("list[str]", table["other"].to_pylist())
            rels = cast("list[str]", table["relation"].to_pylist())
            detail_names = cast("list[str]", table["name"].to_pylist())
            flags = cast("list[bool]", table["is_detail"].to_pylist())
            for word, other, relation, name, is_detail in zip(
                words, others, rels, detail_names, flags, strict=True
            ):
                if is_detail:
                    if name:
                        named[word, other, relation].add(
                            f"{source_id}:{' '.join(name.split())}"
                        )
                else:
                    found[word, other, relation].add(source_id)
        part = directory / f"{bucket:02}.tsv"
        with part.open("w", encoding="utf-8", newline="\n") as out:
            for key in sorted(found):
                sources = found[key]
                shown = ",".join(sorted(sources & public))
                names = named.get(key, set())
                detail = "|".join(sorted(names)) or EMPTY_CELL
                visible = "|".join(
                    sorted(n for n in names if n.split(":", 1)[0] in public)
                )
                row = "\t".join((*key, ",".join(sorted(sources)), detail))
                out.write(
                    f"{row}{PART_SEPARATOR}{shown}\t{visible or EMPTY_CELL}\n"
                )
    return part


rows = read_part_rows


def merge_relation_buckets(
    tmp: Path,
    opts: WordRelationsOptions,
    words: frozenset[str],
    public: frozenset[str],
    workers: int,
) -> Relations:
    """Merge spilled relation buckets and write ``relations.tsv``."""
    output_dir = opts.output_dir
    sample_modulus = opts.relation_sample_modulus
    unrelated = set(words)
    kinds: Counter[str] = Counter()
    per_source: Counter[str] = Counter()
    outside: Outside = []
    parts = list(
        parallel_map(
            partial(merge, tmp, public), list(range(BUCKETS)), workers
        )
    )
    with ExitStack() as stack:
        path = output_dir / RELATIONS_FILENAME
        table = SampledTsvWriter(
            stack,
            (path, sample_path_of(path)),
            RELATION_COLUMNS,
            public_sources=0,
        )
        for row, shown in heapq.merge(*map(rows, parts), key=itemgetter(0)):
            values = tuple(row.split("\t"))
            word, other, relation, sources, _ = values
            shown_sources, shown_detail = shown.split("\t")
            sampled = in_canary_sample(word, sample_modulus)
            if word not in words or other not in words:
                public_values = (
                    [word, other, relation, shown_sources, shown_detail]
                    if shown_sources
                    else None
                )
                outside.append((values, public_values, sampled))
                continue
            public_row = (
                f"{word}\t{other}\t{relation}\t{shown_sources}\t{shown_detail}"
                if shown_sources
                else None
            )
            table.write_raw_public(row, public_row, sampled=sampled, key=word)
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


def build_relations(
    opts: WordRelationsOptions,
    words_path: Path,
    workers: int,
    *,
    words: frozenset[str] | None = None,
) -> Relations:
    """Write ``relations.tsv`` for the words of Stage 01."""
    output_dir = opts.output_dir
    inputs = parsed_word_batch_inputs(
        opts.parsed_sources_dir,
        workers,
        columns=(
            "form",
            "form_key",
            "lemma_key",
            "pos",
            "formation",
            "links",
            "analyses",
            "relations",
        ),
        source_ids=RELATION_SOURCES,
    )
    public = public_source_ids(opts.sources_dir)
    accepted_words = (
        frozenset(read_column_set(words_path, "word"))
        if words is None
        else words
    )
    with tempfile.TemporaryDirectory(dir=output_dir) as name:
        tmp = Path(name)
        for _ in parallel_map(
            partial(spill_batches, tmp), list(enumerate(inputs)), workers
        ):
            pass
        return merge_relation_buckets(
            tmp,
            opts,
            accepted_words,
            public,
            workers,
        )


def write_outside_log(output_dir: Path, outside: Outside) -> dict[str, object]:
    """Log the relations that name a word Stage 01 did not accept."""
    path = output_dir / "removed" / "relation_outside_word_list.tsv"
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (path, sample_path_of(path)),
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
