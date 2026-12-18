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
)
from polmorfex.pipeline.word_relations.types import (
    WorkerOutput,
)
from polmorfex.pipeline.word_relations.word_relations_options import (
    WordRelationsOptions,
)
from polmorfex.pipeline.word_relations.word_relations_result import (
    WordRelationsResult,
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
    "WordRelationsOptions",
    "WordRelationsResult",
    "WorkerOutput",
    "build_word_relations",
]
