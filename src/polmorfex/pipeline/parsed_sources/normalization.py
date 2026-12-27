"""Normalization maps and row expanders for Stage 00c TSV tables."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.parsed_sources.constants import (
    AFFIX_TYPE_LABELS,
    CLASS_MOOD_LABELS,
    CTAG_FEATURE_SLOTS,
    NORMALIZED_COLUMNS,
    POS_LABELS,
    SUBTYPE_LABELS,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import Any

type NormalizedRow = tuple[str, str, str, str]
type RowNormalizer = Callable[[list[str]], list[NormalizedRow]]


@dataclass(frozen=True, slots=True)
class TableContext:
    """Source metadata passed when building a table normalizer."""

    src_root: Path
    source: str
    filename: str
    rel: str
    full_path: Path | None = None
    derived_row_families: dict[str, Any] | None = None
    exceptions_path: Path | None = None


@dataclass(frozen=True, slots=True)
class UdFeatures:
    """UD morphological columns extracted from a metamorphosis row."""

    gender: str = ""
    aspect: str = ""
    case: str = ""
    degree: str = ""
    number: str = ""


# NKJP / SGJP / Polimorf / CCPL tag prefix -> canonical coarse POS.
NKJP_POS_MAP: dict[str, str] = {
    "subst": "subst",
    "depr": "subst",
    "adj": "adj",
    "adja": "adj",
    "adjp": "adj",
    "adjc": "adj",
    "verb": "verb",
    "fin": "verb",
    "bedzie": "verb",
    "aglt": "verb",
    "praet": "verb",
    "cond": "verb",
    "impt": "verb",
    "imps": "verb",
    "inf": "verb",
    "pcon": "verb",
    "pant": "verb",
    "ger": "verb",
    "pact": "verb",
    "pacta": "verb",
    "ppas": "verb",
    "winien": "verb",
    "pred": "verb",
    "adv": "adv",
    "ppron12": "pron",
    "ppron3": "pron",
    "siebie": "pron",
    "num": "num",
    "numcol": "num",
    "numcomp": "num",
    "prep": "prep",
    "conj": "conj",
    "comp": "comp",
    "part": "part",
    "qub": "part",
    "interj": "interj",
    "brev": "brev",
    "frag": "frag",
    "burk": "frag",
    "dig": "dig",
    "romandig": "dig",
    "sym": "sym",
    "interp": "interp",
    "xxx": "x",
    "xxs": "x",
    "ign": "x",
}

# Known corrupted tags in CCPL (6 rows total across 4 unique strings).
# Routed to deferred/raw/ccpl/records.tsv instead of guessing fixes.
CCPL_CORRUPTED_TAGS: frozenset[str] = frozenset(
    {
        "subst:sg:nom:N",
        "ger:sg:nom:n:per:aff",
        "prep:co",
        "pact:sg:nom:impe",
    }
)


class DeferRowError(Exception):
    """Signal that a raw row is corrupted and belongs in deferred."""

    def __init__(self, reason: str, columns: str) -> None:
        """Store deferred reason and offending raw column name(s)."""
        super().__init__(reason)
        self.reason = reason
        self.columns = columns


UD_POS_MAP: dict[str, str] = {
    "NOUN": "subst",
    "PROPN": "subst",
    "ADJ": "adj",
    "VERB": "verb",
    "ADV": "adv",
    "PRON": "pron",
    "NUM": "num",
    "ADP": "prep",
    "CCONJ": "conj",
    "SCONJ": "comp",
    "PART": "part",
    "INTJ": "interj",
    "PUNCT": "interp",
    "SYM": "sym",
    "X": "x",
}

UD_NUMBER_MAP: dict[str, str] = {"Sing": "sg", "Plur": "pl"}
UD_CASE_MAP: dict[str, str] = {
    "Nom": "nom",
    "Gen": "gen",
    "Dat": "dat",
    "Acc": "acc",
    "Ins": "inst",
    "Loc": "loc",
    "Voc": "voc",
}
UD_GENDER_MAP: dict[str, str] = {
    "Masc.Hum": "m1",
    "Masc.Anim": "m2",
    "Masc.Inan": "m3",
    "Fem": "f",
    "Neut": "n",
}
UD_DEGREE_MAP: dict[str, str] = {"Pos": "pos", "Cmp": "com", "Sup": "sup"}
UD_ASPECT_MAP: dict[str, str] = {"Imp": "imperf", "Perf": "perf"}

PLWORDNET_POS_MAP: dict[str, str] = {
    "n": "subst",
    "a": "adj",
    "v": "verb",
    "r": "adv",
}

MORPHYNET_POS_MAP: dict[str, str] = {
    "N": "subst",
    "J": "adj",
    "V": "verb",
    "R": "adv",
    "U": "",
}

ENWIKT_POS_MAP: dict[str, str] = {
    "noun": "subst",
    "name": "subst",
    "adj": "adj",
    "verb": "verb",
    "adv": "adv",
    "pron": "pron",
    "det": "pron",
    "num": "num",
    "prep": "prep",
    "conj": "conj",
    "particle": "part",
    "intj": "interj",
    "prefix": "affix",
    "suffix": "affix",
    "phrase": "phrase",
    "proverb": "phrase",
}

# head_templates.args.1 in kaikki_enwiktionary/records.tsv.
# "pl" is language code and "-" means not-comparable; both ignored.
ENWIKT_HEAD_ARG_MAP: dict[str, tuple[str, str]] = {
    "m-in": ("subst", "subst:m3"),
    "m-anml": ("subst", "subst:m2"),
    "m-pr": ("subst", "subst:m1"),
    "f": ("subst", "subst:f"),
    "f-pr": ("subst", "subst:f"),
    "n": ("subst", "subst:n"),
    "nv-p": ("subst", "subst:pl:nvir"),
    "m-anml-p": ("subst", "subst:pl:m2"),
    "m-in,n": ("subst", "subst:m3.n"),
    "impf": ("verb", "verb:imperf"),
    "pf": ("verb", "verb:perf"),
    "pass": ("verb", "ppas"),
}

PLWIKT_POS_TITLE_MAP: dict[str, tuple[str, str]] = {
    "rzeczownik": ("subst", "subst"),
    "nazwa własna": ("subst", "subst"),
    "rzeczownikowa": ("subst", "subst"),
    "rzeczownik odczasownikowy": ("verb", "ger"),
    "przymiotnik": ("adj", "adj"),
    "przymiotnikowa": ("adj", "adj"),
    "imiesłów": ("verb", "verb"),
    "zaimek pytajny": ("pron", "pron"),
    "skrótowiec": ("brev", "brev"),
    "skrót": ("brev", "brev"),
    "przyrostek": ("affix", "affix"),
    "słowotwórczy": ("affix", "affix"),
    "związek frazeologiczny": ("phrase", "phrase"),
}

PLWIKT_RELATED_POS_MAP: dict[str, str] = {
    "noun": "subst",
    "adjective": "adj",
    "verb": "verb",
    "adverb": "adv",
    "interjection": "interj",
    "numeral": "num",
    "particle": "part",
    "pronoun": "pron",
    "prefix": "affix",
    "suffix": "affix",
    "prepositional": "prep",
    "abbreviation": "brev",
    "participle": "verb",
}

CASE_ORDER: tuple[str, ...] = (
    "nom",
    "gen",
    "dat",
    "acc",
    "inst",
    "loc",
    "voc",
)
NUMBER_ORDER: tuple[str, ...] = ("sg", "pl")
GENDER_ORDER: tuple[str, ...] = (
    "m1",
    "m2",
    "m3",
    "m",
    "ma",
    "mnv",
    "f",
    "n",
    "vir",
    "nvir",
)
_GENDER_TOKENS: frozenset[str] = frozenset(GENDER_ORDER)
_LEXICAL_GENDER_HEADS: frozenset[str] = frozenset({"subst", "depr", "ger"})
_NVIR_SET: frozenset[str] = frozenset({"m2", "m3", "f", "n"})
_MASC_ALL_SET: frozenset[str] = frozenset({"m1", "m2", "m3"})
_MASC_ANIM_SET: frozenset[str] = frozenset({"m1", "m2"})
_MASC_NVIR_SET: frozenset[str] = frozenset({"m2", "m3"})
_GENDER_TRIPLE_MAP: dict[str, tuple[str, str, str]] = {
    "m1": ("męski", "żywotny", "osobowy"),
    "m2": ("męski", "żywotny", "nieosobowy"),
    "m3": ("męski", "nieżywotny", ""),
    "m": ("męski", "", ""),
    "ma": ("męski", "żywotny", ""),
    "mnv": ("męski", "", "nieosobowy"),
    "f": ("żeński", "", ""),
    "n": ("nijaki", "", ""),
    "vir": ("męskoosobowy", "", ""),
    "nvir": ("niemęskoosobowy", "", ""),
}
PERSON_ORDER: tuple[str, ...] = ("pri", "sec", "ter")

TAG_CASE_MAP: dict[str, str] = {
    "nominative": "nom",
    "genitive": "gen",
    "dative": "dat",
    "accusative": "acc",
    "instrumental": "inst",
    "locative": "loc",
    "vocative": "voc",
}
TAG_NUMBER_MAP: dict[str, str] = {"singular": "sg", "plural": "pl"}
TAG_PERSON_MAP: dict[str, str] = {
    "first-person": "pri",
    "second-person": "sec",
    "third-person": "ter",
}
TAG_DEGREE_MAP: dict[str, str] = {"comparative": "com", "superlative": "sup"}

# Slot-specific tags stripped before expanding PARADIGM_FORMS so base
# gender/number/case never leak into generated paradigm rows.
_PARADIGM_STRIP_TAGS: frozenset[str] = frozenset(
    {
        "animate",
        "feminine",
        "inanimate",
        "masculine",
        "neuter",
        "nonvirile",
        "personal",
        "plural",
        "singular",
        "virile",
        *TAG_CASE_MAP,
    }
)
PARADIGM_FORMS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ego", ("genitive", "masculine", "singular")),
    ("ej", ("feminine", "genitive", "singular")),
    ("ego", ("genitive", "neuter", "singular")),
    ("ych", ("genitive", "plural", "virile")),
    ("emu", ("dative", "masculine", "singular")),
    ("ej", ("dative", "feminine", "singular")),
    ("emu", ("dative", "neuter", "singular")),
    ("ym", ("dative", "plural", "virile")),
    ("ego", ("accusative", "animate", "masculine", "singular")),
    ("y", ("accusative", "inanimate", "masculine", "singular")),
    ("ą", ("accusative", "feminine", "singular")),
    ("e", ("accusative", "neuter", "singular")),
    ("ych", ("accusative", "plural", "virile")),
    ("ym", ("instrumental", "masculine", "singular")),
    ("ą", ("feminine", "instrumental", "singular")),
    ("ym", ("instrumental", "neuter", "singular")),
    ("ymi", ("instrumental", "plural", "virile")),
    ("ym", ("locative", "masculine", "singular")),
    ("ej", ("feminine", "locative", "singular")),
    ("ym", ("locative", "neuter", "singular")),
    ("ych", ("locative", "plural", "virile")),
)

# Standard suffix_forms meaning_en pattern and POS mapping.
# Maps suffix form POS to canonical word class (subst/adj/verb).
SUFFIX_FORM_RE = re.compile(r"^(noun|adjective|verb) form of -(\S+)$")
SUFFIX_INFL_RE = re.compile(r"(?:\([^)]*\)\s*)?infl of -(\S+)\s+(.+)$")
SUFFIX_VARIANT_RE = re.compile(
    r"\b(?:alternative|alt)\s+form\s+of\s+-([^\s,;()\"“”]+)",
    re.IGNORECASE,
)
SUFFIX_FORMS_POS_MAP: dict[str, str] = {
    "noun": "subst",
    "adjective": "adj",
    "verb": "verb",
}
_SUFFIX_INFL_CASE_MAP: dict[str, str] = {
    "nom": "nom",
    "gen": "gen",
    "dat": "dat",
    "acc": "acc",
    "ins": "inst",
    "inst": "inst",
    "loc": "loc",
    "voc": "voc",
}
_SUFFIX_INFL_NUM_MAP: dict[str, str] = {"s": "sg", "p": "pl"}
_SUFFIX_INFL_GEN_MAP: dict[str, str] = {"an": "ma", "inan": "m3"}
_SUFFIX_DESC_PATTERNS: tuple[tuple[str, str, str], ...] = (
    (
        (
            "personal, animate, and inanimate masculine genitive singular "
            "adjectives"
        ),
        "adj",
        "adj:sg:gen:m1.m2.m3",
    ),
    (
        "personal masculine genitive singular adjectives",
        "adj",
        "adj:sg:gen:m1",
    ),
    ("neuter genitive singular adjectives", "adj", "adj:sg:gen:n"),
    (
        "personal and animate masculine accusative singular adjectives",
        "adj",
        "adj:sg:acc:m1.m2",
    ),
    (
        "feminine accusative singular long form of adjectives",
        "adj",
        "adj:sg:acc:f",
    ),
    (
        "feminine instrumental singular long form of adjectives",
        "adj",
        "adj:sg:inst:f",
    ),
)
_SUFFIX_TARGET_POS_RE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:nouns?|surnames?|gerunds?|diminutives?)\b"), "subst"),
    (re.compile(r"\b(?:adjectives?|participles?)\b"), "adj"),
    (re.compile(r"\bverbs?\b"), "verb"),
    (re.compile(r"\badverbs?\b"), "adv"),
)
PLWIKT_GERUND_CATEGORY = "Język polski - rzeczowniki odczasownikowe"
ENWIKT_PLURALIA_TANTUM_CATEGORY = "Polish pluralia tantum"
ENWIKT_SINGULARIA_TANTUM_CATEGORY = "Polish singularia tantum"
_ENWIKT_CATEGORY_TO_SLOWOTW: dict[str, str] = {
    "Polish back-formations": "backform",
    "Polish deverbals": "dev",
    "Polish onomatopoeias": "onom",
    "Polish pleonastic compounds": "pleon",
    "Polish univerbations": "univ",
}
_ENWIKT_TEMPLATE_TO_SLOWOTW: dict[str, str] = {
    "deverbal": "dev",
    "onom": "onom",
    "univerbation": "univ",
    "intnat": "intnat",
    "unc": "etym_unc",
}
_ENWIKT_DIMINUTIVE_PREFIX = "Polish diminutives of "
_ENWIKT_PREFIXED_CAT = "Polish terms prefixed with "
_ENWIKT_SUFFIXED_CAT = "Polish terms suffixed with "


def unquote_json_str(value: str) -> str:
    """Decode a JSON-quoted string cell; pass plain cells unchanged."""
    if value.startswith('"'):
        return str(json.loads(value))
    return value


_FEATURE_SLOT_COUNT = len(NORMALIZED_COLUMNS) - 5
_NUMBER_SLOT = NORMALIZED_COLUMNS.index("odm.liczba") - 4
_GENDER_SLOT = NORMALIZED_COLUMNS.index("odm.rodzaj") - 4
_PERSONALITY_SLOT = NORMALIZED_COLUMNS.index("odm.osobowość") - 4
_MOOD_SLOT = NORMALIZED_COLUMNS.index("czas.tryb") - 4
_EMPTY_FEATURES: tuple[str, ...] = ("",) * (_FEATURE_SLOT_COUNT + 1)

# Grammatical tags in kaikki_enwiktionary/records.tsv senses.tags that
# belong in NORMALIZED rather than SOURCE.
_ENWIKT_RECORD_GRAMMATICAL_TAGS: frozenset[str] = frozenset(
    {
        "adjectival",
        "animal-not-person",
        "feminine",
        "intransitive",
        "masculine",
        "morpheme",
        "nonvirile",
        "participle",
        "passive",
        "person",
        "plural",
        "transitive",
    }
)


def _reduce_plural_agreement_genders(
    remaining: set[str],
    add: Callable[[tuple[str, str, str]], None],
) -> None:
    if remaining >= _NVIR_SET:
        remaining -= _NVIR_SET
        add(("niemęskoosobowy", "", ""))
    for tok, triple in (
        ("m1", ("męskoosobowy", "", "")),
        ("vir", ("męskoosobowy", "", "")),
        ("nvir", ("niemęskoosobowy", "", "")),
    ):
        if tok in remaining:
            remaining.discard(tok)
            add(triple)


def _reduce_genders(
    gender_tokens: frozenset[str],
    *,
    num: str,
    is_plural_agreement: bool,
) -> tuple[tuple[str, str, str], ...]:
    """Reduce raw gender tokens to canonical 3-column triples."""
    if not gender_tokens:
        return (("", "", ""),)
    remaining = set(gender_tokens)
    out: list[tuple[str, str, str]] = []

    def _add(triple: tuple[str, str, str]) -> None:
        if triple not in out:
            out.append(triple)

    if is_plural_agreement:
        _reduce_plural_agreement_genders(remaining, _add)
    if num == "mnoga" and remaining >= _NVIR_SET and "m1" not in remaining:
        remaining -= _NVIR_SET
        _add(("niemęskoosobowy", "", ""))
    for group, triple in (
        (_MASC_ALL_SET, ("męski", "", "")),
        (_MASC_ANIM_SET, ("męski", "żywotny", "")),
        (_MASC_NVIR_SET, ("męski", "", "nieosobowy")),
    ):
        if remaining >= group:
            remaining -= group
            _add(triple)
            break
    for tok in GENDER_ORDER:
        if tok in remaining:
            _add(_GENDER_TRIPLE_MAP[tok])
    return tuple(out)


def _parse_ctag_parts(
    ctag: str,
) -> tuple[str, str, list[list[str]], frozenset[str]]:
    parts = ctag.split(":")
    raw_head = parts[0]
    head_tokens = raw_head.split(".")
    if all(
        tok in CTAG_FEATURE_SLOTS or tok in _GENDER_TOKENS
        for tok in head_tokens
    ):
        head, subtype, class_mood, feat_parts = "", "", "", parts
    else:
        head = raw_head
        subtype = SUBTYPE_LABELS.get(head, "")
        class_mood = CLASS_MOOD_LABELS.get(head, "")
        feat_parts = parts[1:]
    slots: list[list[str]] = [[] for _ in range(_FEATURE_SLOT_COUNT)]
    gender_tokens: set[str] = set()
    for part in feat_parts:
        for tok in part.split("."):
            if not tok:
                continue
            if tok in _GENDER_TOKENS:
                gender_tokens.add(tok)
                continue
            mapping = CTAG_FEATURE_SLOTS.get(tok)
            if mapping is None:
                msg = f"Unknown NKJP/SGJP feature token: {tok!r} in {ctag!r}"
                raise ValueError(msg)
            slot_idx, label = mapping
            if label not in slots[slot_idx]:
                slots[slot_idx].append(label)
    if class_mood and not slots[_MOOD_SLOT]:
        slots[_MOOD_SLOT].append(class_mood)
    return head, subtype, slots, frozenset(gender_tokens)


@lru_cache(maxsize=4096)
def split_ctag_columns(ctag: str) -> tuple[str, ...]:
    """Expand an NKJP/SGJP ``ctag`` into atomic 1NF tab-joined rows."""
    if not ctag:
        return ("\t".join(_EMPTY_FEATURES),)
    head, subtype, slots, gender_set = _parse_ctag_parts(ctag)
    numbers = tuple(slots[_NUMBER_SLOT]) if slots[_NUMBER_SLOT] else ("",)
    before_g = tuple(tuple(s) if s else ("",) for s in slots[1:_GENDER_SLOT])
    after_g = tuple(
        tuple(s) if s else ("",) for s in slots[_PERSONALITY_SLOT + 1 :]
    )
    is_lex_head = head in _LEXICAL_GENDER_HEADS
    before_combos = tuple(product(*before_g))
    after_combos = tuple(product(*after_g))
    rows: list[str] = []
    for num in numbers:
        triples = _reduce_genders(
            gender_set,
            num=num,
            is_plural_agreement=(num == "mnoga" and not is_lex_head),
        )
        rows.extend(
            "\t".join(
                (
                    subtype,
                    num,
                    *before_vals,
                    g_kind,
                    g_anim,
                    g_pers,
                    *after_vals,
                )
            )
            for before_vals in before_combos
            for g_kind, g_anim, g_pers in triples
            for after_vals in after_combos
        )
    return tuple(rows)


def _pos_label(code: str) -> str:
    """Map internal coarse POS code to Polish full label or ``''``."""
    return POS_LABELS.get(code, "")


def normalize_nkjp_ctag(raw: str) -> tuple[str, str]:
    """Normalize an NKJP/SGJP tag into ``(pos, ctag)``."""
    if not raw:
        return "", ""
    parts = raw.split(":")
    head = parts[0]
    if head not in NKJP_POS_MAP:
        msg = f"Unknown NKJP/SGJP tag class: {head!r} in {raw!r}"
        raise ValueError(msg)
    pos = _pos_label(NKJP_POS_MAP[head])
    if head == "qub":
        parts[0] = "part"
    elif head == "burk":
        parts[0] = "frag"
    elif head == "numcol":
        parts[0] = "num"
        if "col" not in parts[1:]:
            parts.append("col")
    return pos, ":".join(parts)


def normalize_ccpl_ctag(raw: str) -> tuple[str, str]:
    """Normalize a CCPL tag; defer the 4 known corrupted tags."""
    if raw in CCPL_CORRUPTED_TAGS:
        reason = "corrupted_ctag"
        raise DeferRowError(reason, "lex.ctag")
    return normalize_nkjp_ctag(raw)


def _extract_ordered(
    tags: set[str], mapping: dict[str, str], order: tuple[str, ...]
) -> str:
    found = {mapping[t] for t in tags if t in mapping}
    return ".".join(tok for tok in order if tok in found)


def _extract_masc_genders(tags: set[str]) -> set[str]:
    has_anim = "animate" in tags
    has_inan = "inanimate" in tags
    has_pers = "personal" in tags or "person" in tags or "virile" in tags
    has_anml = "animal-not-person" in tags
    if has_anim and has_inan:
        return {"m"}
    if has_pers or has_anml:
        out: set[str] = set()
        if has_pers:
            out.add("m1")
        if has_anml:
            out.add("m2")
        return out
    if has_anim:
        return {"ma"}
    if has_inan:
        return {"m3"}
    return {"mnv"} if "nonvirile" in tags else {"m"}


def _extract_genders(
    tags: set[str], *, plwikt_form_table: bool = False
) -> str:
    has_masc = "masculine" in tags
    has_nvir = "nonvirile" in tags
    has_pl = "plural" in tags
    has_fem_or_neut = bool({"feminine", "neuter"} & tags)
    genders: set[str] = set()
    if plwikt_form_table and has_pl and has_masc and has_nvir:
        genders.update(("vir", "nvir"))
    elif (
        plwikt_form_table
        and has_pl
        and has_masc
        and not (
            {
                "animate",
                "inanimate",
                "nonvirile",
                "virile",
                "personal",
                "person",
            }
            & tags
        )
    ):
        genders.add("vir")
    elif (
        plwikt_form_table
        and has_pl
        and has_nvir
        and not (has_masc or has_fem_or_neut)
    ):
        genders.add("nvir")
    elif has_masc:
        genders |= _extract_masc_genders(tags)
    else:
        if "virile" in tags:
            genders.add("vir")
        if has_nvir and not has_fem_or_neut:
            genders.add("nvir")
    if "feminine" in tags:
        genders.add("f")
    if "neuter" in tags:
        genders.add("n")
    return ".".join(g for g in GENDER_ORDER if g in genders)


def _join_ctag(cls: str, *slots: str) -> str:
    items = [cls, *(s for s in slots if s)]
    return ":".join(items)


def _ud_verb_ctag(form: str, gen: str, num: str, asp: str) -> str:
    if not gen and not num:
        if form.endswith("jąc"):
            return _join_ctag("pcon", asp)
        if form.endswith("ć"):
            return _join_ctag("inf", asp)
    if gen and num:
        return _join_ctag("praet", num, gen, asp)
    return _join_ctag("verb", num, gen, asp)


def normalize_ud_row(
    form: str,
    upos: str,
    feats: UdFeatures,
) -> tuple[str, str]:
    """Map a ``unisegments_metamorphosis`` UD row to ``(pos, ctag)``."""
    pos = UD_POS_MAP.get(upos, "")
    if not pos:
        msg = f"Unknown UD upos: {upos!r}"
        raise ValueError(msg)
    num = UD_NUMBER_MAP.get(feats.number, "")
    cas = UD_CASE_MAP.get(feats.case, "")
    gen = UD_GENDER_MAP.get(feats.gender, "")
    deg = UD_DEGREE_MAP.get(feats.degree, "")
    asp = UD_ASPECT_MAP.get(feats.aspect, "")
    by_upos = {
        "NOUN": _join_ctag("subst", num, cas, gen),
        "PROPN": _join_ctag("subst", num, cas, gen),
        "ADJ": _join_ctag("adj", num, cas, gen, deg),
        "ADV": _join_ctag("adv", deg),
    }
    if upos in by_upos:
        return _pos_label(pos), by_upos[upos]
    if upos == "VERB":
        return _pos_label(pos), _ud_verb_ctag(form, gen, num, asp)
    return _pos_label(pos), pos


def _enwikt_participle_ctag(
    tags: set[str], num: str, cas: str, gen: str
) -> str:
    if "adverbial" in tags:
        return "pant" if "anterior" in tags else "pcon"
    if "passive" in tags:
        return _join_ctag("ppas", num, cas, gen)
    if "active" in tags:
        return _join_ctag("pact", num, cas, gen)
    return _join_ctag("verb", num, cas, gen)


def _enwikt_verb_ctag(
    tags: set[str],
    feats: tuple[str, str, str, str],
    lemma: str = "",
) -> str:
    num, cas, gen, per = feats
    if "participle" in tags:
        return _enwikt_participle_ctag(tags, num, cas, gen)
    asp = "imperf" if "imperfect" in tags else ""
    has_fut, has_pres = "future" in tags, "present" in tags
    if "conditional" in tags:
        res = (
            _join_ctag("imps", "cond")
            if "impersonal" in tags
            else _join_ctag("praet", num, gen, per, asp, "cond")
        )
    elif "imperative" in tags:
        res = _join_ctag("impt", num, per)
    elif "impersonal" in tags:
        res = "imps"
    elif "past" in tags:
        res = _join_ctag("praet", num, gen, per, asp)
    elif has_fut and lemma == "być":
        res = _join_ctag("bedzie", num, per, "imperf")
    elif has_fut or has_pres:
        f_asp = (
            "" if (has_fut and has_pres) else ("perf" if has_fut else "imperf")
        )
        res = _join_ctag("fin", num, per, f_asp)
    else:
        res = _join_ctag("verb", num, gen, per)
    return res


def _append_morph_tokens(ctag: str, extra: tuple[str, ...]) -> str:
    if not extra:
        return ctag
    return _join_ctag(ctag, *extra) if ctag else ":".join(extra)


def _enwikt_pos_tokens(pos: str, tokens: tuple[str, ...]) -> tuple[str, ...]:
    """Drop page-level tantum tokens from non-noun entries."""
    if pos == "subst":
        return tokens
    return tuple(tok for tok in tokens if tok not in {"pt", "st"})


def _extract_enwikt_morph_tokens(
    categories: list[str],
    templates: tuple[str, ...] | list[str] = (),
) -> tuple[str, ...]:
    """Extract deduplicated PT/ST and ``slowotw.typ`` tokens."""
    tokens: list[str] = []
    if ENWIKT_PLURALIA_TANTUM_CATEGORY in categories:
        tokens.append("pt")
    if ENWIKT_SINGULARIA_TANTUM_CATEGORY in categories:
        tokens.append("st")
    for cat in categories:
        tok = _ENWIKT_CATEGORY_TO_SLOWOTW.get(cat)
        if tok is None and cat.startswith(_ENWIKT_DIMINUTIVE_PREFIX):
            tok = "dim"
        if tok is not None and tok not in tokens:
            tokens.append(tok)
    for tmpl in templates:
        if not tmpl:
            continue
        tok = _ENWIKT_TEMPLATE_TO_SLOWOTW.get(tmpl)
        if tok is None:
            msg = f"Unknown enWiktionary etymology template: {tmpl!r}"
            raise ValueError(msg)
        if tok not in tokens:
            tokens.append(tok)
    return tuple(tokens)


def normalize_enwikt_tags(
    pos_raw: str,
    tags: list[str],
    *,
    head_args2_exc: str = "",
    lemma: str = "",
    extra_tokens: tuple[str, ...] = (),
) -> tuple[str, str]:
    """Map an enWiktionary ``(pos, tags)`` entry to ``(pos, ctag)``."""
    pos = ENWIKT_POS_MAP.get(pos_raw, "")
    if not pos:
        msg = f"Unknown enWiktionary pos: {pos_raw!r}"
        raise ValueError(msg)
    tset = set(tags)
    if "error-lua-exec" in tset:
        reason = "error_lua_exec"
        raise DeferRowError(reason, "senses.tags")
    num = _extract_ordered(tset, TAG_NUMBER_MAP, NUMBER_ORDER)
    cas = _extract_ordered(tset, TAG_CASE_MAP, CASE_ORDER)
    gen = _extract_genders(tset)
    per = _extract_ordered(tset, TAG_PERSON_MAP, PERSON_ORDER)
    deg = ""
    if "comparative" in tset or "comparative" in head_args2_exc:
        deg = "com"
    elif "superlative" in tset or "superlative" in head_args2_exc:
        deg = "sup"
    akc = "nakc" if "unstressed" in tset else ""
    subst_cls = "depr" if "derogatory" in tset else "subst"
    by_pos = {
        "subst": _join_ctag(subst_cls, num, cas, gen),
        "adj": _join_ctag("adj", num, cas, gen, deg),
        "adv": _join_ctag("adv", deg),
        "pron": _join_ctag("pron", num, cas, gen, per, akc),
        "num": _join_ctag("num", num, cas, gen),
    }
    ctag = (
        _enwikt_verb_ctag(tset, (num, cas, gen, per), lemma)
        if pos == "verb"
        else by_pos.get(pos, _join_ctag(pos, num, cas, gen))
    )
    return _pos_label(pos), _append_morph_tokens(
        ctag, _enwikt_pos_tokens(pos, extra_tokens)
    )


def normalize_enwikt_record_ctag(
    pos_raw: str,
    arg1: str,
    head_name_exc: str = "",
    sense_tags: tuple[str, ...] = (),
    *,
    extra_tokens: tuple[str, ...] = (),
) -> tuple[str, str]:
    """Map ``kaikki_enwiktionary/records.tsv`` to ``(pos, ctag)``."""
    pos = ENWIKT_POS_MAP.get(pos_raw, "")
    if not pos:
        msg = f"Unknown enWiktionary pos: {pos_raw!r}"
        raise ValueError(msg)
    trans = [
        tok
        for tag, tok in (
            ("transitive", "trans"),
            ("intransitive", "intrans"),
        )
        if tag in sense_tags
    ]
    base_ctag = ""
    if arg1 == "pass" and head_name_exc == "pl-participle":
        pos = "verb"
        base_ctag = "ppas"
    elif arg1 not in {"", "pl", "-"}:
        mapped = ENWIKT_HEAD_ARG_MAP.get(arg1)
        if mapped is not None:
            base_ctag = mapped[1]
    if trans:
        base_ctag = _join_ctag(base_ctag or pos, *trans)
    return _pos_label(pos), _append_morph_tokens(
        base_ctag, _enwikt_pos_tokens(pos, extra_tokens)
    )


_PLWIKT_ADJ_SUBTYPES: tuple[tuple[str, str], ...] = (
    ("relational", "adjrel"),
    ("qualitative", "adjqual"),
    ("possessive", "adjposs"),
)


def _plwikt_adj_cls(lset: set[str]) -> str:
    for tag, code in _PLWIKT_ADJ_SUBTYPES:
        if tag in lset:
            return code
    return "adj"


def normalize_plwikt_ctag(
    pos_title: str,
    lemma_tags: list[str],
    form_tags: list[str] | None = None,
    *,
    is_gerund: bool = False,
) -> tuple[str, str]:
    """Map a plWiktionary entry/form to ``(pos, ctag)``."""
    base = PLWIKT_POS_TITLE_MAP.get(pos_title)
    if base is None:
        msg = f"Unknown plWiktionary pos_title: {pos_title!r}"
        raise ValueError(msg)
    pos, cls = ("verb", "ger") if is_gerund else base
    lset = set(lemma_tags)
    fset = set(form_tags) if form_tags is not None else set()
    combined = lset | fset
    num = _extract_ordered(fset or lset, TAG_NUMBER_MAP, NUMBER_ORDER)
    cas = _extract_ordered(fset, TAG_CASE_MAP, CASE_ORDER)
    gen = _extract_genders(fset, plwikt_form_table=True) or _extract_genders(
        lset
    )
    deg = ""
    if "comparative" in combined:
        deg = "com"
    elif "superlative" in combined:
        deg = "sup"
    if cls == "subst":
        scls = "depr" if "depreciative" in fset else "subst"
        return _pos_label(pos), _join_ctag(scls, num, cas, gen)
    if cls == "adj":
        return _pos_label(pos), _join_ctag(
            _plwikt_adj_cls(lset), num, cas, gen, deg
        )
    if cls in {"ger", "verb"}:
        vcls = "ger" if (is_gerund or "gerund" in lset) else cls
        if vcls == "verb" and "participle" in lset:
            vcls = "partic"
        return _pos_label("verb"), _join_ctag(vcls, num, cas, gen)
    if cls == "affix" and "stem" in lset:
        return _pos_label(pos), _join_ctag("stem", num, cas, gen)
    return (
        _pos_label(pos),
        _join_ctag(cls, num, cas, gen) if (num or cas or gen) else "",
    )


def _plwikt_related_pos(tags: list[str]) -> str:
    """Return the coarse POS code of a ``related.tsv`` tag list."""
    for tag in tags:
        if tag in PLWIKT_RELATED_POS_MAP:
            return PLWIKT_RELATED_POS_MAP[tag]
    if "word-forming" in tags:
        return "affix"
    # Numeral tags carry no POS tag; ordinals are adjectives (SGJP).
    if "cardinal" in tags:
        return "num"
    return "adj" if "ordinal" in tags else ""


def normalize_plwikt_related(tags: list[str]) -> tuple[str, str]:
    """Map plWiktionary ``related.tsv`` tags to ``(pos, ctag)``."""
    tset = set(tags)
    pos = _plwikt_related_pos(tags)
    gen = _extract_genders(tset)
    num = _extract_ordered(tset, TAG_NUMBER_MAP, NUMBER_ORDER)
    asp = ""
    if "imperfective" in tset:
        asp = "imperf"
    elif "perfective" in tset:
        asp = "perf"
    pt = "pt" if "no-singulative" in tset else ""
    wf_tokens = [
        tok
        for tag, tok in (
            ("diminutive", "dim"),
            ("augmentative", "aug"),
            ("variant", "var"),
        )
        if tag in tset
    ]
    head = pos
    if "cardinal" in tset:
        head = "numcard"
    elif "ordinal" in tset:
        head = "numord"
    feats = [*(s for s in (num, gen, asp, pt) if s), *wf_tokens]
    if head and feats:
        ctag = _join_ctag(head, *feats)
    elif head in {"numcard", "numord"}:
        ctag = head
    else:
        ctag = ":".join(feats)
    return _pos_label(pos), ctag


def parse_enwikt_affix_category(category: str) -> str | None:
    """Extract affix text from enWiktionary prefix/suffix category."""
    if category.startswith(_ENWIKT_PREFIXED_CAT):
        return category.removeprefix(_ENWIKT_PREFIXED_CAT)
    if category.startswith(_ENWIKT_SUFFIXED_CAT):
        return category.removeprefix(_ENWIKT_SUFFIXED_CAT)
    return None


def _parse_suffix_infl_spec(spec: str) -> str:
    """Parse Wiktionary ``infl of -base <spec>`` into a ctag."""
    tokens = spec.replace("//", " ").split()
    cls = ""
    if "deprecative" in tokens:
        cls = "depr"
    elif "short" in tokens and "form" in tokens:
        cls = "adjc"
    tset = set(tokens)
    cas = _extract_ordered(tset, _SUFFIX_INFL_CASE_MAP, CASE_ORDER)
    num = _extract_ordered(tset, _SUFFIX_INFL_NUM_MAP, NUMBER_ORDER)
    gen = _extract_ordered(tset, _SUFFIX_INFL_GEN_MAP, GENDER_ORDER)
    return (
        _join_ctag(cls, num, cas, gen)
        if cls
        else ":".join(s for s in (num, cas, gen) if s)
    )


def expand_suffix_meaning_entries(
    meaning: str,
) -> list[tuple[str, str, str]]:
    """Expand ``meaning_en`` into ``(lemma, target_pos, ctag)``."""
    out: list[tuple[str, str, str]] = []
    for raw_part in meaning.split(";"):
        part = raw_part.strip()
        if not part:
            continue
        if match := SUFFIX_FORM_RE.match(part):
            pos = _pos_label(SUFFIX_FORMS_POS_MAP[match.group(1)])
            out.append((match.group(2), pos, ""))
        elif match := SUFFIX_INFL_RE.search(part):
            ctag = _parse_suffix_infl_spec(match.group(2))
            out.append((match.group(1), "", ctag))
        elif desc := next(
            (d for d in _SUFFIX_DESC_PATTERNS if d[0] in part), None
        ):
            out.append(("", _pos_label(desc[1]), desc[2]))
        elif "adjectives" in part:
            out.append(("", _pos_label("adj"), ""))
        elif "particle" in part:
            out.append(("", _pos_label("part"), ""))
    return out


def expand_suffix_forms_meaning(meaning: str) -> list[tuple[str, str]]:
    """Expand ``meaning_en`` into ``(lemma, pos)`` pairs."""
    entries = expand_suffix_meaning_entries(meaning)
    return [(lemma, pos) for lemma, pos, _ctag in entries] or [("", "")]


def infer_suffix_target_pos(meaning: str) -> str:
    """Infer unambiguous ``target_pos`` from base suffix ``meaning_en``.

    Returns the Polish POS label only when a single word class matches
    across all semicolon-separated clauses; otherwise returns ``''``.
    """
    found: set[str] = set()
    lower = meaning.lower()
    for pat, pos_code in _SUFFIX_TARGET_POS_RE:
        if pat.search(lower):
            found.add(pos_code)
    if len(found) == 1:
        return _pos_label(next(iter(found)))
    return ""


def extract_suffix_variants(meaning: str) -> list[str]:
    """Extract base suffixes from ``alternative/alt form of -X``."""
    return [m.group(1) for m in SUFFIX_VARIANT_RE.finditer(meaning)]


def _col_index(header: list[str], name: str, rel: str) -> int:
    try:
        return header.index(name)
    except ValueError as exc:
        msg = f"Missing required column {name!r} in {rel}"
        raise ValueError(msg) from exc


def _read_single_col(path: Path, col: str) -> list[str]:
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        idx = _col_index(header, col, str(path))
        return [split_tsv_line(line)[idx] for line in fh if line.strip()]


def _read_id_map(
    path: Path, id_col: str, val_col: str, *, unquote: bool = False
) -> dict[str, str]:
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ki = _col_index(header, id_col, str(path))
        vi = _col_index(header, val_col, str(path))
        out: dict[str, str] = {}
        for line in fh:
            if not line.strip():
                continue
            cells = split_tsv_line(line)
            val = unquote_json_str(cells[vi]) if unquote else cells[vi]
            out[cells[ki]] = val
        return out


def _read_json_id_map[T](
    path: Path, id_col: str, val_col: str
) -> dict[str, T]:
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ki = _col_index(header, id_col, str(path))
        vi = _col_index(header, val_col, str(path))
        out: dict[str, T] = {}
        for line in fh:
            if not line.strip():
                continue
            cells = split_tsv_line(line)
            out[cells[ki]] = json.loads(cells[vi])
        return out


def _read_row_list_map(
    path: Path, row_col: str, val_col: str
) -> dict[int, list[str]]:
    if not path.exists():
        return {}
    out: dict[int, list[str]] = defaultdict(list)
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ri = _col_index(header, row_col, str(path))
        vi = _col_index(header, val_col, str(path))
        for line in fh:
            if not line.strip():
                continue
            cells = split_tsv_line(line)
            out[int(cells[ri])].append(unquote_json_str(cells[vi]))
    return out


def _read_row_str_map(
    path: Path, row_col: str, val_col: str
) -> dict[int, str]:
    if not path.exists():
        return {}
    out: dict[int, str] = {}
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ri = _col_index(header, row_col, str(path))
        vi = _col_index(header, val_col, str(path))
        for line in fh:
            if not line.strip():
                continue
            cells = split_tsv_line(line)
            out[int(cells[ri])] = unquote_json_str(cells[vi])
    return out


def _build_orig_row_resolver(
    full_path: Path | None, sample_header: list[str]
) -> Callable[[list[str]], int]:
    """Map a sample row to its 1-based index in ``full_path``."""
    if full_path is None or not full_path.exists():
        counter = 0

        def _seq(_cells: list[str]) -> int:
            nonlocal counter
            counter += 1
            return counter

        return _seq
    with full_path.open(encoding="utf-8") as fh:
        full_header = split_tsv_line(fh.readline())
        idxs = [sample_header.index(col) for col in full_header]
        row_to_idx: dict[tuple[str, ...], int] = {}
        for i, line in enumerate(fh, 1):
            row_to_idx[tuple(split_tsv_line(line))] = i

    def _lookup(cells: list[str]) -> int:
        return row_to_idx[tuple(cells[j] for j in idxs)]

    return _lookup


type _CompiledDerived = tuple[str, str, str, str, str]


def _compile_derived_rules(
    drf: dict[str, Any] | None,
) -> list[tuple[re.Pattern[str], list[dict[str, str]]]]:
    if not drf:
        return []
    compiled: list[tuple[re.Pattern[str], list[dict[str, str]]]] = []
    for family in drf.get("families", {}).values():
        for rule in family.get("rules", ()):
            pat = re.compile(f"^(?:{rule['pattern']})$")
            compiled.append((pat, list(rule.get("rows", ()))))
    return compiled


def _expand_tag_derivs(
    raw_tag: str,
    rules: list[tuple[re.Pattern[str], list[dict[str, str]]]],
) -> tuple[_CompiledDerived, ...]:
    if not rules:
        return ()
    out: list[_CompiledDerived] = []
    for pat, specs in rules:
        match = pat.match(raw_tag)
        if match is None:
            continue
        for spec in specs:
            derived_raw = match.expand(spec["tag"])
            d_pos, d_ctag = normalize_nkjp_ctag(derived_raw)
            out.append(
                (
                    spec.get("prefix", ""),
                    spec.get("suffix", ""),
                    derived_raw,
                    d_pos,
                    d_ctag,
                )
            )
    return tuple(out)


def _read_derived_exceptions(path: Path | None) -> dict[int, frozenset[str]]:
    if path is None or not path.exists():
        return {}
    grouped: dict[int, set[str]] = defaultdict(set)
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ri = _col_index(header, "record_row", str(path))
        ti = _col_index(header, "tag", str(path))
        for line in fh:
            if not line.strip():
                continue
            cells = split_tsv_line(line)
            grouped[int(cells[ri])].add(cells[ti])
    return {k: frozenset(v) for k, v in grouped.items()}


def _build_sparse_row_resolver(
    src_path: Path,
    full_path: Path | None,
    sample_header: list[str],
    target_rows: set[int],
) -> Callable[[list[str]], int]:
    """Resolve 1-based row index using only ``target_rows`` in RAM."""
    if not target_rows:
        return lambda _cells: 0
    if full_path is None or full_path == src_path or not full_path.exists():
        counter = 0

        def _seq(_cells: list[str]) -> int:
            nonlocal counter
            counter += 1
            return counter

        return _seq
    with full_path.open(encoding="utf-8") as fh:
        full_header = split_tsv_line(fh.readline())
        idxs = [sample_header.index(col) for col in full_header]
        row_to_idx: dict[tuple[str, ...], int] = {}
        for i, line in enumerate(fh, 1):
            if i in target_rows:
                row_to_idx[tuple(split_tsv_line(line))] = i

    def _lookup(cells: list[str]) -> int:
        return row_to_idx.get(tuple(cells[j] for j in idxs), 0)

    return _lookup


def find_multi_block_lemmas(
    src_root: Path, source: str, rel: str
) -> frozenset[str]:
    """Return lemmas appearing in >1 non-contiguous block in ``rel``."""
    lexemes = _read_single_col(src_root / source / "lexemes.tsv", "lemma")
    seen: set[str] = set()
    multi: set[str] = set()
    prev: str | None = None
    with (src_root / rel).open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        li = _col_index(header, "lexeme_row", rel)
        for line in fh:
            lemma = lexemes[int(split_tsv_line(line)[li]) - 1]
            if lemma != prev:
                if lemma in seen:
                    multi.add(lemma)
                else:
                    seen.add(lemma)
                prev = lemma
    return frozenset(multi)


def _build_sgjp_like(ctx: TableContext, header: list[str]) -> RowNormalizer:
    src_dir = ctx.src_root / ctx.source
    rel = ctx.rel
    fi = _col_index(header, "form", rel)
    li = _col_index(header, "lexeme_row", rel)
    ti = _col_index(header, "tag", rel)
    lexemes = _read_single_col(src_dir / "lexemes.tsv", "lemma")
    raw_tags = _read_id_map(src_dir / "tags_schemas.tsv", "tag_id", "tag")
    tag_map = {k: normalize_nkjp_ctag(v) for k, v in raw_tags.items()}
    rules = _compile_derived_rules(ctx.derived_row_families)
    deriv_map = {k: _expand_tag_derivs(v, rules) for k, v in raw_tags.items()}
    exceptions = _read_derived_exceptions(ctx.exceptions_path) if rules else {}
    orig_row = _build_sparse_row_resolver(
        ctx.src_root / rel, ctx.full_path, header, set(exceptions)
    )

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        row_id = orig_row(cells)
        form = cells[fi]
        lemma = lexemes[int(cells[li]) - 1]
        tid = cells[ti]
        pos, ctag = tag_map[tid]
        derivs = deriv_map[tid]
        if not derivs:
            return [(form, lemma, pos, ctag)]
        ex_set = exceptions.get(row_id) if row_id else None
        base: NormalizedRow = (form, lemma, pos, ctag)
        rows: list[NormalizedRow] = [base]
        seen_local: set[NormalizedRow] = {base}
        for prefix, suffix, raw_derived, d_pos, d_ctag in derivs:
            if ex_set is not None and raw_derived in ex_set:
                continue
            item: NormalizedRow = (
                f"{prefix}{form}{suffix}",
                lemma,
                d_pos,
                d_ctag,
            )
            if item in seen_local:
                continue
            seen_local.add(item)
            rows.append(item)
        return rows

    return _norm


def _build_kaikki_en_inflected(
    src_dir: Path,
    header: list[str],
    rel: str,
    full_path: Path | None,
) -> RowNormalizer:
    wi = _col_index(header, "word", rel)
    pi = _col_index(header, "pos", rel)
    li = _col_index(header, "senses.form_of.word", rel)
    ti = _col_index(header, "senses.tags", rel)
    schemas: dict[str, list[str]] = _read_json_id_map(
        src_dir / "inflected_forms_tags_schemas.tsv",
        "schema_id",
        "senses.tags",
    )
    alts = _read_row_list_map(
        src_dir / "inflected_forms_alternatives.tsv",
        "inflected_row",
        "form",
    )
    excs = _read_row_str_map(
        src_dir / "inflected_forms_head_args2_exceptions.tsv",
        "inflected_row",
        "head_templates.args.2",
    )
    cats = _read_row_list_map(
        src_dir / "inflected_forms_categories.tsv",
        "inflected_row",
        "category",
    )
    extra_map = {k: _extract_enwikt_morph_tokens(v) for k, v in cats.items()}
    orig_row = _build_orig_row_resolver(full_path, header)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        row_id = orig_row(cells)
        word = unquote_json_str(cells[wi])
        lemma = unquote_json_str(cells[li])
        pos_raw = unquote_json_str(cells[pi])
        pos, ctag = normalize_enwikt_tags(
            pos_raw,
            schemas[cells[ti]],
            head_args2_exc=excs.get(row_id, ""),
            lemma=lemma,
            extra_tokens=extra_map.get(row_id, ()),
        )
        rows: list[NormalizedRow] = [(word, lemma, pos, ctag)]
        rows.extend((alt, lemma, pos, ctag) for alt in alts.get(row_id, ()))
        return rows

    return _norm


def _build_kaikki_en_declinable(
    src_dir: Path,
    header: list[str],
    rel: str,
    full_path: Path | None,
) -> RowNormalizer:
    wi = _col_index(header, "word", rel)
    li = _col_index(header, "senses.form_of.word", rel)
    ti = _col_index(header, "senses.tags", rel)
    schemas: dict[str, list[str]] = _read_json_id_map(
        src_dir / "declinable_forms_tags_schemas.tsv",
        "schema_id",
        "senses.tags",
    )
    alts = _read_row_list_map(
        src_dir / "declinable_forms_alternatives.tsv",
        "record_row",
        "form",
    )
    excs = _read_row_str_map(
        src_dir / "declinable_forms_head_args2_exceptions.tsv",
        "record_row",
        "head_templates.args.2",
    )
    orig_row = _build_orig_row_resolver(full_path, header)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        row_id = orig_row(cells)
        word = unquote_json_str(cells[wi])
        lemma = unquote_json_str(cells[li])
        base_tags = schemas[cells[ti]]
        exc = excs.get(row_id, "")
        pos_raw = (
            "adj"
            if ("comparative" in base_tags or "superlative" in base_tags)
            else "verb"
        )
        pos, base_ctag = normalize_enwikt_tags(
            pos_raw, base_tags, head_args2_exc=exc, lemma=lemma
        )
        rows: list[NormalizedRow] = [(word, lemma, pos, base_ctag)]
        if word.endswith("y"):
            stem = word[:-1]
            paradigm_base = [
                t for t in base_tags if t not in _PARADIGM_STRIP_TAGS
            ]
            for ending, ptags in PARADIGM_FORMS:
                ppos, pctag = normalize_enwikt_tags(
                    pos_raw,
                    [*paradigm_base, *ptags],
                    head_args2_exc=exc,
                    lemma=lemma,
                )
                rows.append((stem + ending, lemma, ppos, pctag))
        rows.extend(
            (alt, lemma, pos, base_ctag) for alt in alts.get(row_id, ())
        )
        return rows

    return _norm


def _build_kaikki_en_records(
    src_dir: Path,
    header: list[str],
    rel: str,
    full_path: Path | None,
) -> RowNormalizer:
    wi = _col_index(header, "word", rel)
    pi = _col_index(header, "pos", rel)
    ai = _col_index(header, "head_templates.args.1", rel)
    excs = _read_row_str_map(
        src_dir / "records_head_name_exceptions.tsv",
        "record_row",
        "head_templates.name",
    )
    schemas_path = src_dir / "records_tags_schemas.tsv"
    schemas: dict[str, tuple[str, ...]] = {}
    if schemas_path.exists():
        raw_schemas: dict[str, list[str]] = _read_json_id_map(
            schemas_path, "schema_id", "senses.tags"
        )
        schemas = {k: tuple(v) for k, v in raw_schemas.items()}
    sti = header.index("senses.tags") if "senses.tags" in header else None
    cats = _read_row_list_map(
        src_dir / "records_categories.tsv", "record_row", "category"
    )
    tmpls = _read_row_list_map(
        src_dir / "etymology_templates.tsv", "record_row", "name"
    )
    extra_map = {
        k: _extract_enwikt_morph_tokens(cats.get(k, []), tmpls.get(k, []))
        for k in cats.keys() | tmpls.keys()
    }
    orig_row = _build_orig_row_resolver(full_path, header)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        row_id = orig_row(cells)
        lemma = unquote_json_str(cells[wi])
        pos_raw = unquote_json_str(cells[pi])
        arg1 = unquote_json_str(cells[ai])
        stags = schemas.get(cells[sti], ()) if sti is not None else ()
        pos, ctag = normalize_enwikt_record_ctag(
            pos_raw,
            arg1,
            excs.get(row_id, ""),
            stags,
            extra_tokens=extra_map.get(row_id, ()),
        )
        return [("", lemma, pos, ctag)]

    return _norm


def _build_kaikki_pl_records(
    src_dir: Path,
    header: list[str],
    rel: str,
    full_path: Path | None = None,
) -> RowNormalizer:
    wi = _col_index(header, "word", rel)
    pi = _col_index(header, "pos_title", rel)
    ti = _col_index(header, "tags", rel)
    ffi = _col_index(header, "forms.form", rel)
    fti = _col_index(header, "forms.tags", rel)
    pos_titles = _read_id_map(
        src_dir / "pos_titles.tsv", "pos_title_id", "pos_title", unquote=True
    )
    lemma_tags_map: dict[str, list[str]] = _read_json_id_map(
        src_dir / "tags_schemas.tsv", "schema_id", "tags"
    )
    form_tags_map: dict[str, list[list[str]]] = _read_json_id_map(
        src_dir / "forms_tags_schemas.tsv", "schema_id", "forms.tags"
    )
    endings_map: dict[str, tuple[int, list[str]]] = {}
    with (src_dir / "forms_endings.tsv").open(encoding="utf-8") as fh:
        eh = split_tsv_line(fh.readline())
        eki = _col_index(eh, "pattern_id", "forms_endings.tsv")
        eci = _col_index(eh, "cut", "forms_endings.tsv")
        eei = _col_index(eh, "endings", "forms_endings.tsv")
        for line in fh:
            if not line.strip():
                continue
            ec = split_tsv_line(line)
            endings_map[ec[eki]] = (int(ec[eci]), json.loads(ec[eei]))
    cats = _read_row_list_map(
        src_dir / "records_categories.tsv", "record_row", "category"
    )
    gerund_rows = {k for k, v in cats.items() if PLWIKT_GERUND_CATEGORY in v}
    orig_row = _build_orig_row_resolver(full_path, header)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        row_id = orig_row(cells)
        is_ger = row_id in gerund_rows
        word = unquote_json_str(cells[wi])
        pos_title = pos_titles[cells[pi]]
        ltags = lemma_tags_map[cells[ti]] if cells[ti] else []
        ff_id = cells[ffi]
        ft_id = cells[fti]
        rows: list[NormalizedRow] = []
        generated: set[str] = set()
        if ff_id or ft_id:
            cut, endings = endings_map[ff_id]
            ftags_list = form_tags_map[ft_id]
            if len(endings) != len(ftags_list):
                msg = (
                    f"Length mismatch in {rel}: pattern {ff_id} has "
                    f"{len(endings)} endings, schema {ft_id} has "
                    f"{len(ftags_list)} tag lists"
                )
                raise ValueError(msg)
            stem = word[:-cut] if cut else word
            for ending, ftags in zip(endings, ftags_list, strict=True):
                form = stem + ending
                generated.add(form)
                pos, ctag = normalize_plwikt_ctag(
                    pos_title, ltags, ftags, is_gerund=is_ger
                )
                rows.append((form, word, pos, ctag))
        if word not in generated:
            lpos, lctag = normalize_plwikt_ctag(
                pos_title, ltags, is_gerund=is_ger
            )
            rows.append((word, word, lpos, lctag))
        return rows

    return _norm


def _build_kaikki_pl_related(
    src_dir: Path, header: list[str], rel: str
) -> RowNormalizer:
    wi = _col_index(header, "word", rel)
    ti = _col_index(header, "tags_id", rel)
    schemas: dict[str, list[str]] = _read_json_id_map(
        src_dir / "related_tags_schemas.tsv", "schema_id", "tags"
    )
    cache = {k: normalize_plwikt_related(v) for k, v in schemas.items()}

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        word = unquote_json_str(cells[wi])
        pos, ctag = cache[cells[ti]] if cells[ti] else ("", "")
        return [("", word, pos, ctag)]

    return _norm


def _build_simple_lemma(
    header: list[str], rel: str, col: str, *, unquote: bool, pos: str = ""
) -> RowNormalizer:
    idx = _col_index(header, col, rel)
    if unquote:
        return lambda cells: [("", unquote_json_str(cells[idx]), pos, "")]
    return lambda cells: [("", cells[idx], pos, "")]


def _build_ccpl(header: list[str], rel: str) -> RowNormalizer:
    oi = _col_index(header, "orth", rel)
    bi = _col_index(header, "lex.base", rel)
    ci = _col_index(header, "lex.ctag", rel)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        form = unquote_json_str(cells[oi])
        lemma = unquote_json_str(cells[bi])
        pos, ctag = normalize_ccpl_ctag(unquote_json_str(cells[ci]))
        return [(form, lemma, pos, ctag)]

    return _norm


def _build_nkjp1m(src_dir: Path, header: list[str], rel: str) -> RowNormalizer:
    tok_i = _col_index(header, "tokens", rel)
    tag_i = _col_index(header, "tags", rel)
    raw_tags = _read_id_map(src_dir / "tags_schemas.tsv", "tag_id", "tags")
    tag_map = {k: normalize_nkjp_ctag(v) for k, v in raw_tags.items()}

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        tok = cells[tok_i]
        pos, ctag = tag_map[cells[tag_i]]
        return [(tok, tok, pos, ctag)]

    return _norm


def _build_ud(header: list[str], rel: str) -> RowNormalizer:
    fi = _col_index(header, "form", rel)
    li = _col_index(header, "lemma", rel)
    ui = _col_index(header, "upos", rel)
    gi = _col_index(header, "gender", rel)
    ai = _col_index(header, "aspect", rel)
    ci = _col_index(header, "case", rel)
    di = _col_index(header, "degree", rel)
    ni = _col_index(header, "number", rel)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        form = cells[fi]
        pos, ctag = normalize_ud_row(
            form,
            cells[ui],
            UdFeatures(
                gender=cells[gi],
                aspect=cells[ai],
                case=cells[ci],
                degree=cells[di],
                number=cells[ni],
            ),
        )
        return [(form, cells[li], pos, ctag)]

    return _norm


def _build_plwordnet_entries(header: list[str], rel: str) -> RowNormalizer:
    wi = _col_index(header, "written_form", rel)
    pi = _col_index(header, "part_of_speech", rel)
    return lambda cells: [
        ("", cells[wi], _pos_label(PLWORDNET_POS_MAP[cells[pi]]), "")
    ]


def normalize_morphynet_pos(raw: str) -> str:
    """Map a MorphyNet POS code to a Polish full label or ``''``."""
    return _pos_label(MORPHYNET_POS_MAP[raw])


_UW_PHRASE_LABELS: frozenset[str] = frozenset(
    {
        "Wyrażenie rzeczownikowe",
        "Zwrot",
        "Wyrażenie określające",
        "Fraza",
    }
)
_UW_WORD_FORMATION_LABELS: dict[str, str] = {
    "Derywat prosty": "derywat prosty",
    "Derywat złożony": "derywat złożony",
    "Derywat od wyrażenia przyimkowego": ("derywat od wyrażenia przyimkowego"),
    "Wyraz niemotywowany": "wyraz niemotywowany",
}


def normalize_affix_text(text: str) -> str:
    """Strip leading ``-``/``+`` and trailing ``-`` from an affix."""
    return text.strip().lstrip("-+").rstrip("-")


def infer_uw_pos(tags_label: str) -> str:
    """Return ``'fraza'`` when UW ``tags.label`` marks a phrase."""
    if not tags_label:
        return ""
    if any(
        part.strip() in _UW_PHRASE_LABELS for part in tags_label.split(",")
    ):
        return _pos_label("phrase")
    return ""


def infer_uw_word_formation(tags_label: str) -> str:
    """Extract normalized word-formation label(s) from UW tags."""
    if not tags_label:
        return ""
    found = sorted(
        {
            _UW_WORD_FORMATION_LABELS[key]
            for part in tags_label.split(",")
            if (key := part.strip()) in _UW_WORD_FORMATION_LABELS
        }
    )
    return ", ".join(found)


def normalize_polish_wfn_pos(word: str) -> str:
    """Return ``'afiks'`` for Polish WFN affix nodes, else ``''``."""
    return _pos_label("affix") if word[:1] in {"+", "-"} else ""


def infer_affix_type(lemma: str, raw_hint: str = "") -> str:
    """Return ``'prefiks'``, ``'sufiks'``, or ``''`` for an affix."""
    if raw_hint in AFFIX_TYPE_LABELS:
        return AFFIX_TYPE_LABELS[raw_hint]
    if lemma.endswith("-") and not lemma.startswith(("-", "+")):
        return "prefiks"
    if lemma.startswith(("-", "+")) and not lemma.endswith("-"):
        return "sufiks"
    return ""


def _plwikt_affix_hint(tags: list[str]) -> str:
    has_pref = "prefix" in tags
    has_suf = "suffix" in tags
    if has_pref and not has_suf:
        return "prefix"
    if has_suf and not has_pref:
        return "suffix"
    return ""


def build_affix_type_resolver(
    ctx: TableContext, header: list[str]
) -> Callable[[list[str], str], str]:
    """Build ``(raw_cells, lemma) -> affix_type`` for one source."""
    if ctx.source == "kaikki_enwiktionary" and "pos" in header:
        pi = header.index("pos")
        return lambda cells, lemma: infer_affix_type(
            lemma, unquote_json_str(cells[pi])
        )
    if (
        ctx.source == "kaikki_plwiktionary"
        and ctx.filename == "related.tsv"
        and "tags_id" in header
    ):
        ti = header.index("tags_id")
        schemas: dict[str, list[str]] = _read_json_id_map(
            ctx.src_root / ctx.source / "related_tags_schemas.tsv",
            "schema_id",
            "tags",
        )
        hints = {k: _plwikt_affix_hint(v) for k, v in schemas.items()}
        return lambda cells, lemma: infer_affix_type(
            lemma, hints.get(cells[ti], "") if cells[ti] else ""
        )
    return lambda _cells, lemma: infer_affix_type(lemma)


def _build_suffix_forms(header: list[str], rel: str) -> RowNormalizer:
    si = _col_index(header, "suffix", rel)
    mi = _col_index(header, "meaning_en", rel)

    def _norm(cells: list[str]) -> list[NormalizedRow]:
        suffix = cells[si]
        return [
            (suffix, lemma, pos, "")
            for lemma, pos in expand_suffix_forms_meaning(cells[mi])
        ]

    return _norm


type _Builder = Callable[[TableContext, list[str]], RowNormalizer]

_SIMPLE_LEMMA_SPECS: dict[tuple[str, str], tuple[str, bool, str]] = {
    ("wiktionary_prefixes", "records.tsv"): (
        "prefix",
        False,
        _pos_label("affix"),
    ),
    ("wiktionary_suffixes", "records.tsv"): (
        "suffix",
        False,
        _pos_label("affix"),
    ),
}

_NORMALIZER_BUILDERS: dict[tuple[str, str], _Builder] = {
    ("ccpl", "records.tsv"): lambda _ctx, h: _build_ccpl(h, _ctx.rel),
    ("sgjp", "records.tsv"): _build_sgjp_like,
    ("polimorf", "records.tsv"): _build_sgjp_like,
    ("nkjp1m", "records.tsv"): lambda ctx, h: _build_nkjp1m(
        ctx.src_root / ctx.source, h, ctx.rel
    ),
    ("unisegments_metamorphosis", "records.tsv"): lambda ctx, h: _build_ud(
        h, ctx.rel
    ),
    ("kaikki_enwiktionary", "inflected_forms.tsv"): (
        lambda ctx, h: _build_kaikki_en_inflected(
            ctx.src_root / ctx.source, h, ctx.rel, ctx.full_path
        )
    ),
    ("kaikki_enwiktionary", "declinable_forms.tsv"): (
        lambda ctx, h: _build_kaikki_en_declinable(
            ctx.src_root / ctx.source, h, ctx.rel, ctx.full_path
        )
    ),
    ("kaikki_enwiktionary", "records.tsv"): (
        lambda ctx, h: _build_kaikki_en_records(
            ctx.src_root / ctx.source, h, ctx.rel, ctx.full_path
        )
    ),
    ("kaikki_plwiktionary", "records.tsv"): (
        lambda ctx, h: _build_kaikki_pl_records(
            ctx.src_root / ctx.source, h, ctx.rel, ctx.full_path
        )
    ),
    ("kaikki_plwiktionary", "related.tsv"): (
        lambda ctx, h: _build_kaikki_pl_related(
            ctx.src_root / ctx.source, h, ctx.rel
        )
    ),
    ("plwordnet", "lexical_entries.tsv"): (
        lambda ctx, h: _build_plwordnet_entries(h, ctx.rel)
    ),
    ("wiktionary_suffixes", "suffix_forms.tsv"): (
        lambda ctx, h: _build_suffix_forms(h, ctx.rel)
    ),
}


def build_raw_rewriter(
    ctx: TableContext,
    header: list[str],
) -> Callable[[list[str]], list[str]] | None:
    """Return optional RAW cell rewriter (e.g. flatten schema IDs)."""
    if (ctx.source, ctx.filename) != ("kaikki_enwiktionary", "records.tsv"):
        return None
    schemas_path = ctx.src_root / ctx.source / "records_tags_schemas.tsv"
    if not schemas_path.exists() or "senses.tags" not in header:
        return None
    ti = header.index("senses.tags")
    schemas: dict[str, list[str]] = _read_json_id_map(
        schemas_path, "schema_id", "senses.tags"
    )
    flat = {
        k: ", ".join(
            tag for tag in v if tag not in _ENWIKT_RECORD_GRAMMATICAL_TAGS
        )
        for k, v in schemas.items()
    }

    def _rewrite(cells: list[str]) -> list[str]:
        if not cells[ti]:
            return cells
        out = list(cells)
        out[ti] = flat[cells[ti]]
        return out

    return _rewrite


def build_table_normalizer(
    ctx: TableContext,
    header: list[str],
) -> RowNormalizer:
    """Create a streaming row normalizer for one Stage 00c table."""
    key = (ctx.source, ctx.filename)
    if key in _SIMPLE_LEMMA_SPECS:
        col, unq, pos = _SIMPLE_LEMMA_SPECS[key]
        return _build_simple_lemma(header, ctx.rel, col, unquote=unq, pos=pos)
    builder = _NORMALIZER_BUILDERS.get(key)
    if builder is None:
        msg = (
            f"No Stage 00c normalizer registered for "
            f"{ctx.source}/{ctx.filename}"
        )
        raise ValueError(msg)
    return builder(ctx, header)
