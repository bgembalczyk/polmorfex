"""Constants of the ``polish_wfn`` stage."""

from polmorfex.core.source_flags import SOURCES, Capability

# Stage 02 trusts the affixes these sources list; the registry
# declares each source and the kind of affix it lists, in order.
AFFIX_LISTS = tuple(
    (spec.source_id, spec.affix_type)
    for spec in SOURCES
    if Capability.AFFIX_LISTS in spec.capabilities
)


COLUMNS = 5


NEGATION = "nie"


UNKNOWN_POS = "U"


MIN_PL_ONLY_LENGTH = 4
