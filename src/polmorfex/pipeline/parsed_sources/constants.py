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
    "odm.liczba",
    "odm.przypadek",
    "odm.rodzaj",
    "czas.tryb",
    "czas.aspekt",
    "czas.zaprzeczenie",
    "czas.aglutynacyjność",
    "czas.przechodniość",
    "czas_zaim.osoba",
    "przym_przysl.stopień",
    "rzecz.plurale_tantum",
    "rzecz_licz.zbiorowość",
    "licz.składnia",
    "zaim.akcent",
    "zaim.poprzyimkowość",
    "fon.wokaliczność",
    "skrot.kropka",
)
DIVIDER_COLUMN = "DIVIDER"
DIVIDER_VALUE = "<-- NORMALIZED | RAW -->"
DIVIDER_NORM_COLUMN = "DIVIDER_NORM"
DIVIDER_NORM_VALUE = "<-- NORMALIZED | SOURCE -->"
DIVIDER_RAW_COLUMN = "DIVIDER_RAW"
DIVIDER_RAW_VALUE = "<-- SOURCE | RAW -->"

# Tables that keep selected unnormalized columns between DIVIDER_NORM
# and DIVIDER_RAW (after optional RAW rewriting, e.g. flattening).
TABLE_SOURCE_COLUMNS: dict[tuple[str, str], tuple[str, ...]] = {
    ("kaikki_enwiktionary", "records.tsv"): ("senses.tags",),
}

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

# Atomic NKJP/SGJP feature token -> (slot index in 0..16, Polish label).
# Slots match NORMALIZED_COLUMNS[4:], grouped by prefix.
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
    "cond": (3, "przypuszczający"),
    "imperf": (4, "niedokonany"),
    "perf": (4, "dokonany"),
    "aff": (5, "twierdząca"),
    "neg": (5, "przecząca"),
    "agl": (6, "z końcówką ruchomą"),
    "nagl": (6, "bez końcówki ruchomej"),
    "trans": (7, "przechodni"),
    "intrans": (7, "nieprzechodni"),
    "pri": (8, "pierwsza"),
    "sec": (8, "druga"),
    "ter": (8, "trzecia"),
    "pos": (9, "równy"),
    "com": (9, "wyższy"),
    "sup": (9, "najwyższy"),
    "pt": (10, "plurale tantum"),
    "col": (11, "zbiorowy"),
    "ncol": (11, "niezbiorowy"),
    "rec": (12, "rządzący"),
    "congr": (12, "uzgadniający"),
    "akc": (13, "akcentowana"),
    "nakc": (13, "nieakcentowana"),
    "praep": (14, "poprzyimkowa"),
    "npraep": (14, "niepoprzyimkowa"),
    "wok": (15, "wokaliczna"),
    "nwok": (15, "niewokaliczna"),
    "pun": (16, "z kropką"),
    "npun": (16, "bez kropki"),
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
    "DIVIDER_NORM_COLUMN",
    "DIVIDER_NORM_VALUE",
    "DIVIDER_RAW_COLUMN",
    "DIVIDER_RAW_VALUE",
    "DIVIDER_VALUE",
    "DROPPED_TABLE_COLUMNS",
    "NORMALIZED_COLUMNS",
    "POS_LABELS",
    "TABLE_DIVIDERS",
    "TABLE_SOURCE_COLUMNS",
]
