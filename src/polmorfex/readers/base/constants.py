"""Constants shared by the reader base helpers and readers."""

import re

from polmorfex.core.constants import MORFEUSZ_COLUMNS

MIN_PARALLEL_BYTES = 4 * 1024 * 1024
# Column indices of the Morfeusz rows, derived from the canonical
# schema so the row order is defined in a single place.
TAB_TAG_COL = MORFEUSZ_COLUMNS.index("tag")
TAB_SEMANTIC_COL = MORFEUSZ_COLUMNS.index("name_category")
TAB_QUALIFIER_COL = MORFEUSZ_COLUMNS.index("qualifier")
# Value of the Morfeusz ``name_category`` column that marks a common
# noun name; the lexical readers and the base tab helper agree on it.
COMMON_NAME = "nazwa_pospolita"
GER_TAG_MIN_PARTS = 3
PARTICIPLE_TAG_MIN_PARTS = 4
PARTICIPLE_GERUND_POS = frozenset({"ger", "pact", "pacta", "ppas"})
NOMINAL_MODIFIER_POS = frozenset({"adj", "adja", "subst", "adv"})
ARCHAIC_QUALIFIERS = frozenset({"daw.", "przest.", "arch.", "niezal."})
DIALECT_QUALIFIERS = frozenset({"gwar.", "indyw.", "reg."})
RARE_QUALIFIERS = frozenset({"rzad.", "hist."})
COARSE_NOUN_POS = frozenset({"subst", "depr"})
COARSE_ADJ_POS = frozenset({"adj", "adja", "adjp", "adjc"})
COARSE_VERB_POS = frozenset(
    {
        "bedzie",
        "cond",
        "fin",
        "ger",
        "imps",
        "impt",
        "inf",
        "pact",
        "pant",
        "pcon",
        "ppas",
        "praet",
        "winien",
    }
)

# Links, mentions and censored words are not running text.
NOT_TEXT = re.compile(r"https?://\S+|www\.\S+|@\w+|\S*\w\*\w\S*")
TOKEN = re.compile(r"\w+(?:[-'\u2019]\w+)*")
