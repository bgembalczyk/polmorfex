"""Constants, table columns and regular expressions for UW cleanup."""

import re

UW_SOURCE = "obserwatorium_uw"
UW_KEY = "uw_cleanup"
UW_REDIRECTS_PART = "redirects"

REFERENCES_TABLE = "references"
VARIANTS_TABLE = "variants"
EXAMPLES_TABLE = "examples"
FORMS_TABLE = "attested_forms"
UW_TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    REFERENCES_TABLE: (
        "record_row",
        "level",
        "target",
        "target_homonym",
        "target_sense",
    ),
    VARIANTS_TABLE: ("record_row", "variant"),
    EXAMPLES_TABLE: ("record_row", "example_index", "text", "source_url"),
    FORMS_TABLE: ("record_row", "example_index", "form"),
}
UW_JSON_COLUMNS = (
    "target",
    "variant",
    "text",
    "source_url",
    "form",
)
# Their examples stand under the label of the variants.
MISLABELED_EXAMPLES = frozenset({"patourbanistyka", "spornoseksualizm"})

ENTRY_LEVEL = "entry"
SENSE_LEVEL = "sense"
ENTRY_REFERENCES = "fields.Odsyłacze.text"
SENSE_REFERENCES = "senses.fields.Odsyłacze.text"
SENSE_VARIANTS = "senses.fields.Warianty.text"
SENSE_EXAMPLES = "senses.fields.Przykłady użycia.text"
SENSE_DEFINITION = "senses.fields.Definicja.text"
TAGS = "tags.label"
YEAR_COLUMNS = {
    "Zarejestrowane w ": "registered_year",
    "Opracowane w ": "developed_year",
}
# A notice of the site about its own failure, not about the word.
_REWRITTEN = re.compile(
    r"Hasło\s+zostało\s+opracowane\s+ponownie\s+w\s+2026\s+r\.\s+"
    r"Wcześniejsza\s+wersja\s+hasła\s+została\s+utracona\s+w\s+2025\s+r\.\s+"
    r"wskutek\s+awarii\s+witryny\s+OJ\s+UW\."
)
INFORMATION = "fields.Informacje dodatkowe.text"
BACKGROUND = "fields.Informacje pozajęzykowe.text"
# A record with any of these fields is deferred.
OPTIONAL_COLUMNS = (
    INFORMATION,
    "fields.Informacja o pochodzeniu jednostki.text",
    BACKGROUND,
    "fields.Informacja o rodzimości/obcości jednostki.text",
    "fields.Informacja słowotwórcza.text",
)
_MOVED_COLUMNS = (
    ENTRY_REFERENCES,
    SENSE_REFERENCES,
    SENSE_VARIANTS,
    SENSE_EXAMPLES,
)
_REDIRECT_COLUMNS = {ENTRY_REFERENCES: ("target", "target_homonym")}

HOMONYM = re.compile(r"^(.*?)(?: ([IVX]+))?$", re.DOTALL)
_ZERO_WIDTH = re.compile("[\u200b\ufeff\xad]")
_SPACE = re.compile(r"\s+")
_CROSS_REFERENCE = re.compile(r"\b(?:[Pp]or|[Zz]ob)\.")
_REFERENCE_CELL = re.compile(r"\s*(?:[Pp]or|[Zz]ob)\b")
_SENSE = re.compile(
    r"\(?\s*\bw\s+(?:(\d+)\.?\s*znaczeni\w*"
    r"|(?:zn\.?|znaczeniu)\s*(\d+))\.?\s*\)?"
)
_ENTRY_ID = re.compile(r"/hasla/(\d+)-2/")
# A link or a note that only names the source of an example.
_SOURCE = re.compile(
    r"\s*\(?\s*[źżz]r[óo]d[łl][o0]\s*\)?[.,;]?\s*", re.IGNORECASE
)
# A time in a recording may stand before the closing bracket.
_AFTER_SOURCE = re.compile(
    r"(?:,[^\S\n]*\d{1,2}:\d{2}(?=[^\S\n]*[)\]]))?[^\S\n]*[)\]]?[.,;]*"
)
# A bracketed source without a link ends an example at its line end.
_PLAIN_SOURCE = re.compile(
    r"(?:\(?\[[^\[\]]{1,200}\]\)?|\([^()]{1,200}\))[.;]?(?=[^\S\n]*\n\s*\S)"
)
_SOURCE_WORD = re.compile(
    r"facebook|https?:|dostęp|zasł|rozmowa|post prywatny", re.IGNORECASE
)
_SPACES = re.compile("[ \xa0]+")
_WEB_ADDRESS = re.compile(r"https?://[^\s/]+\.\S+")
_REMOVED_COMMENT = re.compile(r"\[komentarz usunięty[^\]]*\]")
MALFORMED_URL_REASON = "malformed_url"
REMOVED_COMMENT_REASON = "removed_comment"
FORM_FRAGMENT_REASON = "form_fragment"
UNRELATED_FORM_REASON = "unrelated_form"
PHRASE_NOT_FORM_REASON = "phrase_not_form"
MALFORMED_FORM_REASON = "malformed_form"
SELF_REFERENCE_REASON = "self_reference"
UNKNOWN_TARGET_REASON = "unknown_target"
DUPLICATE_RECORD_REASON = "duplicate_record"
# Too few redirects have these to keep a column.
SPARSE_VALUE_REASON = "sparse_value"
# Listed by the user on 2026-12-26; they defer correct data too.
OPTIONAL_FIELD_REASON = "optional_field"
REPEATED_HEADWORD_REASON = "repeated_headword"
HEADWORD_WITH_HOMONYM_REASON = "headword_with_homonym"
MISSING_YEAR_REASON = "missing_year"
TARGET_WITH_HOMONYM_REASON = "target_with_homonym"
TARGET_WITH_SENSE_REASON = "target_with_sense"
REPEATED_VARIANT_REASON = "repeated_variant"
REPEATED_TEXT_REASON = "repeated_text"
REPEATED_URL_REASON = "repeated_source_url"
MISSING_URL_REASON = "missing_source_url"
DEFINITION_FORM_REASON = "form_from_definition"
_WORD = re.compile(r"\w+")
_DOUBLE_QUOTES = re.compile('["\u201c\u201d\u201e]')
# A form this much shorter than a phrase is only a part of it.
_FRAGMENT_SHARE = 0.75
_EXTRA_WORDS = 5
_BEFORE_SOURCE = re.compile(r"[(\[]\s*$")
# A source that was written without its link.
_UNLINKED_SOURCE = re.compile(r"\(\s*[źżz]r[óo]d[łl][o0]\s*\)", re.IGNORECASE)
_LINE_BREAK = re.compile(r"[^\S\n\xa0]*\n\s*")
# Punctuation and quotes around a bold form.
_EDGE = (
    " \t\r\n\xa0.,;:!?\"'()[]{}<>-*/|"
    "\u2013\u2014\u2026\u00ab\u00bb\u2018\u2019\u201a\u201c\u201d\u201e"
)
# What closes a bracket or a quote, and what may have opened it.
_OPENERS = {
    ")": "(",
    "]": "[",
    "}": "{",
    '"': '"',
    "\u00bb": "\u00ab",
    "\u2019": "\u201a\u2018",
    "\u201d": "\u201e\u201c",
    "\u201c": "\u201e",
}
_URL_TAIL = re.compile(r"[?#'].*$")
# A line this long that ends with a period is a sentence.
_LIST_WORDS = 4
_POINTER = re.compile(r"\s*[Zz]ob\.[\s,;.]*")
