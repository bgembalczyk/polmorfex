"""Constants of the ``word_relations`` stage."""

from functools import cache

import pyarrow as pa

from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    Capability,
    sources_with,
)
from polmorfex.pipeline.polish_wfn import AFFIX_LISTS

WORKER_STATE: dict[str, frozenset[str]] = {}
INFLECTION_FLAGS = {source.source_id: source for source in INFLECTION_SOURCES}
AFFIX_SOURCE_IDS = AFFIX_LISTS.keys()


@cache
def stage02_sources() -> frozenset[str]:
    """Return the ids of the sources read by Stage 02."""
    return frozenset(
        (
            *sources_with(Capability.RELATIONS),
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
