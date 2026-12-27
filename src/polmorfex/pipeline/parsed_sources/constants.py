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
NORMALIZED_COLUMNS: tuple[str, ...] = (
    "form",
    "lemma",
    "pos",
    "podklasa",
    "liczba",
    "przypadek",
    "rodzaj",
    "osoba",
    "stopień",
    "aspekt",
    "zaprzeczenie",
    "inne",
)
DIVIDER_COLUMN = "DIVIDER"
DIVIDER_VALUE = "<-- NORMALIZED | RAW -->"

# NKJP/SGJP tag class -> Polish subtype label (only when adding info
# beyond coarse ``pos``).
SUBTYPE_LABELS: dict[str, str] = {
    "depr": "forma deprecjatywna",
    "fin": "czas nieprzeszły",
    "praet": "czas przeszły",
    "impt": "tryb rozkazujący",
    "imps": "forma bezosobowa",
    "inf": "bezokolicznik",
    "ger": "rzeczownik odsłowny",
    "pact": "imiesłów przymiotnikowy czynny",
    "pacta": "przysłówek odimiesłowowy",
    "ppas": "imiesłów przymiotnikowy bierny",
    "pcon": "imiesłów przysłówkowy współczesny",
    "pant": "imiesłów przysłówkowy uprzedni",
    "bedzie": "czas przyszły być",
    "aglt": "aglutynant",
    "winien": "czasownik winien",
    "pred": "predykatyw",
    "adja": "forma złożeniowa",
    "adjp": "forma poprzyimkowa",
    "adjc": "forma orzecznikowa",
    "ppron12": "osobowy 1./2. osoby",
    "ppron3": "osobowy 3. osoby",
    "siebie": "zwrotny",
    "numcomp": "człon liczebnika",
    "romandig": "liczba rzymska",
    "xxs": "obcy odmienny",
    "xxx": "obcy nieodmienny",
}

# Atomic NKJP/SGJP feature token -> (slot index in 0..7, Polish label).
# Slots match NORMALIZED_COLUMNS[4:]: liczba, przypadek, rodzaj, osoba,
# stopień, aspekt, zaprzeczenie, inne.
CTAG_FEATURE_SLOTS: dict[str, tuple[int, str]] = {
    "sg": (0, "pojedyncza"),
    "pl": (0, "mnoga"),
    "nom": (1, "mianownik"),
    "gen": (1, "dopełniacz"),
    "dat": (1, "celownik"),
    "acc": (1, "biernik"),
    "inst": (1, "narzędnik"),
    "loc": (1, "miejscownik"),
    "voc": (1, "wołacz"),
    "m1": (2, "męski osobowy"),
    "m2": (2, "męski żywotny"),
    "m3": (2, "męski nieżywotny"),
    "f": (2, "żeński"),
    "n": (2, "nijaki"),
    "pri": (3, "pierwsza"),
    "sec": (3, "druga"),
    "ter": (3, "trzecia"),
    "pos": (4, "równy"),
    "com": (4, "wyższy"),
    "sup": (4, "najwyższy"),
    "imperf": (5, "niedokonany"),
    "perf": (5, "dokonany"),
    "aff": (6, "twierdząca"),
    "neg": (6, "przecząca"),
    "cond": (7, "tryb przypuszczający"),
    "col": (7, "zbiorowy"),
    "ncol": (7, "niezbiorowy"),
    "pt": (7, "plurale tantum"),
    "rec": (7, "rządzący"),
    "congr": (7, "uzgadniający"),
    "akc": (7, "akcentowana"),
    "nakc": (7, "nieakcentowana"),
    "praep": (7, "poprzyimkowa"),
    "npraep": (7, "niepoprzyimkowa"),
    "wok": (7, "wokaliczna"),
    "nwok": (7, "niewokaliczna"),
    "agl": (7, "z końcówką ruchomą"),
    "nagl": (7, "bez końcówki ruchomej"),
    "pun": (7, "z kropką"),
    "npun": (7, "bez kropki"),
}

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
