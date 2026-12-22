"""Build inflection, derivation, and ambiguous word-relation tables."""

from polmorfex.pipeline.word_relations.constants import WORKER_STATE
from polmorfex.pipeline.word_relations.dataclasses import (
    PairAccumulator,
    RunSummary,
    WordRelationsOptions,
    WordRelationsResult,
)
from polmorfex.pipeline.word_relations.functions import (
    build_word_relations,
    collect_inflections,
    collect_pairs,
    filter_inflections,
    init_allowed_lemmas,
    load_derivations,
    load_morphynet_derivations,
    merge_rejected,
    merge_tag_strings,
    parsed_morphynet_rows,
    parsed_wfn_links,
    partition_removed_rules,
    rich_records,
    split_abbreviations,
)
from polmorfex.pipeline.word_relations.named_tuples import (
    CollectedInflections,
    FilteredInflections,
    LoadedDerivations,
    MorphyNetDerivations,
    SplitAbbreviations,
    UnifiedScanResult,
)

__all__ = [
    "WORKER_STATE",
    "CollectedInflections",
    "FilteredInflections",
    "LoadedDerivations",
    "MorphyNetDerivations",
    "PairAccumulator",
    "RunSummary",
    "SplitAbbreviations",
    "UnifiedScanResult",
    "WordRelationsOptions",
    "WordRelationsResult",
    "build_word_relations",
    "collect_inflections",
    "collect_pairs",
    "filter_inflections",
    "init_allowed_lemmas",
    "load_derivations",
    "load_morphynet_derivations",
    "merge_rejected",
    "merge_tag_strings",
    "parsed_morphynet_rows",
    "parsed_wfn_links",
    "partition_removed_rules",
    "rich_records",
    "split_abbreviations",
]
