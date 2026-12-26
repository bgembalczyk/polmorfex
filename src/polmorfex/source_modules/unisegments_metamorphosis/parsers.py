"""Part of speech parsing of ``unisegments_metamorphosis``."""

from polmorfex.source_modules.unisegments_metamorphosis.constants import (
    UPOS,
)


def unisegments_pos(upos: str, count: int) -> list[str]:
    """Return the coarse POS of each of ``count`` lemmas of a form.

    UniSegments lists one UPOS per lemma (``VERB|AUX|AUX``). A single
    UPOS covers every lemma; any other number of them is ambiguous, so
    no lemma gets a POS.
    """
    tags = [UPOS.get(item, "") for item in upos.split("|")]
    if len(tags) == 1:
        return tags * count
    return tags if len(tags) == count else [""] * count
