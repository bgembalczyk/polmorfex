"""List derivationally segmented words and find interfix compounds.

A compound is a word of the form ``before (stem interfix)+ stem after``
whose boundaries agree with Stage 03b/02 morphology:

- ``before`` is empty or ends at a real Stage 03b/02 prefix boundary;
- ``after`` is empty or starts at a real Stage 03b/02 suffix boundary;
- no interfix starts a Stage 03b/02 suffix (e.g. ``-owiec``, ``-owaty``)
  or immediately follows a Stage 03b/02 prefix (e.g. ``nad+użyć``);
- a Stage 03b cut inside a chain stem is only accepted inside the final
  stem when that stem carries the same suffix cut on its own.

Results are written to two separate tables: ``compounds_o.tsv`` (only
the ``-o-`` interfix, including Stage 03b combining stems before ``-o``)
and ``deferred/compounds_other.tsv`` (all remaining interfixes).
"""

from polmorfex.pipeline.compound_detection.boundaries import (
    Boundaries,
)
from polmorfex.pipeline.compound_detection.boundary_acc import (
    BoundaryAcc,
)
from polmorfex.pipeline.compound_detection.chain_config import (
    ChainConfig,
)
from polmorfex.pipeline.compound_detection.constants import (
    COMPOUND_COLUMNS,
    PREFIX_SUFFIX_TABLE,
    PREFIX_TABLE,
    SUFFIX_TABLE,
)
from polmorfex.pipeline.compound_detection.functions import (
    collect_boundaries,
    detect_compounds,
    expand_boundary_state,
    find_compound_chain,
    find_filtered_chain,
    format_compound_row,
    interfix_allowed,
    load_relation_parents,
    load_splits,
    o_combining_stems,
    pick_longer,
    read_prefix_suffix_splits,
    read_splits,
    valid_chain_end,
)
from polmorfex.pipeline.compound_detection.options import (
    CompoundDetectionOptions,
)
from polmorfex.pipeline.compound_detection.result import (
    CompoundDetectionResult,
)
from polmorfex.pipeline.compound_detection.types import (
    Chain,
    ParentRel,
)
from polmorfex.pipeline.compound_detection.word_index import (
    WordIndex,
)

__all__ = [
    "COMPOUND_COLUMNS",
    "PREFIX_SUFFIX_TABLE",
    "PREFIX_TABLE",
    "SUFFIX_TABLE",
    "Boundaries",
    "BoundaryAcc",
    "Chain",
    "ChainConfig",
    "CompoundDetectionOptions",
    "CompoundDetectionResult",
    "ParentRel",
    "WordIndex",
    "collect_boundaries",
    "detect_compounds",
    "expand_boundary_state",
    "find_compound_chain",
    "find_filtered_chain",
    "format_compound_row",
    "interfix_allowed",
    "load_relation_parents",
    "load_splits",
    "o_combining_stems",
    "pick_longer",
    "read_prefix_suffix_splits",
    "read_splits",
    "valid_chain_end",
]
