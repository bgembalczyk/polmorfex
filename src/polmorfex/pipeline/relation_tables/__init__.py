"""Write the word-relation tables and their SUMMARY.yaml."""

from polmorfex.pipeline.relation_tables.constants import (
    ACTIVE_INFLECTION_COLUMNS,
    DERIVATION_COLUMNS,
    INFLECTION_COLUMNS,
    INFLECTION_FLAG_COLUMNS,
)
from polmorfex.pipeline.relation_tables.data_classes import (
    PairAnnotations,
    WrittenRelationTables,
)
from polmorfex.pipeline.relation_tables.functions import (
    format_deriv_meta,
    pair_sampling,
    per_source,
    write_active_inflections_table,
    write_active_tables,
    write_ambiguous_table,
    write_conflict_file,
    write_deferred_queues,
    write_derivations_table,
    write_identity_forms_table,
    write_inflection_files,
    write_linguistic_queues,
    write_queued_inflections_file,
    write_relation_tables,
    write_relations_summary,
)

__all__ = [
    "ACTIVE_INFLECTION_COLUMNS",
    "DERIVATION_COLUMNS",
    "INFLECTION_COLUMNS",
    "INFLECTION_FLAG_COLUMNS",
    "PairAnnotations",
    "WrittenRelationTables",
    "format_deriv_meta",
    "pair_sampling",
    "per_source",
    "write_active_inflections_table",
    "write_active_tables",
    "write_ambiguous_table",
    "write_conflict_file",
    "write_deferred_queues",
    "write_derivations_table",
    "write_identity_forms_table",
    "write_inflection_files",
    "write_linguistic_queues",
    "write_queued_inflections_file",
    "write_relation_tables",
    "write_relations_summary",
]
