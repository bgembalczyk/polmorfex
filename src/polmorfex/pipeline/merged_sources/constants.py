"""Constants of the ``merged_sources`` stage."""

from polmorfex.pipeline.parsed_sources.constants import (
    AFFIX_NORMALIZED_COLUMNS,
    NORMALIZED_COLUMNS,
    RELATION_NORMALIZED_COLUMNS,
)

DATASET_COLUMN = "dataset"
DATASET_SEPARATOR = "|"

# Deterministic hash-partition bucket count for large tables (records).
N_BUCKETS = 128

# Active table types merged in Stage 00d, in deterministic output order.
TABLE_TYPES: tuple[str, ...] = ("records", "affixes", "relations")

# Canonical normalized schema for each Stage 00d table type.
TABLE_SCHEMAS: dict[str, tuple[str, ...]] = {
    "records": NORMALIZED_COLUMNS,
    "affixes": AFFIX_NORMALIZED_COLUMNS,
    "relations": RELATION_NORMALIZED_COLUMNS,
}

# Primary and fallback lexical columns used as the canary sampling key.
TABLE_KEY_COLUMNS: dict[str, tuple[str, str]] = {
    "records": ("lemma", "form"),
    "affixes": ("affix", "form"),
    "relations": ("source", "target"),
}

# Strict group key columns used for Level 1-3 deduplication.
TABLE_GROUP_COLUMNS: dict[str, tuple[str, str]] = {
    "records": ("form", "lemma"),
    "affixes": ("form", "affix"),
    "relations": ("source", "target"),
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
RECORD_NO_NULL_SUBSUMPTION_COLUMNS: frozenset[str] = frozenset(
    {"rzecz.plurale_tantum", "rzecz.singulare_tantum"}
)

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
    {"forma deprecjatywna"}
)

# Value refinement hierarchy for ``relations.tsv`` ``relation_type``.
RELATION_TYPE_HIERARCHY: dict[str, frozenset[str]] = {
    "derywacja": frozenset(
        {
            "derywacja sufiksalna",
            "derywacja prefiksalna",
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
UNSUBSUMABLE_RELATION_TYPES: frozenset[str] = frozenset({"pokrewne"})

# Whitelisted Level 3 enrichment columns for ``records.tsv``.
ENRICHABLE_COLUMNS: frozenset[str] = frozenset(
    {
        "slowotw.typ",
        "segmentation",
        "czas.przechodniość",
        "rzecz.singulare_tantum",
    }
)

# Level 3 columns allowed only for lemma-only rows (``form == ""``).
LEMMA_ONLY_ENRICHABLE_COLUMNS: frozenset[str] = frozenset(
    {"odm.rodzaj", "czas.aspekt"}
)

# Whitelisted ``podklasa`` values eligible for Level 3 enrichment.
ENRICHABLE_SUBCLASSES: frozenset[str] = frozenset(
    {"relacyjny", "jakościowy", "dzierżawczy", "główny", "porządkowy"}
)

__all__ = [
    "AFFIX_BLOCKED_NULL_PODKLASA",
    "DATASET_COLUMN",
    "DATASET_SEPARATOR",
    "ENRICHABLE_COLUMNS",
    "ENRICHABLE_SUBCLASSES",
    "FOREIGN_SUBCLASSES",
    "LEMMA_ONLY_ENRICHABLE_COLUMNS",
    "N_BUCKETS",
    "RECORD_MARKED_SUBCLASSES",
    "RECORD_NO_NULL_SUBSUMPTION_COLUMNS",
    "RECORD_PODKLASA_HIERARCHY",
    "RELATION_TYPE_HIERARCHY",
    "SKIP_SUMMARY_KEYS",
    "TABLE_GROUP_COLUMNS",
    "TABLE_KEY_COLUMNS",
    "TABLE_SCHEMAS",
    "TABLE_TYPES",
    "UNSUBSUMABLE_RELATION_TYPES",
]
