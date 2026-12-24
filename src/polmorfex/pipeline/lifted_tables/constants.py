"""Constants of the ``lifted_tables`` stage."""

from polmorfex.core.constants import (
    OBSERVATORIUM_SEE_ALSO_LABEL,
    OBSERVATORIUM_VARIANT_LABEL,
)

SEPARATOR = "."
GROUP_SEPARATOR = "||"
FEATURE_SEPARATOR = "|"
LISTS_KEY = "list_columns"
DEPTHS_KEY = "list_depths"
NULLABLE_KEY = "nullable_lists"
OBJECTS_KEY = "object_columns"
FEATURES_KEY = "feature_columns"
LABELLED_KEY = "labelled_columns"
LABEL_VALUES = ("text", "html")
ESCAPED_KEY = "escaped_columns"

NKJP_NS = "{http://www.nkjp.pl/ns/1.0}"

PLWN_DC = "{https://globalwordnet.github.io/schemas/dc/}"
# The attributes of the elements of plWordNet, as the names of the
# keys of the JSON: a sense, and a relation of a sense or of a synset.
PLWN_SENSE_ATTRIBUTES = ("id", "synset")
PLWN_RELATION_ATTRIBUTES = (
    "target",
    "relType",
    "note",
    f"{PLWN_DC}description",
    f"{PLWN_DC}identifier",
    f"{PLWN_DC}relation",
    f"{PLWN_DC}type",
)

OBSERVATORIUM_LABELS = (
    "Hasło opublikowane",
    "Opracowanie hasła",
    "Zgłoszenie hasła",
    "Hasło zgłoszone",
    OBSERVATORIUM_SEE_ALSO_LABEL,
    "Informacje dodatkowe",
    "Informacja o pochodzeniu jednostki",
    "Hasło zaktualizowane",
    "Aktualizacja hasła",
    "Informacje pozajęzykowe",
    "Informacja o rodzimości/obcości jednostki",
    "Informacja słowotwórcza",
    "Wymowa",
    OBSERVATORIUM_VARIANT_LABEL,
    "Informacja o przyczynie umieszczenia jednostki w słowniku",
    "Informacja gramatyczna",
    "Informacja o wartościowaniu",
    "Informacja o typie kontaktu",
    "Informacja frazeologiczna",
    "Informacja o wartości ekspresywnej jednostki",
    "Kolokacje",
    "Przykłady użycia",
)

OBSERVATORIUM_SENSE_LABELS = (
    "Definicja",
    "Przykłady użycia",
    OBSERVATORIUM_SEE_ALSO_LABEL,
    OBSERVATORIUM_VARIANT_LABEL,
    "Informacja gramatyczna",
    "Wymowa",
    "Kolokacje",
)

# The columns ``label.value`` of the fields that are accepted but not
# kept, as Stage 00c reads only the headword.
OBSERVATORIUM_DROPPED_LABELS = (
    "Hasło opublikowane",
    "Opracowanie hasła",
    "Zgłoszenie hasła",
    "Hasło zgłoszone",
    "Hasło zaktualizowane",
    "Aktualizacja hasła",
)
OBSERVATORIUM_SKIP = (
    *(f"{label}.text" for label in OBSERVATORIUM_DROPPED_LABELS),
    *(f"{label}.html" for label in OBSERVATORIUM_DROPPED_LABELS),
    *(
        f"{label}.text"
        for label in (
            "Wymowa",
            "Informacja o wartościowaniu",
            "Informacja o typie kontaktu",
            "Kolokacje",
            "Przykłady użycia",
        )
    ),
)

UD_FEATURES = (
    "AdpType",
    "Animacy",
    "Aspect",
    "Case",
    "Clitic",
    "ConjType",
    "Degree",
    "Gender",
    "Mood",
    "Number",
    "Number[psor]",
    "NumForm",
    "NumType",
    "Person",
    "Poss",
    "PrepCase",
    "PronType",
    "Tense",
    "Variant",
    "VerbForm",
    "VerbType",
    "Voice",
)

__all__ = [
    "DEPTHS_KEY",
    "ESCAPED_KEY",
    "FEATURES_KEY",
    "FEATURE_SEPARATOR",
    "GROUP_SEPARATOR",
    "LABELLED_KEY",
    "LABEL_VALUES",
    "LISTS_KEY",
    "NKJP_NS",
    "NULLABLE_KEY",
    "OBJECTS_KEY",
    "OBSERVATORIUM_DROPPED_LABELS",
    "OBSERVATORIUM_LABELS",
    "OBSERVATORIUM_SENSE_LABELS",
    "OBSERVATORIUM_SKIP",
    "PLWN_DC",
    "PLWN_RELATION_ATTRIBUTES",
    "PLWN_SENSE_ATTRIBUTES",
    "SEPARATOR",
    "UD_FEATURES",
]
