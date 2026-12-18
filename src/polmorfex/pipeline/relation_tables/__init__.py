"""Write the word-relation tables and their SUMMARY.yaml."""

from polmorfex.pipeline.relation_tables.constants import (
    ACTIVE_INFLECTION_COLUMNS,
    DERIVATION_COLUMNS,
    INFLECTION_COLUMNS,
    INFLECTION_FLAG_COLUMNS,
)
from polmorfex.pipeline.relation_tables.functions import (
    format_deriv_meta,
    per_source,
    write_active_inflections_table,
    write_ambiguous_table,
    write_conflict_file,
    write_derivations_table,
    write_identity_forms_table,
    write_inflection_files,
    write_queued_inflections_file,
    write_relation_tables,
    write_relations_summary,
)
from polmorfex.pipeline.relation_tables.pair_annotations import (
    PairAnnotations,
)
from polmorfex.pipeline.relation_tables.written_relation_tables import (
    WrittenRelationTables,
)

__all__ = [
    "ACTIVE_INFLECTION_COLUMNS",
    "DERIVATION_COLUMNS",
    "INFLECTION_COLUMNS",
    "INFLECTION_FLAG_COLUMNS",
    "PairAnnotations",
    "WrittenRelationTables",
    "format_deriv_meta",
    "per_source",
    "write_active_inflections_table",
    "write_ambiguous_table",
    "write_conflict_file",
    "write_derivations_table",
    "write_identity_forms_table",
    "write_inflection_files",
    "write_queued_inflections_file",
    "write_relation_tables",
    "write_relations_summary",
]
