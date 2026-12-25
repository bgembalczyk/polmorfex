"""Constants of the Observatory UW reader."""

from polmorfex.core.constants import (
    OBSERVATORIUM_SEE_ALSO_LABEL,
    OBSERVATORIUM_VARIANT_LABEL,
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

UW_ORIGINS = {
    "angielskie": "en",
    "francuskie": "fr",
    "japońskie": "ja",
    "niemieckie": "de",
    "włoskie": "it",
    "rosyjskie": "ru",
    "łacińskie": "la",
}


UW_LINKS = {
    OBSERVATORIUM_SEE_ALSO_LABEL: "see_also",
    OBSERVATORIUM_VARIANT_LABEL: "variant",
}

__all__ = [
    "OBSERVATORIUM_DROPPED_LABELS",
    "OBSERVATORIUM_LABELS",
    "OBSERVATORIUM_SENSE_LABELS",
    "OBSERVATORIUM_SKIP",
    "UW_LINKS",
    "UW_ORIGINS",
]
