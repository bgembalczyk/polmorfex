"""Constants of the ``polish_wfn`` stage."""

from polmorfex.core.source_flags.registry import SourceRegistry

# Stage 02 trusts the affixes these sources list; each source package
# registers the kind of affix its list holds.
AFFIX_LISTS: SourceRegistry[str] = SourceRegistry(
    "AFFIX_LISTS",
    {"wiktionary_prefixes": "prefix", "wiktionary_suffixes": "suffix"},
)


COLUMNS = 5


NEGATION = "nie"


UNKNOWN_POS = "U"


MIN_PL_ONLY_LENGTH = 4
