"""Shared constants for the test suite (REF-396)."""

from pathlib import Path
from typing import Any

from hypothesis import strategies as st

from polmorfex.pipeline.item_deferral import BrokenItem, ItemDeferralSpec
from polmorfex.source_modules.ccpl.table import TOKEN_ROWS

# ``st.text()`` excludes surrogate code points, so every sample always
# survives JSON round-trips in the tests using it.
TEXT = st.text()


NKJP_COLUMNS = ["cposes", "lemmas", "nps", "poses", "tags", "tokens"]


SGJP_COLUMNS = (
    "form",
    "lemma",
    "tag",
    "name_category",
    "qualifier",
    "dataset",
)


DC = "{https://globalwordnet.github.io/schemas/dc/}"


ENTRY: dict[str, Any] = {
    "tag": "LexicalEntry",
    "attributes": {"id": "e-1"},
    "text": "\n",
    "children": [
        {"tag": "Lemma", "attributes": {"writtenForm": "kot"}, "tail": "\n"},
        {
            "tag": "Sense",
            "attributes": {"id": "s-1", "synset": "y-1"},
            "children": [
                {
                    "tag": "SenseRelation",
                    "attributes": {
                        "target": "s-2",
                        "relType": "diminutive",
                        f"{DC}type": "derivation",
                    },
                },
                {"tag": "Example", "text": "Kot śpi."},
            ],
        },
        {"tag": "Sense", "attributes": {"id": "s-3", "synset": "y-2"}},
    ],
}


SYNSET: dict[str, Any] = {
    "tag": "Synset",
    "attributes": {"id": "y-1", "ili": "i1", "partOfSpeech": "n"},
    "children": [
        {"tag": "Definition", "text": "zwierzę. "},
        {
            "tag": "SynsetRelation",
            "attributes": {"target": "y-2", "relType": "hypernym"},
        },
    ],
}


FULL_TOKEN = {
    "tag": "tok",
    "text": "\n ",
    "tail": "\n",
    "children": [
        {"tag": "orth", "text": "Ala", "tail": "\n "},
        {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "tail": "\n",
            "children": [
                {"tag": "base", "text": "Ala"},
                {"tag": "ctag", "text": "subst:sg:nom:f"},
            ],
        },
        {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "children": [
                {"tag": "base", "text": "ala"},
                {"tag": "ctag", "text": "xxx"},
            ],
        },
        {"tag": "ann", "attributes": {"chan": "chan_one"}, "text": "1"},
        {
            "tag": "ann",
            "attributes": {"chan": "chan_two", "head": "1"},
            "text": "2",
            "tail": "\n",
        },
    ],
}


SENTENCE = "Kot, @Konto Foo-bar."


REPO_ROOT = Path(__file__).resolve().parents[2]


SOURCES_DIR = REPO_ROOT / "data" / "sources"


TWO = 2


# (word, parent node) in node order; the node id is the list index.
NODES = (
    ("dom", ""),
    ("Domek", "0"),
    ("podomek", "1"),
    ("niedomek", "1"),
    ("domisko", "0"),
    ("dam", "0"),
    ("domik", "0"),
    ("arcydom", "0"),
    ("perdom", "0"),
    ("domyszcze", "0"),
    ("domasa", "0"),
)


EXPECTED_SAMPLE_ROWS = 1


USAGE_ERROR = 2


PRAET = "praet:sg:f:perf"


AGLT = "aglt:sg:pri:imperf:nwok"


Token = tuple[str, str, str]


JSON_COLUMNS = {*TOKEN_ROWS.columns, *TOKEN_ROWS.positions}


UNCHANGED: list[tuple[str, list[Token], set[int]]] = [
    (
        "the number of the verb and the agglutinant differ",
        [("kupili", "kupić", "praet:pl:m1:perf"), ("m", "być", AGLT)],
        {0},
    ),
    (
        "a space follows the verb",
        [("kupiła", "kupić", PRAET), ("m", "być", AGLT)],
        set(),
    ),
    (
        "by is a complementizer",
        [("kupiła", "kupić", PRAET), ("by", "by", "comp")],
        {0},
    ),
    (
        "winien is not a praet",
        [("winien", "winien", "winien:sg:m1:imperf"), ("em", "być", AGLT)],
        {0},
    ),
    (
        "the tag of the verb is bare",
        [("kupiła", "kupić", "praet"), ("m", "być", AGLT)],
        {0},
    ),
    (
        "the agglutinant is not być",
        [("kupiła", "kupić", PRAET), ("m", "mieć", AGLT)],
        {0},
    ),
    (
        "the form of the agglutinant does not fit its tag",
        [
            ("kupiła", "kupić", PRAET),
            ("ś", "być", "aglt:sg:pri:imperf:nwok"),
        ],
        {0},
    ),
    (
        "the form is not an agglutinant",
        [("kupiła", "kupić", PRAET), ("x", "być", AGLT)],
        {0},
    ),
    (
        "the second token is not an agglutinant",
        [("kupiła", "kupić", PRAET), ("dom", "dom", "subst:sg:nom:m3")],
        {0},
    ),
    (
        "the particle is followed by an agglutinant that disagrees",
        [
            ("chciał", "chcieć", "praet:sg:m1:imperf"),
            ("by", "by", "qub"),
            ("śmy", "być", "aglt:pl:pri:imperf:nwok"),
        ],
        {0, 1},
    ),
    (
        "the verb is the last token",
        [("m", "być", AGLT), ("kupiła", "kupić", PRAET)],
        {1},
    ),
]


DEFINED = [{"fields": [{"label": "Definicja", "text": "d", "html": ""}]}]


STRINGS = (
    "",
    "plain",
    'quote"inside',
    "back\\slash",
    "tab\tseparated",
    "line\nbreak",
    "carriage\rreturn",
    "\x00\x01\x1f",
    "zażółć gęślą jaźń",
    "emoji 😀🚀",
    'mixed "quote\\and\tcontrol\x01end',
)


CASES = [
    ("Dom", "dom"),
    ("  dom  ", "dom"),
    ("do\u00admu", "domu"),
    ("do\u200bmu", "domu"),
    ("do\tmu", "do mu"),
    ("do\nmu", "do mu"),
    ("dom?", "dom"),
    ("dom{{ref}}", "dom"),
    ("i/lub", "i/lub"),
    ("lub/", "lub"),
    ("c+a", "c+a"),
    ("a|b", "a|b"),
    ("", ""),
    ("   ", ""),
    ("123", ""),
    ("-", ""),
    ("ó", "ó"),
    ("o\u0301", "ó"),
    ("O\u0301", "ó"),
    ("İ", "i\u0307"),
]


# Item-deferral spec for the ``wiktionary_prefixes`` source: broken
# values listed here leave their cells and are deferred as records.
WIKTIONARY_PREFIX_ITEM_SPEC = ItemDeferralSpec(
    key_column="prefix",
    items=(
        BrokenItem("mega", "meaning_pl", "106", "lost_exponent"),
        BrokenItem("heksa", "examples", "heksamtr", "misspelled_example"),
        BrokenItem("homo", "etymology_pl", "a; b", "merged_etymologies"),
    ),
    separators={"meaning_pl": "; ", "examples": ","},
)
