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
    "kaikki_enwiktionary": frozenset({"records.tsv"}),
    "kaikki_plwiktionary": frozenset({"records.tsv"}),
    "nkjp1m": frozenset({"records.tsv"}),
    "obserwatorium_uw": frozenset({"records.tsv"}),
    "plwordnet": frozenset({"lexical_entries.tsv"}),
    "polimorf": frozenset({"records.tsv"}),
    "sgjp": frozenset({"records.tsv"}),
}

# Columns excluded when copying selected Stage 00b TSV tables to 00c.
DROPPED_TABLE_COLUMNS: dict[tuple[str, str], frozenset[str]] = {
    ("ccpl", "records.tsv"): frozenset({"dataset", "ns"}),
    ("kaikki_plwiktionary", "records.tsv"): frozenset({"senses.glosses"}),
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
    "odm.żywotność",
    "odm.osobowość",
    "czas.tryb",
    "czas.aspekt",
    "czas.zaprzeczenie",
    "czas.aglutynacyjność",
    "czas.przechodniość",
    "czas_zaim.osoba",
    "przym_przysl.stopień",
    "rzecz.plurale_tantum",
    "rzecz.singulare_tantum",
    "rzecz_licz.zbiorowość",
    "licz.składnia",
    "zaim.akcent",
    "zaim.poprzyimkowość",
    "fon.wokaliczność",
    "skrot.kropka",
    "slowotw.typ",
    "segmentation",
)
DIVIDER_COLUMN = "DIVIDER"
DIVIDER_VALUE = "<-- NORMALIZED | RAW -->"

# Normalized columns for dedicated Stage 00c ``affixes.tsv`` tables.
# Empty normalized columns are pruned per table, matching records.tsv.
AFFIX_NORMALIZED_COLUMNS: tuple[str, ...] = (
    "form",
    "affix",
    "affix_type",
    "target_pos",
    *NORMALIZED_COLUMNS[3:-1],
)
AFFIX_TYPE_LABELS: dict[str, str] = {
    "prefix": "prefiks",
    "suffix": "sufiks",
}

# Normalized columns for dedicated Stage 00c ``relations.tsv`` tables.
# Empty normalized columns are pruned per source, matching records.tsv.
RELATION_NORMALIZED_COLUMNS: tuple[str, ...] = (
    "source",
    "target",
    "relation_type",
    "source_pos",
    "target_pos",
    "affix",
)

# Relation code -> canonical Polish label for ``relation_type``.
# Direction of ``source -> target`` per type:
# - derivation: base -> derivative (polish_wfn)
# - derivation_prefix: base -> derivative (morphynet)
# - derivation_suffix: base -> derivative (morphynet)
# - etymology: headword -> word/affix from etymology section
#   (kaikki_plwiktionary; keep direction because entries include loose
#   references like ``pątnik -> droga`` and affixes like ``-och``)
# - related: headword -> related word (kaikki_plwiktionary)
# - phrase: headword -> phrase/collocation (kaikki_plwiktionary)
# - example: affix -> example word (wiktionary_prefixes/suffixes)
# - reference: headword -> referenced headword (obserwatorium_uw)
# - redirect: headword/variant -> target headword (obserwatorium_uw)
# - variant: headword -> variant (obserwatorium_uw, kaikki_plwiktionary,
#   wiktionary_suffixes)
# - diminutive/augmentative/feminine/masculine/young: base -> derivative
#   (plwordnet reversed from 00b; kaikki_plwiktionary base -> deriv)
# - simple_aspect_pi/secondary_aspect_pi: perf -> imperf (plwordnet)
# - derivation_undirected: symmetric pair, canonical order
#   source <= target (plwordnet; direction unknown in the source)
# - pertainym: source -> target (plwordnet)
# - word_forming: base -> derivative (kaikki_plwiktionary)
RELATION_TYPE_LABELS: dict[str, str] = {
    "derivation": "derywacja",
    "derivation_undirected": "derywacja nieskierowana",
    "derivation_prefix": "derywacja prefiksalna",
    "derivation_suffix": "derywacja sufiksalna",
    "etymology": "etymologia",
    "etymology_der": "etymologia: derywat",
    "etymology_bor": "etymologia: zapożyczenie",
    "etymology_inh": "etymologia: wyraz rodzimy",
    "etymology_lbor": "etymologia: zapożyczenie książkowe",
    "etymology_ubor": "etymologia: zapożyczenie niezaadaptowane",
    "etymology_calque": "etymologia: kalka",
    "related": "pokrewne",
    "phrase": "fraza",
    "example": "przykład afiksu",
    "reference": "odsyłacz",
    "redirect": "przekierowanie",
    "variant": "wariant",
    "diminutive": "zdrobnienie",
    "augmentative": "zgrubienie",
    "feminine": "forma żeńska",
    "masculine": "forma męska",
    "young": "nazwa istoty młodej",
    "simple_aspect_pi": "para aspektowa prosta",
    "secondary_aspect_pi": "para aspektowa wtórna",
    "pertainym": "przymiotnik relacyjny",
    "word_forming": "słowotwórcze",
}
CANONICAL_RELATION_TYPES: frozenset[str] = frozenset(
    RELATION_TYPE_LABELS.values()
)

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
    "adjrel": "relacyjny",
    "adjqual": "jakościowy",
    "adjposs": "dzierżawczy",
    "numcard": "główny",
    "numord": "porządkowy",
    "partic": "imiesłów",
    "stem": "temat",
}

# NKJP/SGJP finite verb classes that carry indicative mood unless cond.
CLASS_MOOD_LABELS: dict[str, str] = {
    "cond": "przypuszczający",
    "impt": "rozkazujący",
    "fin": "oznajmujący",
    "praet": "oznajmujący",
    "imps": "oznajmujący",
    "bedzie": "oznajmujący",
    "winien": "oznajmujący",
}

# Atomic NKJP/SGJP feature token -> (slot index in 0..20, Polish label).
# Slots match NORMALIZED_COLUMNS[4:-1], grouped by prefix.
# Gender tokens are reduced separately in ``split_ctag_columns``.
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
    "cond": (5, "przypuszczający"),
    "imperf": (6, "niedokonany"),
    "perf": (6, "dokonany"),
    "aff": (7, "twierdząca"),
    "neg": (7, "przecząca"),
    "agl": (8, "z końcówką ruchomą"),
    "nagl": (8, "bez końcówki ruchomej"),
    "trans": (9, "przechodni"),
    "intrans": (9, "nieprzechodni"),
    "pri": (10, "pierwsza"),
    "sec": (10, "druga"),
    "ter": (10, "trzecia"),
    "pos": (11, "równy"),
    "com": (11, "wyższy"),
    "sup": (11, "najwyższy"),
    "pt": (12, "plurale tantum"),
    "st": (13, "singulare tantum"),
    "col": (14, "zbiorowy"),
    "ncol": (14, "niezbiorowy"),
    "rec": (15, "rządzący"),
    "congr": (15, "uzgadniający"),
    "akc": (16, "akcentowana"),
    "nakc": (16, "nieakcentowana"),
    "praep": (17, "poprzyimkowa"),
    "npraep": (17, "niepoprzyimkowa"),
    "wok": (18, "wokaliczna"),
    "nwok": (18, "niewokaliczna"),
    "pun": (19, "z kropką"),
    "npun": (19, "bez kropki"),
    "dim": (20, "zdrobnienie"),
    "aug": (20, "zgrubienie"),
    "var": (20, "wariant"),
    "dev": (20, "derywat odczasownikowy"),
    "onom": (20, "onomatopeja"),
    "backform": (20, "derywacja wsteczna"),
    "univ": (20, "uniwerbizacja"),
    "pleon": (20, "złożenie pleonastyczne"),
    "intnat": (20, "internacjonalizm"),
    "etym_unc": (20, "etymologia niepewna"),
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

# Feature column -> POS labels allowed to carry it (``records`` only).
# Verbal nouns (``rzeczownik odsłowny``) keep aspect and negation.
_VERB = POS_LABELS["verb"]
_VERBAL_NOUN = POS_LABELS["subst"]
POS_FEATURE_ALLOWED: dict[str, frozenset[str]] = {
    "czas.aspekt": frozenset({_VERB, _VERBAL_NOUN}),
    # Negated participles/adjectives (``nieładny``) are legitimate.
    "czas.zaprzeczenie": frozenset({_VERB, _VERBAL_NOUN, POS_LABELS["adj"]}),
    "czas.tryb": frozenset({_VERB}),
    "czas.aglutynacyjność": frozenset({_VERB}),
    "czas.przechodniość": frozenset({_VERB}),
}
# Feature column -> POS labels that must not carry it.
_NO_NOMINAL_POS: frozenset[str] = frozenset(
    POS_LABELS[key]
    for key in ("adv", "conj", "comp", "part", "interj", "prep")
)
POS_FEATURE_FORBIDDEN: dict[str, frozenset[str]] = {
    "odm.rodzaj": _NO_NOMINAL_POS,
    "odm.liczba": _NO_NOMINAL_POS,
}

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
    ("plwordnet", "lexical_entries.tsv"): ("written_form", "part_of_speech"),
    ("polimorf", "records.tsv"): ("form", "lexeme_row", "tag"),
    ("polish_wfn", "records.tsv"): ("word",),
    ("sgjp", "records.tsv"): ("form", "lexeme_row", "tag"),
    ("unisegments_metamorphosis", "records.tsv"): (
        "form",
        "lemma",
        "upos",
        "segmentation",
        "gender",
        "aspect",
        "case",
        "degree",
        "number",
    ),
    ("wiktionary_prefixes", "records.tsv"): ("prefix",),
    ("wiktionary_suffixes", "records.tsv"): ("suffix",),
    ("wiktionary_suffixes", "suffix_forms.tsv"): ("suffix", "meaning_en"),
}

__all__ = [
    "AFFIX_NORMALIZED_COLUMNS",
    "AFFIX_TYPE_LABELS",
    "CANONICAL_POS",
    "CANONICAL_RELATION_TYPES",
    "COPIED_SOURCES",
    "COPIED_SOURCE_TABLES",
    "DIVIDER_COLUMN",
    "DIVIDER_VALUE",
    "DROPPED_TABLE_COLUMNS",
    "NORMALIZED_COLUMNS",
    "POS_FEATURE_ALLOWED",
    "POS_FEATURE_FORBIDDEN",
    "POS_LABELS",
    "RELATION_NORMALIZED_COLUMNS",
    "RELATION_TYPE_LABELS",
    "TABLE_DIVIDERS",
]
