"""Constants of the ``parsed_sources`` stage."""

# Sources copied verbatim (all non-deferred tables) into Stage 00c.
COPIED_SOURCES: frozenset[str] = frozenset(
    {
        "ccpl",
        "morphynet",
        "polish_wfn",
        "unisegments_metamorphosis",
        "wiktionary_prefixes",
        "wiktionary_suffixes",
    }
)

# Sources with selected Stage 00b tables kept in Stage 00c.
# Consumed lookup/schema/exception/alternative tables are excluded
# because their values are already merged into the normalized outputs.
COPIED_SOURCE_TABLES: dict[str, frozenset[str]] = {
    "kaikki_enwiktionary": frozenset(
        {
            "declinable_forms.tsv",
            "inflected_forms.tsv",
            "records.tsv",
        }
    ),
    "kaikki_plwiktionary": frozenset(
        {
            "etymology_links.tsv",
            "records.tsv",
            "related.tsv",
            "related_phrases.tsv",
        }
    ),
    "nkjp1m": frozenset({"records.tsv"}),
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
    "polimorf": frozenset({"derived_rows_exceptions.tsv", "records.tsv"}),
    "sgjp": frozenset({"derived_rows_exceptions.tsv", "records.tsv"}),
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
# Prefixes indicate which POS group each feature applies to.
# Columns between ``lemma`` and ``DIVIDER`` that are empty across an
# entire table are omitted from that table's output TSV and sample.
NORMALIZED_COLUMNS: tuple[str, ...] = (
    "form",
    "lemma",
    "pos",
    "podklasa",
    "czas.tryb",
    "odm.liczba",
    "odm.przypadek",
    "odm.rodzaj",
    "czas_zaim.osoba",
    "przym_przysl.stopień",
    "czas.aspekt",
    "czas.zaprzeczenie",
    "rzecz_licz.zbiorowość",
    "licz.składnia",
    "zaim.akcent",
    "zaim.poprzyimkowość",
    "fon.wokaliczność",
    "czas.aglutynacyjność",
    "skrot.kropka",
    "rzecz.plurale_tantum",
)
DIVIDER_COLUMN = "DIVIDER"
DIVIDER_VALUE = "<-- NORMALIZED | RAW -->"

# NKJP/SGJP tag class -> Polish subtype label (only non-redundant info
# beyond coarse ``pos``, ``czas.tryb``, and ``czas_zaim.osoba``).
SUBTYPE_LABELS: dict[str, str] = {
    "depr": "forma deprecjatywna",
    "fin": "czas nieprzeszły",
    "praet": "czas przeszły",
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
    "winien": "winien",
    "pred": "predykatyw",
    "adja": "forma złożeniowa",
    "adjp": "forma poprzyimkowa",
    "adjc": "forma orzecznikowa",
    "ppron12": "osobowy",
    "ppron3": "osobowy",
    "siebie": "zwrotny",
    "numcomp": "człon",
    "romandig": "rzymska",
    "xxs": "obcy odmienny",
    "xxx": "obcy nieodmienny",
}

# NKJP/SGJP finite verb classes that carry indicative mood unless cond.
CLASS_MOOD_LABELS: dict[str, str] = {
    "impt": "rozkazujący",
    "fin": "oznajmujący",
    "praet": "oznajmujący",
    "imps": "oznajmujący",
    "bedzie": "oznajmujący",
    "winien": "oznajmujący",
}

# Atomic NKJP/SGJP feature token -> (slot index in 0..15, Polish label).
# Slots match NORMALIZED_COLUMNS[4:]: tryb, liczba, przypadek, rodzaj,
# osoba, stopień, aspekt, zaprzeczenie, 7 2-bit pairs, and inne (pt).
CTAG_FEATURE_SLOTS: dict[str, tuple[int, str]] = {
    "cond": (0, "przypuszczający"),
    "sg": (1, "pojedyncza"),
    "pl": (1, "mnoga"),
    "nom": (2, "mianownik"),
    "gen": (2, "dopełniacz"),
    "dat": (2, "celownik"),
    "acc": (2, "biernik"),
    "inst": (2, "narzędnik"),
    "loc": (2, "miejscownik"),
    "voc": (2, "wołacz"),
    "m1": (3, "męski osobowy"),
    "m2": (3, "męski żywotny"),
    "m3": (3, "męski nieżywotny"),
    "f": (3, "żeński"),
    "n": (3, "nijaki"),
    "pri": (4, "pierwsza"),
    "sec": (4, "druga"),
    "ter": (4, "trzecia"),
    "pos": (5, "równy"),
    "com": (5, "wyższy"),
    "sup": (5, "najwyższy"),
    "imperf": (6, "niedokonany"),
    "perf": (6, "dokonany"),
    "aff": (7, "twierdząca"),
    "neg": (7, "przecząca"),
    "col": (8, "zbiorowy"),
    "ncol": (8, "niezbiorowy"),
    "rec": (9, "rządzący"),
    "congr": (9, "uzgadniający"),
    "akc": (10, "akcentowana"),
    "nakc": (10, "nieakcentowana"),
    "praep": (11, "poprzyimkowa"),
    "npraep": (11, "niepoprzyimkowa"),
    "wok": (12, "wokaliczna"),
    "nwok": (12, "niewokaliczna"),
    "agl": (13, "z końcówką ruchomą"),
    "nagl": (13, "bez końcówki ruchomej"),
    "pun": (14, "z kropką"),
    "npun": (14, "bez kropki"),
    "pt": (15, "plurale tantum"),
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
