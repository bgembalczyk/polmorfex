"""Static registries for Stage 00b singleton-list unwrapping."""

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_LEMMA_ONLY_COLUMNS,
)
from polmorfex.pipeline.singleton_lists.dataclasses import (
    CompactSenseIndexSpec,
    DerivedPrefixSpec,
    DerivedTemplateSpec,
    ShapeConstantSpec,
    TableSplit,
)

# Columns equal to the prefix of a sibling JSON string column.
DERIVED_PREFIX_COLUMNS: SourceRegistry[dict[str, DerivedPrefixSpec]] = (
    SourceRegistry(
        "DERIVED_PREFIX_COLUMNS",
        {
            "nkjp1m": {"poses": DerivedPrefixSpec("tags", ":")},
        },
    )
)

# Per-source columns derived by prepending a constant prefix to a key.
DERIVED_TEMPLATE_COLUMNS: SourceRegistry[dict[str, DerivedTemplateSpec]] = (
    SourceRegistry(
        "DERIVED_TEMPLATE_COLUMNS",
        {
            "plwordnet": {"id": DerivedTemplateSpec("position", "plwn-ent-")},
        },
    )
)

COMPACT_SENSE_INDEX: SourceRegistry[CompactSenseIndexSpec] = SourceRegistry(
    "COMPACT_SENSE_INDEX",
    {
        "kaikki_plwiktionary": CompactSenseIndexSpec(),
    },
)

# Columns whose nested JSON list/null shape mirrors a template column
# with a single constant leaf string; omitted from active TSV.
SHAPE_CONSTANT_COLUMNS: SourceRegistry[dict[str, ShapeConstantSpec]] = (
    SourceRegistry(
        "SHAPE_CONSTANT_COLUMNS",
        {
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
        },
    )
)


# Per-source active table split rules evaluated in order.
TABLE_SPLITS: SourceRegistry[tuple[TableSplit, ...]] = SourceRegistry(
    "TABLE_SPLITS",
    {
        "kaikki_enwiktionary": (
            TableSplit(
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
            TableSplit(
                table_name="declinable_forms",
                required_column="senses.form_of.word",
                exact_values=(("inflection_templates.name", '"pl-adecl"'),),
                constant_columns=(
                    ("inflection_templates.name", '"pl-adecl"'),
                ),
                column_order=(
                    "word",
                    "pos",
                    "senses.form_of.word",
                    "senses.tags",
                    "senses.id",
                    "forms.form",
                    "forms.tags",
                ),
                defer_values=(("word", '"kopiący"'),),
                defer_non_null_columns=(
                    "etymology_templates.name",
                    "etymology_templates.args.1",
                    "etymology_templates.args.2",
                    "etymology_templates.args.3",
                    "etymology_links",
                ),
            ),
        ),
        "obserwatorium_uw": (
            TableSplit(
                table_name="redirects",
                required_column="fields.Odsyłacze.text",
                empty_columns=(
                    "fields.Informacja o pochodzeniu jednostki.text",
                    "fields.Informacje pozajęzykowe.text",
                    "fields.Informacja o rodzimości/obcości jednostki.text",
                    "fields.Informacja słowotwórcza.text",
                    "senses.fields.Definicja.text",
                    "senses.fields.Przykłady użycia.text",
                    "senses.fields.Odsyłacze.text",
                    "senses.fields.Warianty.text",
                ),
                column_order=(
                    "headword",
                    "fields.Odsyłacze.text",
                    "fields.Informacje dodatkowe.text",
                    "tags.label",
                ),
            ),
        ),
        "wiktionary_suffixes": (
            TableSplit(
                table_name="suffix_forms",
                required_column="suffix",
                empty_columns=(
                    "variants",
                    "meaning_pl",
                    "source_languages",
                    "etymology_pl",
                    "examples",
                ),
                exact_values=(
                    ("kind", "suffix_form"),
                    ("sources", "en"),
                ),
                constant_columns=(
                    ("kind", "suffix_form"),
                    ("sources", "en"),
                ),
                column_order=("suffix", "meaning_en"),
            ),
        ),
    },
)
