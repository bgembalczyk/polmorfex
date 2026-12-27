"""Constants of the ``parsed_sources`` stage."""

from polmorfex.pipeline.parsed_parquet import ENTRY_COLUMNS, KEY_COLUMNS

COLUMNS = (*ENTRY_COLUMNS, *KEY_COLUMNS, "sources")

# Sources temporarily copied verbatim from Stage 00b into Stage 00c.
COPIED_SOURCES: frozenset[str] = frozenset(
    {
        "ccpl",
        "morphynet",
        "nkjp1m",
        "polimorf",
        "polish_wfn",
        "sgjp",
        "unisegments_metamorphosis",
        "wiktionary_prefixes",
        "wiktionary_suffixes",
    }
)

# Sources with selected Stage 00b tables copied into Stage 00c.
COPIED_SOURCE_TABLES: dict[str, frozenset[str]] = {
    "kaikki_enwiktionary": frozenset(
        {
            "declinable_forms.tsv",
            "declinable_forms_alternatives.tsv",
            "declinable_forms_head_args2_exceptions.tsv",
            "declinable_forms_tags_schemas.tsv",
            "inflected_forms.tsv",
            "inflected_forms_alternatives.tsv",
            "inflected_forms_head_args2_exceptions.tsv",
            "inflected_forms_tags_schemas.tsv",
            "records.tsv",
            "records_head_name_exceptions.tsv",
        }
    ),
    "kaikki_plwiktionary": frozenset(
        {
            "etymology_links.tsv",
            "forms_endings.tsv",
            "forms_tags_schemas.tsv",
            "pos_titles.tsv",
            "records.tsv",
            "related.tsv",
            "related_phrases.tsv",
            "related_tags_schemas.tsv",
            "tags_schemas.tsv",
        }
    ),
    "obserwatorium_uw": frozenset(
        {
            "attested_forms.tsv",
            "records.tsv",
            "redirects.tsv",
            "references.tsv",
            "variants.tsv",
        }
    ),
    "plwordnet": frozenset(
        {
            "lexical_entries.tsv",
            "synset_pos_exceptions.tsv",
        }
    ),
}

# Columns excluded when copying selected Stage 00b TSV tables to 00c.
DROPPED_TABLE_COLUMNS: dict[tuple[str, str], frozenset[str]] = {
    ("kaikki_plwiktionary", "records.tsv"): frozenset({"senses.glosses"}),
    ("obserwatorium_uw", "records.tsv"): frozenset(
        {
            "developed_year",
            "registered_year",
            "senses.fields.Definicja.text",
        }
    ),
    ("obserwatorium_uw", "references.tsv"): frozenset({"level"}),
    ("wiktionary_prefixes", "records.tsv"): frozenset(
        {
            "meaning_en",
            "source_languages",
        }
    ),
    ("wiktionary_suffixes", "records.tsv"): frozenset(
        {
            "meaning_en",
            "source_languages",
        }
    ),
}

__all__ = [
    "COLUMNS",
    "COPIED_SOURCES",
    "COPIED_SOURCE_TABLES",
    "DROPPED_TABLE_COLUMNS",
]
