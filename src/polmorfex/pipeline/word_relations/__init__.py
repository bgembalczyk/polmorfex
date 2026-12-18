"""Build inflection, derivation, and ambiguous word-relation tables."""

from polmorfex.pipeline.word_relations.constants import (
    DEFAULT_AMBIGUOUS_MODULUS,
    DEFAULT_ARCHAIC_MODULUS,
    DEFAULT_DERIVATION_MODULUS,
    DEFAULT_DIALECT_MODULUS,
    DEFAULT_IDENTITY_MODULUS,
    DEFAULT_INFLECTION_MODULUS,
    DEFAULT_MULTI_LEMMA_MODULUS,
    DEFAULT_POLIMORF_CONFLICT_MODULUS,
    DEFAULT_PROPER_NAME_MODULUS,
    DEFAULT_RARE_MODULUS,
    DEFAULT_RELATION_MODULUS,
    MORPHYNET_COLUMNS,
    WORKER_STATE,
)
from polmorfex.pipeline.word_relations.functions import (
    build_word_relations,
    collect_inflections,
    collect_pairs,
    init_allowed_lemmas,
    load_morphynet_derivations,
    merge_tag_strings,
    parsed_morphynet_rows,
    parsed_wfn_links,
    read_morphynet_rows,
    rich_records,
    split_abbreviations,
)
from polmorfex.pipeline.word_relations.options import (
    WordRelationsOptions,
)
from polmorfex.pipeline.word_relations.pair_accumulator import (
    PairAccumulator,
)
from polmorfex.pipeline.word_relations.result import (
    WordRelationsResult,
)
from polmorfex.pipeline.word_relations.types import (
    WorkerOutput,
)

__all__ = [
    "DEFAULT_AMBIGUOUS_MODULUS",
    "DEFAULT_ARCHAIC_MODULUS",
    "DEFAULT_DERIVATION_MODULUS",
    "DEFAULT_DIALECT_MODULUS",
    "DEFAULT_IDENTITY_MODULUS",
    "DEFAULT_INFLECTION_MODULUS",
    "DEFAULT_MULTI_LEMMA_MODULUS",
    "DEFAULT_POLIMORF_CONFLICT_MODULUS",
    "DEFAULT_PROPER_NAME_MODULUS",
    "DEFAULT_RARE_MODULUS",
    "DEFAULT_RELATION_MODULUS",
    "MORPHYNET_COLUMNS",
    "WORKER_STATE",
    "PairAccumulator",
    "WordRelationsOptions",
    "WordRelationsResult",
    "WorkerOutput",
    "build_word_relations",
    "collect_inflections",
    "collect_pairs",
    "init_allowed_lemmas",
    "load_morphynet_derivations",
    "merge_tag_strings",
    "parsed_morphynet_rows",
    "parsed_wfn_links",
    "read_morphynet_rows",
    "rich_records",
    "split_abbreviations",
]
