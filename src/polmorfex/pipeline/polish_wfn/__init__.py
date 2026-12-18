"""Turn Polish Word-Formation Network links into derivation pairs.

The network names no affix, so a link is used only when one word is
the other plus a prefix or suffix that MorphyNet already knows or that
the English or Polish Wiktionary lists. A short affix that only the
Polish one lists, and an entry that is only an inflected form of a
suffix, are not trusted unless MorphyNet has them.
MorphyNet annotations always win. Everything else is deferred.
"""

from polmorfex.pipeline.polish_wfn.constants import (
    AFFIX_LISTS,
    COLUMNS,
    MEMBER,
    MIN_PL_ONLY_LENGTH,
    NEGATION,
    SAMPLE_MODULUS,
    UNKNOWN_POS,
)
from polmorfex.pipeline.polish_wfn.functions import (
    affix_of,
    merge_polish_wfn,
    read_affixes,
    read_links,
    write_wfn_deferred,
)
from polmorfex.pipeline.polish_wfn.types import (
    Derivations,
)

__all__ = [
    "AFFIX_LISTS",
    "COLUMNS",
    "MEMBER",
    "MIN_PL_ONLY_LENGTH",
    "NEGATION",
    "SAMPLE_MODULUS",
    "UNKNOWN_POS",
    "Derivations",
    "affix_of",
    "merge_polish_wfn",
    "read_affixes",
    "read_links",
    "write_wfn_deferred",
]
