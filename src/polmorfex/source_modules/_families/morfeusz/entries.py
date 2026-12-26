"""Entry builders for the Morfeusz tab-delimited rows."""

from polmorfex.core.types import Inflection
from polmorfex.readers.base import (
    COMMON_NAME,
    Entry,
    InflectionMeta,
    common_lemma_pos_flag,
    qualifier_meta,
    tag_pos_meta,
)
from polmorfex.source_modules._families.morfeusz.constants import (
    TAB_QUALIFIER_COL,
    TAB_SEMANTIC_COL,
    TAB_TAG_COL,
)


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


def tab_entry(parts: list[str]) -> Entry:
    """Normalize a single native Morfeusz data row."""
    form, lemma, tag, names, quals = (
        *(part.strip() for part in parts),
        "",
        "",
        "",
    )[:5]
    base, _, homonym = lemma.partition(":")
    category = "" if names == COMMON_NAME else names
    qualifiers = quals.replace(",", "|")
    return Entry(
        form,
        base,
        tag,
        category,
        qualifiers,
        inflection=Inflection(
            (parts[1].split(":", 1)[0],), tab_meta(parts), tag
        ),
        homonym=homonym,
        # Only where normalizing lost something: ``nazwa_pospolita``
        # is not the same as no category, ``a,b`` not as ``a|b``.
        source_category=names if names != category else "",
        source_qualifiers=quals if quals != qualifiers else "",
    )
