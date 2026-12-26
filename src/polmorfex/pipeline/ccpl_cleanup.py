"""Strict Stage 00b deferral rules for CCPL tokens.

Every rejected token row is routed losslessly to
``deferred/ccpl/records.tsv`` with a single deterministic
``defer_reason`` (in priority order) and matching ``defer_columns``.
"""

import json
import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.filters.functions import (
    contains_non_latin_letter,
    has_reserved_character,
    is_code_or_id,
    is_combining_form,
    is_multiword,
    is_number_with_unit,
    is_roman_numeral,
    is_url_or_email,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

CCPL_SOURCE = "ccpl"

_BAD_UNICODE_CATEGORIES = frozenset({"Cf", "Cc", "Cs", "Co", "Mn", "Mc", "Me"})
_CTAG_RE = re.compile(r"^[a-z0-9]+(?::|$)")
_EMOTICON_RE = re.compile(r"x+d+|d+x+")
_REPEATED_RE = re.compile(r"(?P<znak>[a-ząćęłńóśźż])(?P=znak){2,}")
_CAMELCASE_RE = re.compile(r"[a-ząćęłńóśźż][A-ZĄĆĘŁŃÓŚŹŻ]")
_PAST_ENDINGS_RE = re.compile(
    r"(?:ałem|ałam|iłem|iłam|yłem|yłam|ełem|ełam|"
    r"ałeś|ałaś|iłeś|iłaś|yłeś|yłaś|ełeś|ełaś|"
    r"aliśmy|ałyśmy|iliśmy|iłyśmy|yliśmy|yłyśmy|eliśmy|ełyśmy|"
    r"aliście|ałyście|iliście|iłyście|yliście|yłyście|eliście|ełyście)$"
)
_PL_DIACRITICS: dict[str, str] = {
    "ą": "a",
    "ć": "c",
    "ę": "e",
    "ł": "l",
    "ń": "n",
    "ó": "o",
    "ś": "s",
    "ź": "z",
    "ż": "z",
}
_ROMAN_PROTECTED_POS = frozenset(
    {"ppron12", "ppron3", "prep", "conj", "comp", "qub", "aglt"}
)
_ROMAN_CHECK_POS = frozenset({"num", "adj", "subst", "brev"})
_SINGLE_LETTER_ALLOWED_POS = frozenset(
    {"prep", "conj", "qub", "comp", "interj", "aglt"}
)


@dataclass(frozen=True, slots=True)
class CcplTokenContext:
    """Adjacent-token flags inside one CCPL sentence."""

    prev_is_hash_ns: bool = False
    next_is_blank: bool = False


def _token_has_blank_ctag(row: Mapping[str, str]) -> bool:
    """Return whether ``row`` carries a ``blank`` ctag analysis."""
    raw = row.get("lex.ctag", "")
    if not raw:
        return False
    parsed = json.loads(raw)
    items = parsed if isinstance(parsed, list) else [parsed]
    return any(
        isinstance(item, str)
        and (item == "blank" or item.startswith("blank:"))
        for item in items
    )


def ccpl_sentence_contexts(
    rows: Sequence[Mapping[str, str]],
) -> list[CcplTokenContext]:
    """Compute sequence context flags for tokens of one sentence."""
    n = len(rows)
    contexts: list[CcplTokenContext] = []
    for idx in range(n):
        prev_hash = False
        if idx > 0:
            prev = rows[idx - 1]
            prev_hash = prev.get("orth") == '"#"' and prev.get("ns") == "true"
        next_blank = (
            _token_has_blank_ctag(rows[idx + 1]) if idx + 1 < n else False
        )
        contexts.append(CcplTokenContext(prev_hash, next_blank))
    return contexts


def _has_bad_unicode(text: str) -> bool:
    """Return True if ``text`` has control/format/combining chars."""
    return any(
        unicodedata.category(ch) in _BAD_UNICODE_CATEGORIES for ch in text
    )


def _is_missing_pl_diacritics(orth_low: str, base_low: str) -> bool:
    """Return True if ``orth`` drops Polish diacritics of ``base``.

    Real inflections that *add* a diacritic (e.g. ``ręką`` -> ``ręka``,
    ``szkołą`` -> ``szkoła``) return False.
    """
    if orth_low == base_low or len(orth_low) != len(base_low):
        return False
    dropped = False
    for ch_o, ch_b in zip(orth_low, base_low, strict=True):
        if ch_o == ch_b:
            continue
        if _PL_DIACRITICS.get(ch_b) == ch_o:
            dropped = True
        else:
            return False
    return dropped


def _pair_cols(*, orth_hit: bool, base_hit: bool) -> tuple[str, ...]:
    """Return offending column names among ``orth`` and ``lex.base``."""
    cols: list[str] = []
    if orth_hit:
        cols.append("orth")
    if base_hit:
        cols.append("lex.base")
    return tuple(cols)


def _check_broken(
    row: Mapping[str, str],
) -> tuple[str, str, str, tuple[str, tuple[str, ...]] | None]:
    """Decode token fields or return ``ccpl_broken_token``."""
    raw_orth = row.get("orth", "")
    raw_base = row.get("lex.base", "")
    raw_ctag = row.get("lex.ctag", "")
    orth: object = json.loads(raw_orth) if raw_orth else None
    base: object = json.loads(raw_base) if raw_base else None
    ctag: object = json.loads(raw_ctag) if raw_ctag else None
    if (
        isinstance(orth, str)
        and orth
        and isinstance(base, str)
        and base
        and isinstance(ctag, str)
        and ctag
    ):
        return orth, base, ctag, None
    bad: list[str] = []
    if not isinstance(orth, str) or not orth:
        bad.append("orth")
    if not isinstance(base, str) or not base:
        bad.append("lex.base")
    if not isinstance(ctag, str) or not ctag:
        bad.append("lex.ctag")
    return "", "", "", ("ccpl_broken_token", tuple(bad))


def _check_script_and_chars(
    orth: str, base: str
) -> tuple[str, tuple[str, ...]] | None:
    """Check anonymization, letters, Latin script, and Unicode noise."""
    if cols := _pair_cols(
        orth_hit=orth.startswith("@"), base_hit=base.startswith("@")
    ):
        return "ccpl_anonymization_placeholder", cols
    if cols := _pair_cols(
        orth_hit=not any(ch.isalpha() for ch in orth),
        base_hit=not any(ch.isalpha() for ch in base),
    ):
        return "ccpl_non_alphabetic", cols
    if cols := _pair_cols(
        orth_hit=contains_non_latin_letter(orth),
        base_hit=contains_non_latin_letter(base),
    ):
        return "ccpl_non_latin_script", cols
    if cols := _pair_cols(
        orth_hit=_has_bad_unicode(orth), base_hit=_has_bad_unicode(base)
    ):
        return "ccpl_control_or_combining_char", cols
    return None


def _check_filter_predicates(
    orth_low: str, base_low: str
) -> tuple[str, tuple[str, ...]] | None:
    """Check URL/code/unit/hyphen/multiword/reserved/digit filters."""
    checks = (
        ("ccpl_url_or_email", is_url_or_email(orth_low)),
        ("ccpl_number_with_unit", is_number_with_unit(orth_low)),
        ("ccpl_code_or_id", is_code_or_id(orth_low)),
        ("ccpl_combining_form", is_combining_form(orth_low)),
        ("ccpl_multiword", is_multiword(orth_low)),
        ("ccpl_reserved_character", has_reserved_character(orth_low)),
    )
    for reason, hit in checks:
        if hit:
            return reason, ("orth",)
    if cols := _pair_cols(
        orth_hit=any(ch.isdigit() for ch in orth_low),
        base_hit=any(ch.isdigit() for ch in base_low),
    ):
        return "ccpl_contains_digit", cols
    return None


def _check_tag_pos(
    ctag: str, ctx: CcplTokenContext
) -> tuple[str, tuple[str, ...]] | None:
    """Check malformed ctags, non-word tags, and blank heads."""
    pos = ctag.split(":", 1)[0]
    if (
        ctag != ctag.strip()
        or ctag.startswith("#")
        or _CTAG_RE.match(ctag) is None
        or pos == "ing"
    ):
        return "ccpl_malformed_ctag", ("lex.ctag",)
    if pos == "interp":
        return "ccpl_interp", ("lex.ctag",)
    if pos == "blank":
        return "ccpl_blank", ("lex.ctag",)
    if ctx.next_is_blank:
        return "ccpl_truncated_blank_head", ("orth",)
    return None


def _check_word_shape(
    orth: str,
    base: str,
    pos: str,
    ctx: CcplTokenContext,
) -> tuple[str, tuple[str, ...]] | None:
    """Check emoticons, repeats, Roman numerals, brev, and hashtags."""
    orth_low = orth.lower()
    base_low = base.lower()
    is_roman = (
        is_roman_numeral(orth_low)
        and pos not in _ROMAN_PROTECTED_POS
        and (
            base_low == orth_low
            or (pos in _ROMAN_CHECK_POS and base_low != "ten")
        )
    )
    rules: tuple[tuple[str, tuple[str, ...], bool], ...] = (
        (
            "ccpl_emoticon",
            ("orth",),
            _EMOTICON_RE.fullmatch(orth_low) is not None,
        ),
        (
            "ccpl_repeated_letters",
            _pair_cols(
                orth_hit=_REPEATED_RE.search(orth_low) is not None,
                base_hit=_REPEATED_RE.search(base_low) is not None,
            ),
            _REPEATED_RE.search(orth_low) is not None
            or _REPEATED_RE.search(base_low) is not None,
        ),
        ("ccpl_roman_numeral", ("orth",), is_roman),
        ("ccpl_abbreviation", ("lex.ctag",), pos == "brev"),
        (
            "ccpl_single_letter_non_functional",
            ("orth", "lex.ctag"),
            len(orth) == 1 and pos not in _SINGLE_LETTER_ALLOWED_POS,
        ),
        ("ccpl_hashtag_token", ("orth",), ctx.prev_is_hash_ns),
    )
    for reason, cols, matched in rules:
        if matched:
            return reason, cols
    return None


def _check_lex_noise(
    orth: str,
    base: str,
    pos: str,
    ctx: CcplTokenContext,
) -> tuple[str, tuple[str, ...]] | None:
    """Check foreign/ign, filter predicates, punctuation, and noise."""
    if pos == "xxx":
        return "ccpl_foreign_xxx", ("lex.ctag",)
    if pos == "ign":
        return "ccpl_unknown_ign", ("lex.ctag",)
    if hit := _check_filter_predicates(orth.lower(), base.lower()):
        return hit
    if any(not ch.isalpha() for ch in orth):
        return "ccpl_orth_punctuation_or_symbol", ("orth",)
    if any(not ch.isalpha() for ch in base):
        return "ccpl_multiword_or_punct_base", ("lex.base",)
    return _check_word_shape(orth, base, pos, ctx)


def _check_casing_and_errors(
    orth: str, base: str
) -> tuple[str, tuple[str, ...]] | None:
    """Check CamelCase, capitalized base, diacritics, and past verbs."""
    if cols := _pair_cols(
        orth_hit=_CAMELCASE_RE.search(orth) is not None,
        base_hit=_CAMELCASE_RE.search(base) is not None,
    ):
        return "ccpl_camelcase", cols
    if base[0].isupper():
        if base.isupper():
            return "ccpl_allcaps_base", ("lex.base",)
        return "ccpl_proper_name_base", ("lex.base",)
    orth_low = orth.lower()
    base_low = base.lower()
    if _is_missing_pl_diacritics(orth_low, base_low):
        return "ccpl_missing_diacritics", ("orth", "lex.base")
    if orth_low == base_low and _PAST_ENDINGS_RE.search(orth_low):
        return "ccpl_unlemmatized_past", ("orth", "lex.base")
    return None


def ccpl_deferral_hit(
    row: Mapping[str, str],
    context: object = None,
) -> tuple[str, tuple[str, ...]]:
    """Return ``(reason, columns)`` for a CCPL row, or ``("", ())``."""
    ctx = (
        context
        if isinstance(context, CcplTokenContext)
        else CcplTokenContext()
    )
    orth, base, ctag, broken = _check_broken(row)
    if broken is not None:
        return broken
    if hit := _check_tag_pos(ctag, ctx):
        return hit
    if hit := _check_script_and_chars(orth, base):
        return hit
    pos = ctag.split(":", 1)[0]
    if hit := _check_lex_noise(orth, base, pos, ctx):
        return hit
    if hit := _check_casing_and_errors(orth, base):
        return hit
    return "", ()
