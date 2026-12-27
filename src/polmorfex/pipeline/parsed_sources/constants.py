"""Constants of the ``parsed_sources`` stage."""

# Sources copied from Stage 00b into Stage 00c.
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

# Normalized prefix columns and single divider marker for Stage 00c.
NORMALIZED_COLUMNS: tuple[str, ...] = ("form", "lemma", "pos", "ctag")
DIVIDER_COLUMN = "DIVIDER"
DIVIDER_VALUE = "<-- NORMALIZED | RAW -->"

# Internal coarse POS code -> Polish full label for Stage 00c ``pos``.
# Unknown/unrecognized class ("x": xxx, xxs, ign) maps to empty string.
POS_LABELS: dict[str, str] = {
    "subst": "rzeczownik",
    "adj": "przymiotnik",
    "verb": "czasownik",
    "adv": "przysłówek",
    "pron": "zaimek",
    "num": "liczebnik",
    "prep": "przyimek",
    "conj": "spójnik współrzędny",
    "comp": "spójnik podrzędny",
    "part": "partykuła",
    "interj": "wykrzyknik",
    "brev": "skrót",
    "frag": "fraza związana",
    "affix": "afiks",
    "phrase": "fraza",
    "dig": "liczba",
    "sym": "symbol",
    "interp": "interpunkcja",
}
CANONICAL_POS: frozenset[str] = frozenset(POS_LABELS.values())

# (source, filename) -> source cols consumed into NORMALIZED columns.
# Remaining columns keep their original order after DIVIDER.
TABLE_DIVIDERS: dict[tuple[str, str], tuple[str, ...]] = {
    ("ccpl", "records.tsv"): ("orth", "lex.base", "lex.ctag"),
    ("kaikki_enwiktionary", "declinable_forms.tsv"): (
        "word",
        "senses.form_of.word",
        "senses.tags",
    ),
    ("kaikki_enwiktionary", "inflected_forms.tsv"): (
        "word",
        "senses.form_of.word",
        "pos",
        "senses.tags",
    ),
    ("kaikki_enwiktionary", "records.tsv"): (
        "word",
        "pos",
        "head_templates.args.1",
    ),
    ("kaikki_plwiktionary", "records.tsv"): (
        "forms.form",
        "word",
        "pos_title",
        "tags",
        "forms.tags",
    ),
    ("kaikki_plwiktionary", "related.tsv"): ("word", "tags_id"),
    ("morphynet", "records.tsv"): (
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
    ),
    ("nkjp1m", "records.tsv"): ("tokens", "tags"),
    ("obserwatorium_uw", "attested_forms.tsv"): ("form",),
    ("obserwatorium_uw", "records.tsv"): ("headword",),
    ("obserwatorium_uw", "redirects.tsv"): ("headword",),
    ("obserwatorium_uw", "references.tsv"): ("target",),
    ("obserwatorium_uw", "variants.tsv"): ("variant",),
    ("plwordnet", "lexical_entries.tsv"): ("written_form", "part_of_speech"),
    ("plwordnet", "synset_pos_exceptions.tsv"): ("part_of_speech",),
    ("polimorf", "records.tsv"): ("form", "lexeme_row", "tag"),
    ("polish_wfn", "records.tsv"): ("word",),
    ("sgjp", "records.tsv"): ("form", "lexeme_row", "tag"),
    ("unisegments_metamorphosis", "records.tsv"): (
        "form",
        "lemma",
        "upos",
        "gender",
        "aspect",
        "case",
        "degree",
        "number",
    ),
    ("wiktionary_suffixes", "records.tsv"): ("suffix",),
    ("wiktionary_suffixes", "suffix_forms.tsv"): ("suffix", "meaning_en"),
}

__all__ = [
    "CANONICAL_POS",
    "COPIED_SOURCES",
    "COPIED_SOURCE_TABLES",
    "DIVIDER_COLUMN",
    "DIVIDER_VALUE",
    "DROPPED_TABLE_COLUMNS",
    "NORMALIZED_COLUMNS",
    "POS_LABELS",
    "TABLE_DIVIDERS",
]
