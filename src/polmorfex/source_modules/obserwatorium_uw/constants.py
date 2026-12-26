"""Constants of the Observatory UW source."""

# Labels of the UW Observatory field columns that name other words.
OBSERVATORIUM_SEE_ALSO_LABEL = "Odsyłacze"
OBSERVATORIUM_VARIANT_LABEL = "Warianty"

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
# kept: only the headword of an entry is read from them.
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


__all__ = [
    "OBSERVATORIUM_DROPPED_LABELS",
    "OBSERVATORIUM_LABELS",
    "OBSERVATORIUM_SEE_ALSO_LABEL",
    "OBSERVATORIUM_SENSE_LABELS",
    "OBSERVATORIUM_SKIP",
    "OBSERVATORIUM_VARIANT_LABEL",
]
