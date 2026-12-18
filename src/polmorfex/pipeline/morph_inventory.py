"""Unified word-to-morph decompositions and morph inventories."""

import heapq
import time
from collections import defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import (
    SampledTsvWriter,
    prepare_output_dir,
    read_column_set,
    read_columns,
    read_key_value_map,
    read_tsv_header,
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
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_MORPH_INVENTORY_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    IDENTITY_FORMS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONAL_SEG_DIRNAME,
    INFLECTIONS_FILENAME,
    LEMMAS_FILENAME,
    MORPH_INVENTORY_DIRNAME,
    NO_CUT_FILENAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
    WORD_MORPHS_FILENAME,
    WORD_RELATIONS_DIRNAME,
)
from polmorfex.core.sampling import in_pair_sample
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    mask_from_csv,
    mask_from_flags,
    public_source_mask,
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
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

DEFAULT_WORD_SAMPLE_MODULUS = 1500
DEFAULT_STEM_SAMPLE_MODULUS = 100

WORD_MORPHS_COLUMNS = [
    "word",
    "base_lemma",
    "morphs",
    "morph_types",
    "morph_count",
    "analysis_source",
    "is_citation_form",
    "pos",
    "sources",
    "nkjp1m_freq",
    "tags",
]

type _IdentityMeta = tuple[int, str, int, str]
type _InflMeta = tuple[int, int, str]
_EMPTY_ID: _IdentityMeta = (0, "", 0, "")
_EMPTY_INFL: _InflMeta = (0, 0, "")


@dataclass(frozen=True, slots=True)
class MorphInventoryOptions:
    """Paths and sampling parameters for the morph inventory."""

    base_lemmas_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: Path = DEFAULT_COMPOUNDS_DIR
    inflections_seg_dir: Path = DEFAULT_INFLECTIONAL_SEG_DIR
    output_dir: Path = DEFAULT_MORPH_INVENTORY_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    word_sample_modulus: int = DEFAULT_WORD_SAMPLE_MODULUS
    stem_sample_modulus: int = DEFAULT_STEM_SAMPLE_MODULUS


@dataclass(frozen=True, slots=True)
class MorphInventoryResult:
    """Summary of a completed morph inventory build."""

    word_morphs_path: Path
    prefixes_path: Path
    suffixes_path: Path
    interfixes_path: Path
    separators_path: Path
    clitics_path: Path
    endings_path: Path
    stems_path: Path
    morph_roles_path: Path
    summary_path: Path
    word_rows: int
    unique_words: int
    dual_analysis_words: int
    prefixes: int
    suffixes: int
    interfixes: int
    separators: int
    clitics: int
    endings: int
    stems: int
    multi_role_morphs: int
    elapsed_seconds: float


@dataclass(slots=True)
class _UpstreamContext:
    base_lemma_masks: dict[str, int]
    identity_meta: dict[str, _IdentityMeta]
    deriv_sources: dict[str, int]
    deriv_pos: DerivPosIndex
    word_target_pos: dict[str, str]
    deriv_splits: DerivationalSplits
    no_cut_words: set[str]
    compounds: dict[str, tuple[str, str, str]]
    lemma_spans: dict[str, tuple[TypedSpan, ...]]


def _load_base_lemma_masks(base_lemmas_dir: Path) -> dict[str, int]:
    path = base_lemmas_dir / LEMMAS_FILENAME
    if not path.is_file():
        return {}
    cols = ("lemma", *(source.column for source in LEMMA_SOURCES))
    return {
        row[0]: mask_from_flags(row[1:], LEMMA_SOURCES)
        for row in read_columns(path, cols)
    }


def _clean_tags(raw: str) -> str:
    return "" if not raw or raw == EMPTY_CELL else raw


def _load_identity_meta(word_relations_dir: Path) -> dict[str, _IdentityMeta]:
    path = word_relations_dir / IDENTITY_FORMS_FILENAME
    if not path.is_file():
        return {}
    header = set(read_tsv_header(path))
    has_rich = {"nkjp1m_freq", "tags"} <= header
    flag_cols = tuple(source.column for source in INFLECTION_SOURCES)
    columns: tuple[str, ...] = (
        ("word", *flag_cols, "pos", "nkjp1m_freq", "tags")
        if has_rich
        else ("word", *flag_cols, "pos")
    )
    meta: dict[str, _IdentityMeta] = {}
    flag_end = 1 + len(flag_cols)
    for row in read_columns(path, columns):
        mask = mask_from_flags(row[1:flag_end], INFLECTION_SOURCES)
        pos = row[flag_end]
        freq = int(row[flag_end + 1]) if has_rich and row[flag_end + 1] else 0
        tags = _clean_tags(row[flag_end + 2]) if has_rich else ""
        meta[row[0]] = (mask, pos, freq, tags)
    return meta


def _load_deriv_meta(
    word_relations_dir: Path,
) -> tuple[dict[str, int], DerivPosIndex, dict[str, str]]:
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


def _read_split_map(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    return read_key_value_map(path, "word", "morphs")


def _load_derivations_and_compounds(
    derivations_seg_dir: Path,
    compounds_dir: Path,
) -> tuple[
    DerivationalSplits,
    set[str],
    dict[str, tuple[str, str, str]],
    dict[str, tuple[TypedSpan, ...]],
]:
    prefix = _read_split_map(
        derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME
    )
    suffix = _read_split_map(
        derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME
    )
    prefix_suffix = _read_split_map(
        derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME
    )
    deriv_splits = DerivationalSplits(prefix, suffix, prefix_suffix)
    nocut_path = derivations_seg_dir / NO_CUT_FILENAME
    no_cut_words = (
        read_column_set(nocut_path, "word") if nocut_path.is_file() else set()
    )
    comp_path = compounds_dir / COMPOUNDS_O_FILENAME
    compounds = (
        {
            row[0]: (row[1], row[2], row[3])
            for row in read_columns(
                comp_path, ("word", "before", "chain", "after")
            )
        }
        if comp_path.is_file()
        else {}
    )
    segmented_words = (
        set(prefix) | set(suffix) | set(prefix_suffix) | set(compounds)
    )
    lemma_spans = {
        word: build_lemma_spans(word, deriv_splits, compounds)
        for word in segmented_words
    }
    return deriv_splits, no_cut_words, compounds, lemma_spans


def _load_upstream_context(opts: MorphInventoryOptions) -> _UpstreamContext:
    base_lemma_masks = _load_base_lemma_masks(opts.base_lemmas_dir)
    identity_meta = _load_identity_meta(opts.word_relations_dir)
    deriv_sources, deriv_pos, word_target_pos = _load_deriv_meta(
        opts.word_relations_dir
    )
    (
        deriv_splits,
        no_cut_words,
        compounds,
        lemma_spans,
    ) = _load_derivations_and_compounds(
        opts.derivations_seg_dir, opts.compounds_dir
    )
    return _UpstreamContext(
        base_lemma_masks=base_lemma_masks,
        identity_meta=identity_meta,
        deriv_sources=deriv_sources,
        deriv_pos=deriv_pos,
        word_target_pos=word_target_pos,
        deriv_splits=deriv_splits,
        no_cut_words=no_cut_words,
        compounds=compounds,
        lemma_spans=lemma_spans,
    )


def _find_seen_deriv_in_infl(
    inflections_seg_dir: Path,
    deriv_words: set[str],
) -> set[str]:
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


def _iter_relation_infl_meta(
    path: Path,
) -> Iterator[tuple[tuple[str, str], _InflMeta]]:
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
        tags = _clean_tags(row[flag_end + 1]) if has_rich else ""
        yield (row[0], row[1]), (mask, freq, tags)


def _lookup_pos(
    word: str,
    base_lemma: str,
    ctx: _UpstreamContext,
) -> str:
    target = word if word == base_lemma else base_lemma
    id_pos = ctx.identity_meta.get(target, _EMPTY_ID)[1]
    return id_pos or ctx.word_target_pos.get(target, "")


def _classify_propagated(
    clipped: list[MorphPiece],
    lemma: str,
    ctx: _UpstreamContext,
) -> str:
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


@dataclass(frozen=True, slots=True)
class _InflSegRow:
    word: str
    lemma: str
    prefix: str
    stem: str
    separator: str
    ending: str
    clitics_col: str


def _iter_infl_rows(path: Path) -> Iterator[_InflSegRow]:
    has_clitics = "clitics" in read_tsv_header(path)
    base_cols = ("word", "base_lemma", "prefix", "stem", "separator", "ending")
    columns: tuple[str, ...] = (
        (*base_cols, "clitics") if has_clitics else base_cols
    )
    for row in read_columns(path, columns):
        yield _InflSegRow(
            word=row[0],
            lemma=row[1],
            prefix=row[2],
            stem=row[3],
            separator=row[4],
            ending=row[5],
            clitics_col=row[6] if has_clitics else "",
        )


def _assemble_inflection_pieces(
    row: _InflSegRow,
    ctx: _UpstreamContext,
    *,
    proper: bool,
) -> tuple[tuple[MorphPiece, ...], str]:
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
            analysis_source = _classify_propagated(clipped, row.lemma, ctx)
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


def _iter_inflection_stream(
    word_relations_dir: Path,
    inflections_seg_dir: Path,
    ctx: _UpstreamContext,
    *,
    proper: bool,
) -> Iterator[WordRecord]:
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
    infl_iter = _iter_relation_infl_meta(word_relations_dir / rel_name)
    current_infl = next(infl_iter, None)

    for row in _iter_infl_rows(path):
        is_citation = row.word == row.lemma
        if is_citation:
            id_mask, _, freq, tags = ctx.identity_meta.get(row.word, _EMPTY_ID)
            mask = (
                id_mask
                if proper
                else id_mask | ctx.deriv_sources.get(row.word, 0)
            )
        else:
            key = (row.word, row.lemma)
            while current_infl is not None and current_infl[0] < key:
                current_infl = next(infl_iter, None)
            mask, freq, tags = (
                current_infl[1]
                if current_infl is not None and current_infl[0] == key
                else _EMPTY_INFL
            )

        pieces, analysis_source = _assemble_inflection_pieces(
            row, ctx, proper=proper
        )
        yield WordRecord(
            word=row.word,
            base_lemma=row.lemma,
            pieces=pieces,
            analysis_source=analysis_source,
            is_citation=is_citation,
            pos="proper" if proper else _lookup_pos(row.word, row.lemma, ctx),
            source_mask=mask,
            nkjp1m_freq=freq,
            tags=tags,
            zero_ending=not row.ending,
            has_infl_prefix=bool(row.prefix),
        )


def _iter_adverbs(
    inflections_seg_dir: Path,
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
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
        id_mask, id_pos, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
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
        )


def _iter_uninflected(
    inflections_seg_dir: Path,
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
    path = inflections_seg_dir / UNINFLECTED_WORDS_FILENAME
    if not path.is_file():
        return
    for word, pos in read_columns(path, ("word", "pos")):
        id_mask, _, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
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


def _iter_deriv_and_compound_only(
    words: list[str],
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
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

        id_mask, _, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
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
            pos=_lookup_pos(word, word, ctx),
            source_mask=mask,
            nkjp1m_freq=freq,
            tags=tags,
        )


def _upstream_digests(
    opts: MorphInventoryOptions,
) -> dict[str, dict[str, object]]:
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
    return {
        label: {
            "bytes": path.stat().st_size,
            "sha256": compute_sha256(path),
        }
        for label, path in inputs
        if path.is_file()
    }


def _stream_word_morphs(
    opts: MorphInventoryOptions,
    ctx: _UpstreamContext,
    collector: MorphCollector,
    deriv_compound_only: list[str],
    public_sources: int,
) -> dict[str, object]:
    out = opts.output_dir
    streams = (
        _iter_inflection_stream(
            opts.word_relations_dir,
            opts.inflections_seg_dir,
            ctx,
            proper=False,
        ),
        _iter_inflection_stream(
            opts.word_relations_dir,
            opts.inflections_seg_dir,
            ctx,
            proper=True,
        ),
        _iter_adverbs(opts.inflections_seg_dir, ctx),
        _iter_uninflected(opts.inflections_seg_dir, ctx),
        _iter_deriv_and_compound_only(deriv_compound_only, ctx),
    )
    merged = heapq.merge(
        *streams,
        key=lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
    )

    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (
                out / WORD_MORPHS_FILENAME,
                sample_path_of(out / WORD_MORPHS_FILENAME),
            ),
            WORD_MORPHS_COLUMNS,
            public_sources=public_sources,
        )
        for rec in merged:
            collector.record(rec)
            writer.write(
                rec.as_tsv_tuple(),
                sampled=in_pair_sample(
                    rec.word, rec.base_lemma, opts.word_sample_modulus
                ),
            )
    return writer.summary(out)


def build_morph_inventory(
    options: MorphInventoryOptions | None = None,
) -> MorphInventoryResult:
    """Build unified word decompositions and morph inventories."""
    t0 = time.perf_counter()
    opts = options if options is not None else MorphInventoryOptions()
    out = opts.output_dir
    summary_path = prepare_output_dir(out)

    ctx = _load_upstream_context(opts)
    deriv_compound_words = (
        set(ctx.deriv_splits.prefix)
        | set(ctx.deriv_splits.suffix)
        | set(ctx.deriv_splits.prefix_suffix)
        | ctx.no_cut_words
        | set(ctx.compounds)
    )
    seen_in_infl = _find_seen_deriv_in_infl(
        opts.inflections_seg_dir, deriv_compound_words
    )
    deriv_compound_only = sorted(deriv_compound_words - seen_in_infl)

    public_sources = public_source_mask(opts.sources_dir)
    collector = MorphCollector(
        set(ctx.base_lemma_masks), ctx.deriv_pos, public_sources
    )
    word_morphs_summary = _stream_word_morphs(
        opts, ctx, collector, deriv_compound_only, public_sources
    )
    morph_tables, morph_inventory = collector.write_morph_tables(
        out, opts.stem_sample_modulus
    )

    summary = {
        "stage": MORPH_INVENTORY_DIRNAME,
        "description": (
            "Unified typed word-to-morph decompositions across all active "
            "Stages 03b, 03c, and 03d outputs (including proper names, "
            "agglutinative verb clitics, NKJP1M frequencies, and full "
            "grammatical tags), plus rich per-morph-type inventories."
        ),
        "upstream_inputs": _upstream_digests(opts),
        "pipeline_coverage": collector.coverage_summary(),
        "morph_inventory": morph_inventory,
        "tables": {"word_morphs": word_morphs_summary, **morph_tables},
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
        word_rows=collector.total_rows,
        unique_words=collector.unique_words,
        dual_analysis_words=collector.dual_analysis_words,
        prefixes=len(collector.prefixes),
        suffixes=len(collector.suffixes),
        interfixes=len(collector.interfixes),
        separators=len(collector.separators),
        clitics=len(collector.clitics),
        endings=len(collector.endings),
        stems=len(collector.stems),
        multi_role_morphs=collector.multi_role_morphs,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
