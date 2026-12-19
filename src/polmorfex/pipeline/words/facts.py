"""Aggregate typed word facts and token counts with DuckDB."""

from itertools import chain
from typing import TYPE_CHECKING, cast

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from polmorfex.readers.base import (
    COARSE_ADJ_POS,
    COARSE_NOUN_POS,
    COARSE_VERB_POS,
    coarse_pos,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import Counts, Facts

FACT_COLUMNS = ("word", "field", "value", "occurrences")
FIELDS_QUERY = """
WITH public_sources AS (SELECT unnest(?::VARCHAR[]) AS source),
deduplicated AS (
    SELECT word, field, value, sum(occurrences)::BIGINT AS count,
           bool_or(source IN (SELECT source FROM public_sources)) AS shown,
           sum(occurrences) FILTER (
               WHERE source IN (SELECT source FROM public_sources)
           )::BIGINT AS shown_count
    FROM read_parquet(?)
    GROUP BY word, field, value
),
grouped AS (
    SELECT word, field,
        list(value ORDER BY value) AS values,
        list(value ORDER BY value) FILTER (WHERE shown) AS public_values,
        string_agg(value || '=' || count, '|' ORDER BY value)
            FILTER (WHERE field = 'freq') AS freq,
        string_agg(value || '=' || shown_count, '|' ORDER BY value)
            FILTER (WHERE field = 'freq' AND shown) AS public_freq
    FROM deduplicated
    GROUP BY word, field
),
rendered AS (
    SELECT word, field,
        CASE
        WHEN field = 'freq' THEN freq
        WHEN field = 'pos'
            THEN array_to_string(pos_values(values, map(?, ?)), '|')
        WHEN field IN ('sources', 'lemma_in') THEN array_to_string(values, ',')
        ELSE array_to_string(values, '|') END AS full_value,
        CASE
        WHEN field = 'freq' THEN public_freq
        WHEN field = 'pos'
            THEN array_to_string(pos_values(public_values, map(?, ?)), '|')
        WHEN field IN ('sources', 'lemma_in')
            THEN array_to_string(public_values, ',')
        ELSE array_to_string(public_values, '|') END AS public_value
    FROM grouped
)

SELECT word, sources_full, sources_public, lemma_in_full IS NOT NULL,
       concat_ws(chr(9), word,
           coalesce(nullif(sources_full, ''), '-'),
           coalesce(nullif(lemma_in_full, ''), '-'),
           coalesce(nullif(lemmas_full, ''), '-'),
           coalesce(nullif(pos_full, ''), '-'),
           coalesce(nullif(name_types_full, ''), '-'),
           coalesce(nullif(qualifiers_full, ''), '-'),
           coalesce(nullif(segmentations_full, ''), '-'),
           coalesce(nullif(affixes_full, ''), '-'),
           coalesce(nullif(formations_full, ''), '-'),
           coalesce(nullif(origin_full, ''), '-'),
           coalesce(nullif(casing_full, ''), '-'),
           coalesce(nullif(freq_full, ''), '-')),
       concat_ws(chr(9), word,
           coalesce(nullif(sources_public, ''), '-'),
           coalesce(nullif(lemma_in_public, ''), '-'),
           coalesce(nullif(lemmas_public, ''), '-'),
           coalesce(nullif(pos_public, ''), '-'),
           coalesce(nullif(name_types_public, ''), '-'),
           coalesce(nullif(qualifiers_public, ''), '-'),
           coalesce(nullif(segmentations_public, ''), '-'),
           coalesce(nullif(affixes_public, ''), '-'),
           coalesce(nullif(formations_public, ''), '-'),
           coalesce(nullif(origin_public, ''), '-'),
           coalesce(nullif(casing_public, ''), '-'),
           coalesce(nullif(freq_public, ''), '-'))
FROM (
    PIVOT rendered ON field IN (
        'sources', 'lemma_in', 'lemmas', 'pos', 'name_types', 'qualifiers',
        'segmentations', 'affixes', 'formations', 'origin', 'casing', 'freq'
    )
    USING max(full_value) AS full, max(public_value) AS public
    GROUP BY word
)
ORDER BY word
"""
POS_MACRO = """
CREATE TEMP MACRO pos_values(tags, coarse) AS
    list_filter(tags, lambda value: NOT list_contains(
        list_transform(
            list_filter(tags, lambda tag: length(tag) > 1),
            lambda tag: coalesce(
                map_extract_value(coarse, split_part(tag, ':', 1)), 'NONE'
            )
        ),
        value
    ))
"""
COARSE = {
    tag: coarse_pos(tag)
    for tag in sorted(
        COARSE_NOUN_POS | COARSE_ADJ_POS | COARSE_VERB_POS | {"adv"}
    )
}
BATCH_SIZE = 65_536

type WordFacts = tuple[str, str, str | None, bool, str, str]


def write_facts(path: Path, source: str, facts: Facts, counts: Counts) -> None:
    """Write one bounded shard with explicit facts and token counts."""
    rows = chain(
        (
            (word, field, value, 0)
            for word, fields in facts.items()
            for field, value in fields
        ),
        (
            (word, "freq", origin, count)
            for (word, origin), count in counts.items()
        ),
    )
    columns = [pa.array(values) for values in zip(*rows, strict=True)]
    if not columns:
        return
    columns.append(pa.repeat(source, len(columns[0])))
    table = pa.Table.from_arrays(columns, names=[*FACT_COLUMNS, "source"])
    pq.write_table(table, path, compression="zstd")


def grouped_words(
    directory: Path, public: frozenset[str], workers: int
) -> Iterator[WordFacts]:
    """Stream ordered words with full and public projections."""
    paths = sorted(str(path) for path in directory.glob("*.parquet"))
    if not paths:
        return
    with duckdb.connect(
        config={"threads": workers, "temp_directory": str(directory / "spill")}
    ) as connection:
        connection.execute(POS_MACRO)
        pos_map = (list(COARSE), list(COARSE.values()))
        connection.execute(
            FIELDS_QUERY, [sorted(public), paths, *pos_map, *pos_map]
        )
        with connection.to_arrow_reader(BATCH_SIZE) as reader:
            for batch in reader:
                values = zip(
                    *(col.to_pylist() for col in batch.columns), strict=True
                )
                yield from cast("Iterator[WordFacts]", values)
