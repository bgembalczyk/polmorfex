"""Static registries for Stage 00b singleton-list unwrapping."""

from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_LEMMA_ONLY_COLUMNS,
)
from polmorfex.pipeline.singleton_lists.dataclasses import (
    ShapeConstantSpec,
    TableSplit,
)

# Columns whose nested JSON list/null shape mirrors a template column
# with a single constant leaf string; omitted from active TSV.
SHAPE_CONSTANT_COLUMNS: dict[str, dict[str, ShapeConstantSpec]] = {
    "kaikki_plwiktionary": {
        "senses.categories.kind": ShapeConstantSpec(
            template_column="senses.categories.name",
            leaf_value="other",
        ),
        "senses.categories.source": ShapeConstantSpec(
            template_column="senses.categories.name",
            leaf_value="w",
        ),
    },
}


# Per-source active table split rules (e.g., inflected forms without
# etymology or form paradigms routed to ``inflected_forms.tsv``).
TABLE_SPLITS: dict[str, TableSplit] = {
    "kaikki_enwiktionary": TableSplit(
        table_name="inflected_forms",
        required_column="senses.form_of.word",
        empty_columns=KAIKKI_EN_LEMMA_ONLY_COLUMNS,
        constant_columns=(("dataset", "kaikki_enwiktionary"),),
        column_order=(
            "word",
            "pos",
            "senses.form_of.word",
            "senses.tags",
            "senses.id",
        ),
    ),
}
