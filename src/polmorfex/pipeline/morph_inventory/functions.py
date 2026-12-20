"""Functions of the ``morph_inventory`` stage."""

import heapq
import time
from collections import defaultdict, deque
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    prepare_output_dir,
    read_column_set,
    read_columns,
    read_tsv_header,
    require_order,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    AMBIGUOUS_FILENAME,
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    COMPOUNDS_O_FILENAME,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    IDENTITY_FORMS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONAL_SEG_DIRNAME,
    INFLECTIONS_FILENAME,
    LEMMAS_FILENAME,
    MORPH_INVENTORY_DIRNAME,
    NO_CUT_FILENAME,
    PARSED_SOURCES_DIRNAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
    TYPED_SEGMENTS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
    WORD_MORPHS_FILENAME,
    WORD_RELATIONS_DIRNAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    mask_from_csv,
    mask_from_flags,
    public_source_mask,
)
from polmorfex.pipeline.manual_segmentations import (
    boundary_tables,
    read_annotations,
    write_manual_segmentations,
)
from polmorfex.pipeline.morph_stats import (
    DerivationalSplits,
    DerivPosIndex,
    MorphCollector,
    MorphPiece,
    TypedSpan,
    WordRecord,
    build_lemma_spans,
    clip_spans,
)
from polmorfex.pipeline.typed_segments import iter_typed_segments
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import (
        Heuristic,
        IdentityMeta,
        InflMeta,
    )
from polmorfex.pipeline.morph_inventory.constants import (
    EMPTY_ID,
    EMPTY_INFL,
    WORD_MORPHS_COLUMNS,
)
from polmorfex.pipeline.morph_inventory.dataclasses import (
    InflSegRow,
    MorphInventoryOptions,
    MorphInventoryResult,
    StreamAudit,
    UpstreamContext,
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


def load_cut_masks(
    derivations_seg_dir: Path, compounds_dir: Path
) -> dict[str, int]:
    """Map the segmented words to the sources of their cut."""
    masks: defaultdict[str, int] = defaultdict(int)
    for path in (
        derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME,
        derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME,
        derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
        derivations_seg_dir / NO_CUT_FILENAME,
        compounds_dir / COMPOUNDS_O_FILENAME,
    ):
        if path.is_file():
            for word, listed in read_columns(path, ("word", "sources")):
                masks[word] |= mask_from_csv(listed)
    return dict(masks)


def load_derivations_and_compounds(
    derivations_seg_dir: Path,
    compounds_dir: Path,
    audit: StreamAudit | None = None,
) -> tuple[
    DerivationalSplits,
    set[str],
    dict[str, tuple[str, str, str]],
    dict[str, tuple[TypedSpan, ...]],
]:
    """Load the derivational splits, compounds and compound spans."""
    audit = audit or StreamAudit()
    prefix = read_split_map(
        derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME, audit
    )
    suffix = read_split_map(
        derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME, audit
    )
    prefix_suffix = read_split_map(
        derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME, audit
    )
    deriv_splits = DerivationalSplits(prefix, suffix, prefix_suffix)
    nocut_path = derivations_seg_dir / NO_CUT_FILENAME
    no_cut_words = (
        read_column_set(nocut_path, "word") if nocut_path.is_file() else set()
    )
    comp_path = compounds_dir / COMPOUNDS_O_FILENAME
    compounds: dict[str, tuple[str, str, str]] = {}
    if comp_path.is_file():
        for row in read_columns(
            comp_path, ("word", "before", "chain", "after")
        ):
            put_once(
                compounds, row[0], (row[1], row[2], row[3]), audit, "compounds"
            )
    segmented_words = (
        set(prefix) | set(suffix) | set(prefix_suffix) | set(compounds)
    )
    lemma_spans = {
        word: build_lemma_spans(word, deriv_splits, compounds)
        for word in segmented_words
    }
    return deriv_splits, no_cut_words, compounds, lemma_spans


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
    dict[str, tuple[str, str, str]],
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
    compounds: dict[str, tuple[str, str, str]] = {}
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
        word: build_lemma_spans(word, deriv_splits, compounds)
        for word in segmented_words
    }
    return deriv_splits, no_cut_words, compounds, lemma_spans, dict(cut_masks)


def load_upstream_context(opts: MorphInventoryOptions) -> UpstreamContext:
    """Load what the inventory needs from the earlier stages."""
    audit = StreamAudit()
    base_lemma_masks = load_base_lemma_masks(opts.base_lemmas_dir, audit)
    identity_meta = load_identity_meta(opts.word_relations_dir, audit)
    deriv_sources, deriv_pos, word_target_pos = load_deriv_meta(
        opts.word_relations_dir
    )
    (
        deriv_splits,
        no_cut_words,
        compounds,
        lemma_spans,
        cut_masks,
    ) = load_derivations_compounds_and_masks(
        opts.derivations_seg_dir, opts.compounds_dir, audit
    )
    return UpstreamContext(
        base_lemma_masks=base_lemma_masks,
        identity_meta=identity_meta,
        deriv_sources=deriv_sources,
        deriv_pos=deriv_pos,
        word_target_pos=word_target_pos,
        deriv_splits=deriv_splits,
        no_cut_words=no_cut_words,
        compounds=compounds,
        lemma_spans=lemma_spans,
        cut_masks=cut_masks,
        audit=audit,
    )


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
) -> Iterator[tuple[tuple[str, str], InflMeta]]:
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


def lookup_pos(
    word: str,
    base_lemma: str,
    ctx: UpstreamContext,
) -> str:
    """Return the part of speech of ``base_lemma`` from the context."""
    target = word if word == base_lemma else base_lemma
    id_pos = ctx.identity_meta.get(target, EMPTY_ID)[1]
    return id_pos or ctx.word_target_pos.get(target, "")


def classify_propagated(
    clipped: list[MorphPiece],
    lemma: str,
    ctx: UpstreamContext,
) -> str:
    """Return the analysis source of a propagated inflection."""
    if len(clipped) <= 1:
        return "03d_inflection"
    if lemma in ctx.compounds and any(
        piece.role == "interfix" for piece in clipped
    ):
        return "03d_propagated_compound"
    has_prefix = any(piece.role == "prefix" for piece in clipped)
    has_suffix = any(piece.role == "suffix" for piece in clipped)
    if has_prefix and has_suffix:
        return "03d_propagated_prefix_suffix"
    if has_prefix:
        return "03d_propagated_prefix"
    return "03d_propagated_suffix"


def iter_infl_rows(path: Path) -> Iterator[InflSegRow]:
    """Yield the rows of an inflectional segmentation table."""
    has_clitics = "clitics" in read_tsv_header(path)
    base_cols = ("word", "base_lemma", "prefix", "stem", "separator", "ending")
    columns: tuple[str, ...] = (
        (*base_cols, "clitics") if has_clitics else base_cols
    )
    for row in read_columns(path, columns):
        yield InflSegRow(
            word=row[0],
            lemma=row[1],
            prefix=row[2],
            stem=row[3],
            separator=row[4],
            ending=row[5],
            clitics_col=row[6] if has_clitics else "",
        )


def assemble_inflection_pieces(
    row: InflSegRow,
    ctx: UpstreamContext,
    *,
    proper: bool,
) -> tuple[tuple[MorphPiece, ...], str]:
    """Build the morph pieces of an inflection row."""
    pieces: list[MorphPiece] = []
    if row.prefix:
        pieces.append(
            MorphPiece(morph=row.prefix, role="prefix", origin="inflectional")
        )
    if proper:
        pieces.append(MorphPiece(morph=row.stem, role="stem"))
        analysis_source = "03d_proper_inflection"
    else:
        spans = ctx.lemma_spans.get(row.lemma)
        if spans is not None:
            clipped = clip_spans(row.stem, spans, propagated=True)
            analysis_source = classify_propagated(clipped, row.lemma, ctx)
            pieces.extend(clipped)
        else:
            pieces.append(MorphPiece(morph=row.stem, role="stem"))
            analysis_source = "03d_inflection"
    if row.separator:
        pieces.append(MorphPiece(morph=row.separator, role="separator"))
    if row.ending:
        pieces.append(MorphPiece(morph=row.ending, role="ending"))
    if row.clitics_col:
        pieces.extend(
            MorphPiece(morph=clitic, role="clitic")
            for clitic in row.clitics_col.split(MORPH_SEPARATOR)
            if clitic
        )
    return tuple(pieces), analysis_source


def check_lemma(
    row: InflSegRow, ctx: UpstreamContext, *, proper: bool
) -> None:
    """Count the rows of lemmas that Stage 03a does not list."""
    if not proper and row.lemma not in ctx.base_lemma_masks:
        ctx.audit.note("lemma_not_in_base_lemmas", row.lemma)
    if row.word == row.lemma and row.word not in ctx.identity_meta:
        ctx.audit.note("missing_identity_form", row.word)


def iter_inflection_stream(
    word_relations_dir: Path,
    inflections_seg_dir: Path,
    ctx: UpstreamContext,
    *,
    proper: bool,
) -> Iterator[WordRecord]:
    """Yield the word records of the inflection tables."""
    seg_name = (
        PROPER_INFLECTION_SEGMENTATIONS_FILENAME
        if proper
        else INFLECTION_SEGMENTATIONS_FILENAME
    )
    rel_name = (
        PROPER_NAME_INFLECTIONS_FILENAME if proper else INFLECTIONS_FILENAME
    )
    path = inflections_seg_dir / seg_name
    if not path.is_file():
        return
    infl_iter = require_order(
        iter_relation_infl_meta(word_relations_dir / rel_name),
        lambda item: item[0],
        rel_name,
    )
    current_infl = next(infl_iter, None)
    missing = (
        "missing_proper_inflection_row"
        if proper
        else ("missing_inflection_row")
    )

    rows = require_order(
        iter_infl_rows(path), lambda row: (row.word, row.lemma), seg_name
    )
    for row in rows:
        is_citation = row.word == row.lemma
        facts: list[int] = []
        check_lemma(row, ctx, proper=proper)
        if is_citation:
            id_mask, _, freq, tags = ctx.identity_meta.get(row.word, EMPTY_ID)
            if id_mask:
                facts.append(id_mask)
            mask = (
                id_mask
                if proper
                else id_mask | ctx.deriv_sources.get(row.word, 0)
            )
        else:
            key = (row.word, row.lemma)
            while current_infl is not None and current_infl[0] < key:
                current_infl = next(infl_iter, None)
            found = current_infl is not None and current_infl[0] == key
            if not found:
                ctx.audit.note(missing, f"{row.word}/{row.lemma}")
            mask, freq, tags = (
                current_infl[1]
                if current_infl is not None and found
                else EMPTY_INFL
            )
            if mask:
                facts.append(mask)
        if not proper and row.lemma in ctx.lemma_spans:
            facts.append(ctx.cut_masks.get(row.lemma, 0))

        pieces, analysis_source = assemble_inflection_pieces(
            row, ctx, proper=proper
        )
        yield WordRecord(
            word=row.word,
            base_lemma=row.lemma,
            pieces=pieces,
            analysis_source=analysis_source,
            is_citation=is_citation,
            pos="proper" if proper else lookup_pos(row.word, row.lemma, ctx),
            source_mask=mask,
            nkjp1m_freq=freq,
            tags=tags,
            zero_ending=not row.ending,
            has_infl_prefix=bool(row.prefix),
            facts=tuple(facts),
        )
    # What the join did not need must still be in order.
    deque(infl_iter, maxlen=0)


def iter_adverbs(
    inflections_seg_dir: Path,
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Yield the word records of the adverb segmentations."""
    path = inflections_seg_dir / ADVERB_SEGMENTATIONS_FILENAME
    if not path.is_file():
        return
    for word, base_adj, prefix, stem, suffix in read_columns(
        path, ("word", "base_adj", "prefix", "stem", "suffix")
    ):
        pieces: list[MorphPiece] = []
        if prefix:
            pieces.append(
                MorphPiece(morph=prefix, role="prefix", origin="inflectional")
            )
        spans = ctx.lemma_spans.get(base_adj)
        if spans is not None:
            clipped = clip_spans(stem, spans, propagated=True)
            analysis_source = (
                "03d_adverb_propagated" if len(clipped) > 1 else "03d_adverb"
            )
            pieces.extend(clipped)
        else:
            pieces.append(MorphPiece(morph=stem, role="stem"))
            analysis_source = "03d_adverb"
        pieces.append(
            MorphPiece(
                morph=suffix,
                role="suffix",
                origin="adverbial",
                canonical=suffix,
            )
        )
        id_mask, id_pos, freq, tags = ctx.identity_meta.get(word, EMPTY_ID)
        yield WordRecord(
            word=word,
            base_lemma=base_adj,
            pieces=tuple(pieces),
            analysis_source=analysis_source,
            is_citation=False,
            pos=id_pos or "R",
            source_mask=id_mask | ctx.base_lemma_masks.get(word, 0),
            nkjp1m_freq=freq,
            tags=tags,
            has_infl_prefix=bool(prefix),
            facts=(
                *((id_mask,) if id_mask else ()),
                *(
                    (ctx.cut_masks.get(base_adj, 0),)
                    if spans is not None
                    else ()
                ),
            ),
        )


def iter_uninflected(
    inflections_seg_dir: Path,
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Yield the word records of the uninflected words."""
    path = inflections_seg_dir / UNINFLECTED_WORDS_FILENAME
    if not path.is_file():
        return
    for word, pos in read_columns(path, ("word", "pos")):
        id_mask, _, freq, tags = ctx.identity_meta.get(word, EMPTY_ID)
        yield WordRecord(
            word=word,
            base_lemma=word,
            pieces=(MorphPiece(morph=word, role="stem"),),
            analysis_source="03d_uninflected",
            is_citation=True,
            pos="" if pos == EMPTY_CELL else pos,
            source_mask=id_mask | ctx.base_lemma_masks.get(word, 0),
            nkjp1m_freq=freq,
            tags=tags,
        )


def iter_deriv_and_compound_only(
    words: list[str],
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Yield records of words known only from derivation."""
    for word in words:
        spans = ctx.lemma_spans.get(word)
        if word in ctx.compounds and spans is not None:
            analysis_source = "03c_compound"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        elif word in ctx.deriv_splits.prefix_suffix and spans is not None:
            analysis_source = "03b_prefix_suffix"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        elif word in ctx.deriv_splits.prefix and spans is not None:
            analysis_source = "03b_prefix"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        elif word in ctx.deriv_splits.suffix and spans is not None:
            analysis_source = "03b_suffix"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        else:
            analysis_source = "03b_no_cut"
            pieces = (MorphPiece(morph=word, role="stem"),)

        id_mask, _, freq, tags = ctx.identity_meta.get(word, EMPTY_ID)
        mask = (
            id_mask
            | ctx.deriv_sources.get(word, 0)
            | ctx.base_lemma_masks.get(word, 0)
        )
        yield WordRecord(
            word=word,
            base_lemma=word,
            pieces=pieces,
            analysis_source=analysis_source,
            is_citation=True,
            pos=lookup_pos(word, word, ctx),
            source_mask=mask,
            nkjp1m_freq=freq,
            tags=tags,
            facts=(ctx.cut_masks.get(word, 0),),
        )


def upstream_digests(
    opts: MorphInventoryOptions,
) -> dict[str, dict[str, object]]:
    """Return the digests of the upstream tables the inventory used."""
    inputs: list[tuple[str, Path]] = [
        (
            f"{BASE_LEMMAS_DIRNAME}/{LEMMAS_FILENAME}",
            opts.base_lemmas_dir / LEMMAS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{INFLECTIONS_FILENAME}",
            opts.word_relations_dir / INFLECTIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{PROPER_NAME_INFLECTIONS_FILENAME}",
            opts.word_relations_dir / PROPER_NAME_INFLECTIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{IDENTITY_FORMS_FILENAME}",
            opts.word_relations_dir / IDENTITY_FORMS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{DERIVATIONS_FILENAME}",
            opts.word_relations_dir / DERIVATIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{AMBIGUOUS_FILENAME}",
            opts.word_relations_dir / AMBIGUOUS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{PREFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{SUFFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{PREFIX_SUFFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{NO_CUT_FILENAME}",
            opts.derivations_seg_dir / NO_CUT_FILENAME,
        ),
        (
            f"{COMPOUNDS_DIRNAME}/{COMPOUNDS_O_FILENAME}",
            opts.compounds_dir / COMPOUNDS_O_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{INFLECTION_SEGMENTATIONS_FILENAME}",
            opts.inflections_seg_dir / INFLECTION_SEGMENTATIONS_FILENAME,
        ),
        (
            (
                f"{INFLECTIONAL_SEG_DIRNAME}/"
                f"{PROPER_INFLECTION_SEGMENTATIONS_FILENAME}"
            ),
            opts.inflections_seg_dir
            / PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{ADVERB_SEGMENTATIONS_FILENAME}",
            opts.inflections_seg_dir / ADVERB_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{UNINFLECTED_WORDS_FILENAME}",
            opts.inflections_seg_dir / UNINFLECTED_WORDS_FILENAME,
        ),
    ]
    if opts.parsed_sources_dir is not None:
        inputs.extend(
            (f"{PARSED_SOURCES_DIRNAME}/{source}/{path.name}", path)
            for source, path in boundary_tables(
                opts.parsed_sources_dir
            ).items()
        )
    return {
        label: {
            "bytes": path.stat().st_size,
            "sha256": compute_sha256(path),
        }
        for label, path in inputs
        if path.is_file()
    }


def merge_word_streams(
    streams: Iterable[Iterator[WordRecord]],
) -> Iterator[WordRecord]:
    """Merge sorted ``WordRecord`` streams and validate their order."""
    return require_order(
        heapq.merge(
            *streams,
            key=lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
        ),
        lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
        "merged word records",
    )


def iter_typed_segment_records(
    typed_path: Path,
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Yield ``WordRecord`` items directly from Stage 03d Parquet."""
    for row in iter_typed_segments(typed_path):
        source = row.analysis_source
        if source == "03d_uninflected":
            mask = row.source_mask | ctx.base_lemma_masks.get(row.word, 0)
            yield WordRecord(
                word=row.word,
                base_lemma=row.base_lemma,
                pieces=row.segments,
                analysis_source=source,
                is_citation=True,
                pos=row.pos,
                source_mask=mask,
                nkjp1m_freq=row.nkjp1m_freq,
                tags=row.tags,
            )
            continue
        if source in {"03d_adverb", "03d_adverb_propagated"}:
            mask = row.source_mask | ctx.base_lemma_masks.get(row.word, 0)
            adv_facts = (
                *((row.source_mask,) if row.source_mask else ()),
                *(
                    (ctx.cut_masks.get(row.base_lemma, 0),)
                    if row.base_lemma in ctx.lemma_spans
                    else ()
                ),
            )
            yield WordRecord(
                word=row.word,
                base_lemma=row.base_lemma,
                pieces=row.segments,
                analysis_source=source,
                is_citation=False,
                pos=row.pos,
                source_mask=mask,
                nkjp1m_freq=row.nkjp1m_freq,
                tags=row.tags,
                has_infl_prefix=row.has_infl_prefix,
                facts=adv_facts,
            )
            continue
        if not row.proper and row.base_lemma not in ctx.base_lemma_masks:
            ctx.audit.note("lemma_not_in_base_lemmas", row.base_lemma)
        if row.is_citation and row.word not in ctx.identity_meta:
            ctx.audit.note("missing_identity_form", row.word)
        facts: list[int] = [row.source_mask] if row.source_mask else []
        if not row.proper and row.base_lemma in ctx.lemma_spans:
            facts.append(ctx.cut_masks.get(row.base_lemma, 0))
        mask = (
            row.source_mask | ctx.deriv_sources.get(row.word, 0)
            if row.is_citation and not row.proper
            else row.source_mask
        )
        pos = (
            row.pos
            if row.pos or row.proper
            else ctx.word_target_pos.get(row.base_lemma, "")
        )
        yield WordRecord(
            word=row.word,
            base_lemma=row.base_lemma,
            pieces=row.segments,
            analysis_source=source,
            is_citation=row.is_citation,
            pos=pos,
            source_mask=mask,
            nkjp1m_freq=row.nkjp1m_freq,
            tags=row.tags,
            zero_ending=row.zero_ending,
            has_infl_prefix=row.has_infl_prefix,
            facts=tuple(facts),
        )


def iter_with_deriv_fallback(
    primary: Iterator[WordRecord],
    deriv_compound_words: set[str],
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Merge ``primary`` with unseen deriv/compound words once."""
    if not deriv_compound_words:
        yield from primary
        return
    sorted_deriv = sorted(deriv_compound_words)
    seen: set[str] = set()
    idx = 0
    total = len(sorted_deriv)
    for rec in primary:
        while idx < total and sorted_deriv[idx] < rec.word:
            word = sorted_deriv[idx]
            idx += 1
            if word not in seen:
                yield from iter_deriv_and_compound_only([word], ctx)
        if rec.word in deriv_compound_words:
            seen.add(rec.word)
        yield rec
    while idx < total:
        word = sorted_deriv[idx]
        idx += 1
        if word not in seen:
            yield from iter_deriv_and_compound_only([word], ctx)


def iter_merged_word_records(
    opts: MorphInventoryOptions,
    ctx: UpstreamContext,
    deriv_compound_only: list[str],
) -> Iterator[WordRecord]:
    """Yield all Stage 04 ``WordRecord`` items in canonical order."""
    typed_path = opts.inflections_seg_dir / TYPED_SEGMENTS_FILENAME
    if typed_path.is_file():
        primary = require_order(
            iter_typed_segment_records(typed_path, ctx),
            lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
            TYPED_SEGMENTS_FILENAME,
        )
        return iter_with_deriv_fallback(primary, set(deriv_compound_only), ctx)
    streams = (
        iter_inflection_stream(
            opts.word_relations_dir,
            opts.inflections_seg_dir,
            ctx,
            proper=False,
        ),
        iter_inflection_stream(
            opts.word_relations_dir,
            opts.inflections_seg_dir,
            ctx,
            proper=True,
        ),
        iter_adverbs(opts.inflections_seg_dir, ctx),
        iter_uninflected(opts.inflections_seg_dir, ctx),
    )
    primary = merge_word_streams(streams)
    return iter_with_deriv_fallback(primary, set(deriv_compound_only), ctx)


def stream_word_morphs(
    opts: MorphInventoryOptions,
    ctx: UpstreamContext,
    collector: MorphCollector,
    deriv_compound_only: list[str],
    watched: Heuristic,
) -> dict[str, object]:
    """Write the word-to-morph table and feed the collector."""
    out = opts.output_dir
    merged = iter_merged_word_records(opts, ctx, deriv_compound_only)
    public = collector.public_sources

    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (
                out / WORD_MORPHS_FILENAME,
                sample_path_of(out / WORD_MORPHS_FILENAME),
            ),
            WORD_MORPHS_COLUMNS,
            public_sources=collector.public_sources,
        )
        for rec in merged:
            morphs = rec.morphs_str()
            types = rec.types_str()
            shown_mask = rec.shown_mask(public)
            collector.record(
                rec, morphs=morphs, types=types, shown_mask=shown_mask
            )
            shown = shown_mask != 0
            if morphs.replace(MORPH_SEPARATOR, "") != rec.word:
                ctx.audit.note(
                    "surface_differs_from_word",
                    f"{rec.word}={morphs}",
                )
            if rec.word in watched:
                watched[rec.word].append((morphs, rec.analysis_source, shown))
            sampled = in_canary_sample(rec.word, opts.word_sample_modulus)
            row = rec.as_tsv_tuple(morphs=morphs, types=types)
            if shown:
                writer.write(row, sampled=sampled)
            else:
                # A fact of a closed source stays out of the sample.
                writer.write_public(row, None, sampled=sampled)
    return writer.summary(out)


@atomic_stage(MorphInventoryOptions)
def build_morph_inventory(
    options: MorphInventoryOptions | None = None,
) -> MorphInventoryResult:
    """Build unified word decompositions and morph inventories."""
    t0 = time.perf_counter()
    opts = options if options is not None else MorphInventoryOptions()
    out = opts.output_dir
    summary_path = prepare_output_dir(out)

    ctx = load_upstream_context(opts)
    deriv_compound_words = (
        set(ctx.deriv_splits.prefix)
        | set(ctx.deriv_splits.suffix)
        | set(ctx.deriv_splits.prefix_suffix)
        | ctx.no_cut_words
        | set(ctx.compounds)
    )
    deriv_compound_only = sorted(deriv_compound_words)

    public_sources = public_source_mask(opts.sources_dir)
    collector = MorphCollector(
        set(ctx.base_lemma_masks), ctx.deriv_pos, public_sources
    )
    annotations = (
        []
        if opts.parsed_sources_dir is None
        else read_annotations(opts.parsed_sources_dir)
    )
    watched: Heuristic = {item.word.lower(): [] for item in annotations}
    word_morphs_summary = stream_word_morphs(
        opts, ctx, collector, deriv_compound_only, watched
    )
    tables_extra: dict[str, object] = {}
    manual: dict[str, object] = {"requested": False}
    if opts.parsed_sources_dir is not None:
        tables_extra["manual_segmentations"], manual = (
            write_manual_segmentations(
                out, annotations, watched, public_sources
            )
        )
    written = collector.write_morph_tables(out, opts.stem_sample_modulus)

    summary = {
        "stage": MORPH_INVENTORY_DIRNAME,
        "description": (
            "Unified typed word-to-morph decompositions across all active "
            "Stages 03b, 03c, and 03d outputs (including proper names, "
            "agglutinative verb clitics, NKJP1M frequencies, and full "
            "grammatical tags), plus rich per-morph-type inventories."
        ),
        "upstream_inputs": upstream_digests(opts),
        "pipeline_coverage": collector.coverage_summary(),
        "manual_segmentations": manual,
        "integrity": ctx.audit.summary(),
        "morph_inventory": written.inventory,
        "tables": {
            "word_morphs": word_morphs_summary,
            **tables_extra,
            **written.tables,
        },
    }
    write_summary_yaml(summary_path, summary)

    return MorphInventoryResult(
        word_morphs_path=out / WORD_MORPHS_FILENAME,
        prefixes_path=out / "prefixes.tsv",
        suffixes_path=out / "suffixes.tsv",
        interfixes_path=out / "interfixes.tsv",
        separators_path=out / "separators.tsv",
        clitics_path=out / "clitics.tsv",
        endings_path=out / "endings.tsv",
        stems_path=out / "stems.tsv",
        morph_roles_path=out / "morph_roles.tsv",
        summary_path=summary_path,
        word_rows=collector.coverage.total_rows,
        unique_words=collector.coverage.unique_words,
        dual_analysis_words=collector.coverage.dual_analysis_words,
        prefixes=len(collector.stats.prefixes),
        suffixes=len(collector.stats.suffixes),
        interfixes=len(collector.stats.interfixes),
        separators=len(collector.stats.separators),
        clitics=len(collector.stats.clitics),
        endings=len(collector.stats.endings),
        stems=len(collector.stats.stems),
        multi_role_morphs=written.multi_role_morphs,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
