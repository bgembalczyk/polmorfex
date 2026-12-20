"""Constants of the ``lifted_tables`` stage."""

SEPARATOR = "."
GROUP_SEPARATOR = "||"
FEATURE_SEPARATOR = "|"
LISTS_KEY = "list_columns"
OBJECTS_KEY = "object_columns"
FEATURES_KEY = "feature_columns"
LABELLED_KEY = "labelled_columns"
LABEL_VALUES = ("text", "html")
ESCAPED_KEY = "escaped_columns"

XML_NS = "{http://www.w3.org/XML/1998/namespace}"
NKJP_NS = "{http://www.nkjp.pl/ns/1.0}"
KORBA_ATTRIBUTES = (
    f"{XML_NS}id",
    "corresp",
    f"{NKJP_NS}nps",
    f"{NKJP_NS}rejected",
    f"{NKJP_NS}manual",
    "n",
    "type",
)
KORBA_CHILDREN = ("tag", "attributes", "text", "tail", "children")

OBSERVATORIUM_LABELS = (
    "Hasło opublikowane",
    "Opracowanie hasła",
    "Zgłoszenie hasła",
    "Hasło zgłoszone",
    "Odsyłacze",
    "Informacje dodatkowe",
    "Informacja o pochodzeniu jednostki",
    "Hasło zaktualizowane",
    "Aktualizacja hasła",
    "Informacje pozajęzykowe",
    "Informacja o rodzimości/obcości jednostki",
    "Informacja słowotwórcza",
    "Wymowa",
    "Warianty",
    "Informacja o przyczynie umieszczenia jednostki w słowniku",
    "Informacja gramatyczna",
    "Informacja o wartościowaniu",
    "Informacja o typie kontaktu",
    "Informacja frazeologiczna",
    "Informacja o wartości ekspresywnej jednostki",
    "Kolokacje",
    "Przykłady użycia",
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
