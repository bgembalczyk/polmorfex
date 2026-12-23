"""Constants of the ``polish_wfn`` stage."""

from polmorfex.core.source_registry import SourceRegistry

# Stage 02 trusts the affixes these sources list; each source package
# registers the kind of affix its list holds.
AFFIX_LISTS: SourceRegistry[str] = SourceRegistry(
    "AFFIX_LISTS",
    {},
)


COLUMNS = 5


NEGATION = "nie"


UNKNOWN_POS = "U"


MIN_PL_ONLY_LENGTH = 4


WFN_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"


WFN_PARENT = 4  # column of the node a word derives from
