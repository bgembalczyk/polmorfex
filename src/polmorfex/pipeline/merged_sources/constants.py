"""Constants of the ``merged_sources`` stage."""

from polmorfex.pipeline.parsed_sources.constants import (
    AFFIX_NORMALIZED_COLUMNS,
    AFFIX_TYPE_LABELS,
    NORMALIZED_COLUMNS,
    RELATION_NORMALIZED_COLUMNS,
)

DATASET_COLUMN = "dataset"
DATASET_SEPARATOR = "|"

# Deterministic hash-partition bucket count for large tables (records).
N_BUCKETS = 128

# Active table types merged in Stage 00d, in deterministic output order.
TABLE_TYPES: tuple[str, ...] = ("records", "affixes", "relations")

# Projection constants for Stage 00c -> Stage 00d schemas.
TANTUM_COLUMN = "rzecz.tantum"
PLURALE_TANTUM_COLUMN = "rzecz.plurale_tantum"
SINGULARE_TANTUM_COLUMN = "rzecz.singulare_tantum"
AFFIX_TYPE_COLUMN = "affix_type"
SUFFIX_DERIVATION_TYPE = "derywacja sufiksalna"
PREFIX_DERIVATION_TYPE = "derywacja prefiksalna"
DERIVATION_TYPE = "derywacja"
UNDIRECTED_DERIVATION_TYPE = "derywacja nieskierowana"
RELATED_TYPE = "pokrewne"
PREFIX_LABEL = AFFIX_TYPE_LABELS["prefix"]
SUFFIX_LABEL = AFFIX_TYPE_LABELS["suffix"]

# Output ``records.tsv`` schema: replace the two tantum cols with one.
_RECORD_COLUMNS: tuple[str, ...] = tuple(
    TANTUM_COLUMN if col == PLURALE_TANTUM_COLUMN else col
    for col in NORMALIZED_COLUMNS
    if col != SINGULARE_TANTUM_COLUMN
)

# Output ``relations.tsv`` schema with ``affix_type`` split out.
_RELATION_COLUMNS: tuple[str, ...] = (
    "source",
    "target",
    "relation_type",
    "source_pos",
    "target_pos",
    AFFIX_TYPE_COLUMN,
    "affix",
)

# Canonical Stage 00c input schema for validating source TSV headers.
TABLE_INPUT_SCHEMAS: dict[str, tuple[str, ...]] = {
    "records": NORMALIZED_COLUMNS,
    "affixes": AFFIX_NORMALIZED_COLUMNS,
    "relations": RELATION_NORMALIZED_COLUMNS,
}

# Canonical normalized output schema for each Stage 00d table type.
TABLE_SCHEMAS: dict[str, tuple[str, ...]] = {
    "records": _RECORD_COLUMNS,
    "affixes": AFFIX_NORMALIZED_COLUMNS,
    "relations": _RELATION_COLUMNS,
}

# Primary and fallback lexical columns used as the canary sampling key.
TABLE_KEY_COLUMNS: dict[str, tuple[str, str]] = {
    "records": ("lemma", "form"),
    "affixes": ("affix", "form"),
    "relations": ("source", "target"),
}

# Strict group key columns used for Level 1-4 deduplication.
TABLE_GROUP_COLUMNS: dict[str, tuple[str, str]] = {
    "records": ("form", "lemma"),
    "affixes": ("form", "affix"),
    "relations": ("source", "target"),
}

# Ordered columns folded with ``|`` in Level 4 syncretism folding.
TABLE_FOLD_COLUMNS: dict[str, tuple[str, ...]] = {
    "records": (
        "odm.rodzaj",
        "odm.przypadek",
        "odm.liczba",
    ),
    "affixes": ("odm.rodzaj", "odm.przypadek", "odm.liczba"),
    "relations": (),
}

# Non-table metadata keys skipped when walking Stage 00c SUMMARY.yaml.
SKIP_SUMMARY_KEYS: frozenset[str] = frozenset(
    {
        "deferred_file",
        "deferred_files",
        "raw_deferred_file",
        "raw_deferred_files",
        "removed_file",
        "sample_file",
    }
)

# Columns in ``records.tsv`` whose empty value is semantically distinct.
RECORD_NO_NULL_SUBSUMPTION_COLUMNS: frozenset[str] = frozenset({TANTUM_COLUMN})

# Marked/distinct ``podklasa`` values blocking ``"" -> value``.
RECORD_MARKED_SUBCLASSES: frozenset[str] = frozenset(
    {
        "forma deprecjatywna",
        "człon",
        "forma złożeniowa",
        "forma poprzyimkowa",
        "forma orzecznikowa",
        "obcy odmienny",
        "obcy nieodmienny",
        "aglutynant",
        "predykatyw",
        "winien",
        "przysłówek odimiesłowowy",
    }
)

# Foreign token subclasses protected when ``pos`` is empty.
FOREIGN_SUBCLASSES: frozenset[str] = frozenset(
    {"obcy odmienny", "obcy nieodmienny"}
)

# Value refinement hierarchy for ``records.tsv`` column ``podklasa``.
RECORD_PODKLASA_HIERARCHY: dict[str, frozenset[str]] = {
    "imiesłów": frozenset(
        {
            "imiesłów przymiotnikowy bierny",
            "imiesłów przymiotnikowy czynny",
            "imiesłów przysłówkowy uprzedni",
            "imiesłów przysłówkowy współczesny",
        }
    )
}

# ``podklasa`` values blocked from ``"" -> value`` in ``affixes.tsv``.
AFFIX_BLOCKED_NULL_PODKLASA: frozenset[str] = frozenset(
    {"forma deprecjatywna", "temat"}
)

# Value refinement hierarchy for ``relations.tsv`` ``relation_type``.
RELATION_TYPE_HIERARCHY: dict[str, frozenset[str]] = {
    DERIVATION_TYPE: frozenset(
        {
            "zdrobnienie",
            "zgrubienie",
            "forma żeńska",
            "forma męska",
            "nazwa istoty młodej",
            "para aspektowa prosta",
            "para aspektowa wtórna",
            "przymiotnik relacyjny",
        }
    ),
    "etymologia": frozenset(
        {
            "etymologia: zapożyczenie",
            "etymologia: zapożyczenie książkowe",
            "etymologia: wyraz rodzimy",
            "etymologia: zapożyczenie niezaadaptowane",
            "etymologia: derywat",
            "etymologia: kalka",
        }
    ),
}

# Loose/undirected relation types excluded from Level 2 subsumption.
UNSUBSUMABLE_RELATION_TYPES: frozenset[str] = frozenset({RELATED_TYPE})

# Whitelisted Level 3 enrichment columns for ``records.tsv``.
ENRICHABLE_COLUMNS: frozenset[str] = frozenset(
    {
        "slowotw.typ",
        "segmentation",
        "czas.przechodniość",
    }
)

# Whitelisted Level 3 enrichment columns for ``affixes.tsv``.
AFFIX_ENRICHABLE_COLUMNS: frozenset[str] = frozenset(
    {
        "target_pos",
        "slowotw.typ",
    }
)

# Level 3 columns allowed only for lemma-only rows (``form == ""``).
LEMMA_ONLY_ENRICHABLE_COLUMNS: frozenset[str] = frozenset(
    {"odm.rodzaj", "odm.żywotność", "odm.osobowość", "czas.aspekt"}
)

# Whitelisted ``podklasa`` values eligible for Level 3 enrichment.
ENRICHABLE_SUBCLASSES: frozenset[str] = frozenset(
    {"relacyjny", "jakościowy", "dzierżawczy", "główny", "porządkowy"}
)

# Whitelisted ``rzecz.tantum`` values eligible for Level 3 enrichment.
ENRICHABLE_TANTUM_VALUES: frozenset[str] = frozenset({"singulare tantum"})

__all__ = [
    "AFFIX_BLOCKED_NULL_PODKLASA",
    "AFFIX_ENRICHABLE_COLUMNS",
    "AFFIX_TYPE_COLUMN",
    "DATASET_COLUMN",
    "DATASET_SEPARATOR",
    "DERIVATION_TYPE",
    "ENRICHABLE_COLUMNS",
    "ENRICHABLE_SUBCLASSES",
    "ENRICHABLE_TANTUM_VALUES",
    "FOREIGN_SUBCLASSES",
    "LEMMA_ONLY_ENRICHABLE_COLUMNS",
    "N_BUCKETS",
    "PLURALE_TANTUM_COLUMN",
    "PREFIX_DERIVATION_TYPE",
    "PREFIX_LABEL",
    "RECORD_MARKED_SUBCLASSES",
    "RECORD_NO_NULL_SUBSUMPTION_COLUMNS",
    "RECORD_PODKLASA_HIERARCHY",
    "RELATED_TYPE",
    "RELATION_TYPE_HIERARCHY",
    "SINGULARE_TANTUM_COLUMN",
    "SKIP_SUMMARY_KEYS",
    "SUFFIX_DERIVATION_TYPE",
    "SUFFIX_LABEL",
    "TABLE_FOLD_COLUMNS",
    "TABLE_GROUP_COLUMNS",
    "TABLE_INPUT_SCHEMAS",
    "TABLE_KEY_COLUMNS",
    "TABLE_SCHEMAS",
    "TABLE_TYPES",
    "TANTUM_COLUMN",
    "UNDIRECTED_DERIVATION_TYPE",
    "UNSUBSUMABLE_RELATION_TYPES",
]
