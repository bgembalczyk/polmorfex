"""Line parsers of ``unisegments_metamorphosis``."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import InflectionMeta, Record, RichRecord
from polmorfex.readers.lexical.constants import UPOS

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


def parse_metamorphosis(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse UniSegments rows; lemmas are separated by ``|``."""
    for line in lines_iter:
        parts = line.split("\t")
        yield parts[0], parts[1].split("|")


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


def parse_metamorphosis_rich(
    lines_iter: Iterable[str],
) -> Iterator[RichRecord]:
    """Parse UniSegments rows with non-brev flag and empty tag."""
    flag = int(InflectionMeta.HAS_NON_BREV)
    for form, lemmas in parse_metamorphosis(lines_iter):
        yield form, lemmas, flag, ""
