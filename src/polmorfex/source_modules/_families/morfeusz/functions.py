"""Row helpers for the Morfeusz tab format."""

from typing import TYPE_CHECKING

from polmorfex.readers.base.constants import COMMON_NAME
from polmorfex.readers.base.inflection_meta import InflectionMeta
from polmorfex.readers.base.tags import (
    common_lemma_pos_flag,
    qualifier_meta,
    tag_pos_meta,
)
from polmorfex.source_modules._families.morfeusz.constants import (
    TAB_QUALIFIER_COL,
    TAB_SEMANTIC_COL,
    TAB_TAG_COL,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

__all__ = ["find_tab_data_offset", "iter_tab_rows", "tab_meta"]


def tab_meta(parts: list[str]) -> int:
    """Compute ``InflectionMeta`` flags for a Morfeusz tab row."""
    tag = parts[TAB_TAG_COL] if len(parts) > TAB_TAG_COL else ""
    meta = tag_pos_meta(tag)
    sem = (
        parts[TAB_SEMANTIC_COL].strip()
        if len(parts) > TAB_SEMANTIC_COL
        else ""
    )
    if not sem or COMMON_NAME in sem.split("|"):
        meta |= InflectionMeta.HAS_COMMON
        meta |= common_lemma_pos_flag(tag.split(":", 1)[0])
    else:
        meta |= InflectionMeta.HAS_PROPER
    qual = (
        parts[TAB_QUALIFIER_COL].strip()
        if len(parts) > TAB_QUALIFIER_COL
        else ""
    )
    meta |= qualifier_meta(qual)
    return int(meta)


def iter_tab_rows(lines_iter: Iterable[str]) -> Iterator[list[str]]:
    """Yield split data rows of a Morfeusz tab, skipping comments."""
    in_copyright = False
    for line in lines_iter:
        if line.startswith("#<COPYRIGHT>"):
            in_copyright = True
        elif line.startswith("#</COPYRIGHT>"):
            in_copyright = False
        elif not (in_copyright or line.startswith("#") or not line.strip()):
            yield line.split("\t")


def find_tab_data_offset(plain_path: Path) -> int:
    """Return byte offset of the first data row in a Morfeusz tab."""
    in_copyright = False
    offset = 0
    with plain_path.open("rb") as handle:
        while line := handle.readline():
            if line.startswith(b"#<COPYRIGHT>"):
                in_copyright = True
            elif line.startswith(b"#</COPYRIGHT>"):
                in_copyright = False
            elif not (
                in_copyright or line.startswith(b"#") or not line.strip()
            ):
                break
            offset = handle.tell()
    return offset
