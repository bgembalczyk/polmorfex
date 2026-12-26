"""Constants of the Kaikki PL cleanup package."""

import re

from polmorfex.core.source_registry import SourceSet

PL_CLEANUP_SOURCES: SourceSet = SourceSet("PL_CLEANUP_SOURCES", set())
PL_FORMS_CLEANUP_KEY = "cleaned_forms"
PL_ETYMOLOGY_KEY = "etymology_tables"
PL_ETYMOLOGY_COLUMNS: tuple[str, str] = ("record_row", "text")
PL_ETYMOLOGY_JSON_COLUMNS: tuple[str, ...] = ("text",)
PL_ETYMOLOGY_LINK_COLUMNS: tuple[str, ...] = (
    "record_row",
    "display",
    "page",
    "lang",
)
PL_ETYMOLOGY_LINK_JSON_COLUMNS: tuple[str, ...] = ("display",)
PL_ETYMOLOGY_LINK_DEFAULT_LANG = "język polski"
# A text made of the displays of Polish links is not stored.
PL_DERIVED_TEXT_KEY = "derived_text"
DERIVED_TEXT = {"prefix": "pol. ", "separator": " + "}
# Rows with links and no text, so none is made of the links.
PL_NO_TEXT_KEY = "no_text_rows"
# Language codes which some anchors hold instead of a name. ``gr`` and
# ``hbs`` name more than one language, so they are not here.
ANCHOR_LANGUAGES = {
    "ang": "język staroangielski",
    "de": "język niemiecki",
    "en": "język angielski",
    "enm": "język średnioangielski",
    "es": "język hiszpański",
    "fr": "język francuski",
    "fro": "język starofrancuski",
    "gmh": "język średnio-wysoko-niemiecki",
    "hu": "język węgierski",
    "it": "język włoski",
    "ja": "język japoński",
    "la": "język łaciński",
    "lt": "język litewski",
    "pl": PL_ETYMOLOGY_LINK_DEFAULT_LANG,
    "pt": "język portugalski",
    "ru": "język rosyjski",
}
# A language name in brackets which ends an anchor.
ANCHOR_NAME_RE = re.compile(r"\(([^()]+)\)\s*\Z")
GREEK_RE = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")

PL_DEFERRED_KEY = "pl_deferred"
MALFORMED_FORM_REASON = "malformed_form"
OTHER_SENSE_REASON = "form_of_other_sense"
MALFORMED_GLOSS_REASON = "malformed_gloss"
AMBIGUOUS_LANGUAGE_REASON = "ambiguous_language"
LANGUAGE_MISMATCH_REASON = "language_mismatch"
SELF_REFERENCE_REASON = "self_reference"
LINK_WITH_TARGET_PAGE_REASON = "link_with_target_page"
LINK_WITH_OTHER_LANGUAGE_REASON = "link_with_other_language"
ABBREVIATION_ONLY_REASON = "abbreviation_only"
ETYMOLOGY_REFERENCE_REASON = "cross_reference"
MALFORMED_ETYMOLOGY_REASON = "malformed_etymology"
_DEFER_COLUMNS = ("defer_reason", "defer_columns")
PL_DEFERRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "forms": ("record_row", "form", "tags", "sense_index", *_DEFER_COLUMNS),
    "glosses": ("record_row", "gloss", "sense_index", *_DEFER_COLUMNS),
    "related": (
        "record_row",
        "word",
        "sense_index",
        "tags",
        *_DEFER_COLUMNS,
    ),
    "etymology_links": ("record_row", "display", "target", *_DEFER_COLUMNS),
    "etymology": ("record_row", "text", *_DEFER_COLUMNS),
}
FORM_QUALIFIER_RE = re.compile(
    r"(?<!\w)(przest|char|daw|rzad)\.|(?<!\w)mzw(?!\w)"
)
BAD_GLOSS_END = (";", ",", ":")
# Empty brackets, a comma, a dash or ``lp ,`` where a meaning starts.
BAD_GLOSS_START_RE = re.compile(r"\( ?\)|,|[-\u2013\u2014] |lp ,")
# Words and signs of a note, which a form may hold only if its
# headword holds them.
FORM_NOTE_RES = tuple(
    map(re.compile, (r"\A(?i:tylko po)\b", r"\b(?:lub|albo)\b", "!", "[<>]"))
)

CITATION_SUFFIX = "^([potrzebne źródło])"
QUALIFIER_TAGS: dict[str, str] = {
    "przest.": "dated",
    "rzad.": "rare",
    "daw.": "archaic",
}
QUAL_PREFIX_RE = re.compile(r"^(?P<qual>przest|rzad|daw)\.\s+(?P<rest>.+)$")
SAFE_SLASH_RE = re.compile(
    r"^(?:\S+)(?:\s+/\s+(?:(?:przest|rzad|daw)\.\s+)?\S+)+$"
)
MIN_SPLIT_PARTS = 2

__all__ = [
    "ABBREVIATION_ONLY_REASON",
    "AMBIGUOUS_LANGUAGE_REASON",
    "ANCHOR_LANGUAGES",
    "ANCHOR_NAME_RE",
    "BAD_GLOSS_END",
    "BAD_GLOSS_START_RE",
    "CITATION_SUFFIX",
    "DERIVED_TEXT",
    "ETYMOLOGY_REFERENCE_REASON",
    "FORM_NOTE_RES",
    "FORM_QUALIFIER_RE",
    "GREEK_RE",
    "LANGUAGE_MISMATCH_REASON",
    "LINK_WITH_OTHER_LANGUAGE_REASON",
    "LINK_WITH_TARGET_PAGE_REASON",
    "MALFORMED_ETYMOLOGY_REASON",
    "MALFORMED_FORM_REASON",
    "MALFORMED_GLOSS_REASON",
    "MIN_SPLIT_PARTS",
    "OTHER_SENSE_REASON",
    "PL_CLEANUP_SOURCES",
    "PL_DEFERRED_COLUMNS",
    "PL_DEFERRED_KEY",
    "PL_DERIVED_TEXT_KEY",
    "PL_ETYMOLOGY_COLUMNS",
    "PL_ETYMOLOGY_JSON_COLUMNS",
    "PL_ETYMOLOGY_KEY",
    "PL_ETYMOLOGY_LINK_COLUMNS",
    "PL_ETYMOLOGY_LINK_DEFAULT_LANG",
    "PL_ETYMOLOGY_LINK_JSON_COLUMNS",
    "PL_FORMS_CLEANUP_KEY",
    "PL_NO_TEXT_KEY",
    "QUALIFIER_TAGS",
    "QUAL_PREFIX_RE",
    "SAFE_SLASH_RE",
    "SELF_REFERENCE_REASON",
]
