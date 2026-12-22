"""Loading functions of the ``morph_inventory`` stage."""

from collections import defaultdict
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import read_columns, read_tsv_header
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    AMBIGUOUS_FILENAME,
    COMPOUNDS_O_FILENAME,
    DERIVATIONS_FILENAME,
    IDENTITY_FORMS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    LEMMAS_FILENAME,
    NO_CUT_FILENAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
)
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    mask_from_csv,
    mask_from_flags,
)
from polmorfex.pipeline.morph_inventory.stream_audit import StreamAudit
from polmorfex.pipeline.morph_stats import (
    DerivationalSplits,
    DerivPosIndex,
    TypedSpan,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import (
        CompoundSplit,
        IdentityMeta,
        InflMeta,
    )


def put_once[V](
    target: dict[str, V],
    key: str,
    value: V,
    audit: StreamAudit,
    label: str,
) -> None:
    """Store ``value``, counting a key that an earlier row had."""
    if key in target:
        audit.note(f"duplicate_key:{label}", key)
    target[key] = value


def load_base_lemma_masks(
    base_lemmas_dir: Path, audit: StreamAudit | None = None
) -> dict[str, int]:
    """Map the lemmas to the source masks of the base-lemma table."""
    path = base_lemmas_dir / LEMMAS_FILENAME
    if not path.is_file():
        return {}
    audit = audit or StreamAudit()
    cols = ("lemma", *(source.column for source in LEMMA_SOURCES))
    masks: dict[str, int] = {}
    for row in read_columns(path, cols):
        mask = mask_from_flags(row[1:], LEMMA_SOURCES)
        put_once(masks, row[0], mask, audit, LEMMAS_FILENAME)
    return masks


def clean_tags(raw: str) -> str:
    """Return ``raw`` tags, or nothing for an empty cell."""
    return "" if not raw or raw == EMPTY_CELL else raw


def load_identity_meta(
    word_relations_dir: Path, audit: StreamAudit | None = None
) -> dict[str, IdentityMeta]:
    """Load the metadata of the identity forms by word."""
    path = word_relations_dir / IDENTITY_FORMS_FILENAME
    if not path.is_file():
        return {}
    audit = audit or StreamAudit()
    header = set(read_tsv_header(path))
    has_rich = {"nkjp1m_freq", "tags"} <= header
    flag_cols = tuple(source.column for source in INFLECTION_SOURCES)
    columns: tuple[str, ...] = (
        ("word", *flag_cols, "pos", "nkjp1m_freq", "tags")
        if has_rich
        else ("word", *flag_cols, "pos")
    )
    meta: dict[str, IdentityMeta] = {}
    flag_end = 1 + len(flag_cols)
    for row in read_columns(path, columns):
        mask = mask_from_flags(row[1:flag_end], INFLECTION_SOURCES)
        pos = row[flag_end]
        freq = int(row[flag_end + 1]) if has_rich and row[flag_end + 1] else 0
        tags = clean_tags(row[flag_end + 2]) if has_rich else ""
        put_once(meta, row[0], (mask, pos, freq, tags), audit, path.name)
    return meta


def load_deriv_meta(
    word_relations_dir: Path,
) -> tuple[dict[str, int], DerivPosIndex, dict[str, str]]:
    """Load derivation sources and target parts of speech."""
    sources: defaultdict[str, int] = defaultdict(int)
    src_pos: defaultdict[str, set[str]] = defaultdict(set)
    tgt_pos: defaultdict[str, set[str]] = defaultdict(set)

    deriv_path = word_relations_dir / DERIVATIONS_FILENAME
    if deriv_path.is_file():
        for word, s_pos, t_pos, src_csv in read_columns(
            deriv_path, ("word", "source_pos", "target_pos", "sources")
        ):
            sources[word] |= mask_from_csv(src_csv)
            if s_pos:
                src_pos[word].update(s_pos.split(","))
            if t_pos:
                tgt_pos[word].update(t_pos.split(","))

    ambig_path = word_relations_dir / AMBIGUOUS_FILENAME
    if ambig_path.is_file():
        for word, s_pos, t_pos, infl_src, deriv_src in read_columns(
            ambig_path,
            (
                "word",
                "source_pos",
                "target_pos",
                "inflection_sources",
                "derivation_sources",
            ),
        ):
            sources[word] |= mask_from_csv(infl_src) | mask_from_csv(deriv_src)
            if s_pos:
                src_pos[word].update(s_pos.split(","))
            if t_pos:
                tgt_pos[word].update(t_pos.split(","))

    word_target_pos = {
        word: ",".join(sorted(tags)) for word, tags in tgt_pos.items() if tags
    }
    return (
        dict(sources),
        DerivPosIndex(dict(src_pos), dict(tgt_pos)),
        word_target_pos,
    )


def read_split_map(
    path: Path, audit: StreamAudit | None = None
) -> dict[str, str]:
    """Map each word of a segmentation table to its morphs."""
    if not path.is_file():
        return {}
    audit = audit or StreamAudit()
    splits: dict[str, str] = {}
    for word, morphs in read_columns(path, ("word", "morphs")):
        put_once(splits, word, morphs, audit, path.name)
    return splits


def read_splits_and_masks(
    path: Path,
    cut_masks: defaultdict[str, int],
    audit: StreamAudit,
) -> dict[str, str]:
    """Read word->morphs and accumulate source masks in one pass."""
    if not path.is_file():
        return {}
    splits: dict[str, str] = {}
    has_sources = "sources" in read_tsv_header(path)
    columns: tuple[str, ...] = (
        ("word", "morphs", "sources") if has_sources else ("word", "morphs")
    )
    for row in read_columns(path, columns):
        put_once(splits, row[0], row[1], audit, path.name)
        if has_sources:
            cut_masks[row[0]] |= mask_from_csv(row[2])
    return splits


def load_derivations_compounds_and_masks(
    derivations_seg_dir: Path,
    compounds_dir: Path,
    audit: StreamAudit | None = None,
) -> tuple[
    DerivationalSplits,
    set[str],
    dict[str, CompoundSplit],
    dict[str, tuple[TypedSpan, ...]],
    dict[str, int],
]:
    """Load derivational splits, compounds, spans, and masks once."""
    audit = audit or StreamAudit()
    cut_masks: defaultdict[str, int] = defaultdict(int)
    prefix = read_splits_and_masks(
        derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME, cut_masks, audit
    )
    suffix = read_splits_and_masks(
        derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME, cut_masks, audit
    )
    prefix_suffix = read_splits_and_masks(
        derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
        cut_masks,
        audit,
    )
    deriv_splits = DerivationalSplits(prefix, suffix, prefix_suffix)
    nocut_path = derivations_seg_dir / NO_CUT_FILENAME
    no_cut_words: set[str] = set()
    if nocut_path.is_file():
        has_src = "sources" in read_tsv_header(nocut_path)
        cols: tuple[str, ...] = ("word", "sources") if has_src else ("word",)
        for row in read_columns(nocut_path, cols):
            no_cut_words.add(row[0])
            if has_src:
                cut_masks[row[0]] |= mask_from_csv(row[1])
    comp_path = compounds_dir / COMPOUNDS_O_FILENAME
    compounds: dict[str, CompoundSplit] = {}
    if comp_path.is_file():
        has_src = "sources" in read_tsv_header(comp_path)
        cols = (
            ("word", "before", "chain", "after", "sources")
            if has_src
            else ("word", "before", "chain", "after")
        )
        for row in read_columns(comp_path, cols):
            put_once(
                compounds, row[0], (row[1], row[2], row[3]), audit, "compounds"
            )
            if has_src:
                cut_masks[row[0]] |= mask_from_csv(row[4])
    segmented_words = (
        set(prefix) | set(suffix) | set(prefix_suffix) | set(compounds)
    )
    lemma_spans = {
        word: deriv_splits.build_lemma_spans(word, compounds)
        for word in segmented_words
    }
    return deriv_splits, no_cut_words, compounds, lemma_spans, dict(cut_masks)


def find_seen_deriv_in_infl(
    inflections_seg_dir: Path,
    deriv_words: set[str],
) -> set[str]:
    """Find derived words that also have an inflection split."""
    seen: set[str] = set()
    if not deriv_words:
        return seen
    for filename in (
        INFLECTION_SEGMENTATIONS_FILENAME,
        PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
        ADVERB_SEGMENTATIONS_FILENAME,
        UNINFLECTED_WORDS_FILENAME,
    ):
        path = inflections_seg_dir / filename
        if not path.is_file():
            continue
        for (word,) in read_columns(path, ("word",)):
            if word in deriv_words:
                seen.add(word)
    return seen


def iter_relation_infl_meta(
    path: Path,
) -> Iterator[tuple[Pair, InflMeta]]:
    """Yield the metadata of the ``(word, lemma)`` inflection pairs."""
    if not path.is_file():
        return
    header = set(read_tsv_header(path))
    has_rich = {"nkjp1m_freq", "tags"} <= header
    flag_cols = tuple(source.column for source in INFLECTION_SOURCES)
    columns: tuple[str, ...] = (
        ("word", "base_lemma", *flag_cols, "nkjp1m_freq", "tags")
        if has_rich
        else ("word", "base_lemma", *flag_cols)
    )
    flag_end = 2 + len(flag_cols)
    for row in read_columns(path, columns):
        mask = mask_from_flags(row[2:flag_end], INFLECTION_SOURCES)
        freq = int(row[flag_end]) if has_rich and row[flag_end] else 0
        tags = clean_tags(row[flag_end + 1]) if has_rich else ""
        yield (row[0], row[1]), (mask, freq, tags)
