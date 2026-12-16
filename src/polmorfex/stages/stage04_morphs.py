"""Stage 04: unified word-to-morph decompositions and morph inventories.

Reads strictly backward from active (non-``deferred/``,
non-``linguistic/``) outputs of Stages 01, 02, 03a, 03b, and 03c:
- ``01_base_lemmas/lemmas.tsv``
- ``02_word_relations/{inflections,proper_name_inflections,
  identity_forms,derivations,ambiguous}.tsv``
- ``03a_segmentations/{prefix_segmentations,suffix_segmentations,
  prefix_suffix_segmentations,no_cut}.tsv``
- ``03b_words/compounds_o.tsv``
- ``03c_inflections/{inflection_segmentations,
  proper_inflection_segmentations,adverb_segmentations,
  uninflected_words}.tsv``

Produces:
- ``word_morphs.tsv`` (+ deterministic ``sample_word_morphs.tsv``):
  unified typed morph decompositions for every supported word across
  Stages 03a, 03b, and 03c, with NKJP1M frequencies and full tags.
- ``prefixes.tsv``, ``suffixes.tsv``, ``interfixes.tsv``,
  ``separators.tsv``, ``clitics.tsv``, ``endings.tsv``, ``stems.tsv``
  (+ ``sample_stems.tsv``), and ``morph_roles.tsv``: rich
  per-morph-type metadata tables.
- ``SUMMARY.yaml``: cross-stage coverage, morph inventory statistics,
  and SHA-256 hashes of all Stage 04 artifacts.
"""

import heapq
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.output import read_columns
from polmorfex.stages.sampling import in_pair_sample
from polmorfex.stages.stage01_base_lemmas import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE01_DIR,
)
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)
from polmorfex.stages.stage03a_segmentation import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03A_DIR,
)
from polmorfex.stages.stage03b_words import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03B_DIR,
)
from polmorfex.stages.stage03c_inflections import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03C_DIR,
)
from polmorfex.stages.stage04_stats import (
    EMPTY_CELL,
    DerivPosIndex,
    MorphCollector,
    MorphPiece,
    Stage03aSplits,
    TypedSpan,
    WordRecord,
    build_lemma_spans,
    clip_spans,
    source_mask_from_csv,
    source_mask_from_flags,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

DEFAULT_OUTPUT_DIR = Path("data/stages/04_morphs")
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
class Stage04Options:
    """Paths and sampling parameters for Stage 04."""

    stage01_dir: Path = DEFAULT_STAGE01_DIR
    stage02_dir: Path = DEFAULT_STAGE02_DIR
    stage03a_dir: Path = DEFAULT_STAGE03A_DIR
    stage03b_dir: Path = DEFAULT_STAGE03B_DIR
    stage03c_dir: Path = DEFAULT_STAGE03C_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    word_sample_modulus: int = DEFAULT_WORD_SAMPLE_MODULUS
    stem_sample_modulus: int = DEFAULT_STEM_SAMPLE_MODULUS


@dataclass(frozen=True, slots=True)
class Stage04Result:
    """Summary of a completed Stage 04 build."""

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
    stage01_masks: dict[str, int]
    identity_meta: dict[str, _IdentityMeta]
    deriv_sources: dict[str, int]
    deriv_pos: DerivPosIndex
    word_target_pos: dict[str, str]
    splits_03a: Stage03aSplits
    no_cut_03a: set[str]
    compounds_03b: dict[str, tuple[str, str, str]]
    lemma_spans: dict[str, tuple[TypedSpan, ...]]


def _load_stage01_masks(stage01_dir: Path) -> dict[str, int]:
    path = stage01_dir / "lemmas.tsv"
    if not path.is_file():
        return {}
    masks: dict[str, int] = {}
    for row in read_columns(
        path,
        (
            "lemma",
            "in_morphynet",
            "in_metamorphosis",
            "in_sgjp",
            "in_polimorf",
            "in_nkjp1m",
        ),
    ):
        masks[row[0]] = source_mask_from_flags(
            morphynet=row[1],
            metamorphosis=row[2],
            sgjp=row[3],
            polimorf=row[4],
            nkjp1m=row[5],
        )
    return masks


def _tsv_header(path: Path) -> set[str]:
    with path.open("r", encoding="utf-8") as handle:
        first = handle.readline().rstrip("\r\n")
    return set(first.split("\t")) if first else set()


def _clean_tags(raw: str) -> str:
    return "" if not raw or raw == EMPTY_CELL else raw


def _load_identity_meta(stage02_dir: Path) -> dict[str, _IdentityMeta]:
    path = stage02_dir / "identity_forms.tsv"
    if not path.is_file():
        return {}
    header = _tsv_header(path)
    has_rich = {"nkjp1m_freq", "tags"} <= header
    columns: tuple[str, ...] = (
        (
            "word",
            "in_metamorphosis",
            "in_sgjp",
            "in_polimorf",
            "in_nkjp1m",
            "pos",
            "nkjp1m_freq",
            "tags",
        )
        if has_rich
        else (
            "word",
            "in_metamorphosis",
            "in_sgjp",
            "in_polimorf",
            "in_nkjp1m",
            "pos",
        )
    )
    meta: dict[str, _IdentityMeta] = {}
    for row in read_columns(path, columns):
        mask = source_mask_from_flags(
            metamorphosis=row[1],
            sgjp=row[2],
            polimorf=row[3],
            nkjp1m=row[4],
        )
        freq = int(row[6]) if has_rich and row[6] else 0
        tags = _clean_tags(row[7]) if has_rich else ""
        meta[row[0]] = (mask, row[5], freq, tags)
    return meta


def _load_deriv_meta(
    stage02_dir: Path,
) -> tuple[dict[str, int], DerivPosIndex, dict[str, str]]:
    sources: defaultdict[str, int] = defaultdict(int)
    src_pos: defaultdict[str, set[str]] = defaultdict(set)
    tgt_pos: defaultdict[str, set[str]] = defaultdict(set)

    deriv_path = stage02_dir / "derivations.tsv"
    if deriv_path.is_file():
        for word, s_pos, t_pos, src_csv in read_columns(
            deriv_path, ("word", "source_pos", "target_pos", "sources")
        ):
            sources[word] |= source_mask_from_csv(src_csv)
            if s_pos:
                src_pos[word].update(s_pos.split(","))
            if t_pos:
                tgt_pos[word].update(t_pos.split(","))

    ambig_path = stage02_dir / "ambiguous.tsv"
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
            sources[word] |= source_mask_from_csv(infl_src)
            sources[word] |= source_mask_from_csv(deriv_src)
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


def _load_stage03ab(
    stage03a_dir: Path,
    stage03b_dir: Path,
) -> tuple[
    Stage03aSplits,
    set[str],
    dict[str, tuple[str, str, str]],
    dict[str, tuple[TypedSpan, ...]],
]:
    prefix_path = stage03a_dir / "prefix_segmentations.tsv"
    prefix_03a = (
        {
            row[0]: row[1]
            for row in read_columns(prefix_path, ("word", "morphs"))
        }
        if prefix_path.is_file()
        else {}
    )
    suffix_path = stage03a_dir / "suffix_segmentations.tsv"
    suffix_03a = (
        {
            row[0]: row[1]
            for row in read_columns(suffix_path, ("word", "morphs"))
        }
        if suffix_path.is_file()
        else {}
    )
    ps_path = stage03a_dir / "prefix_suffix_segmentations.tsv"
    ps_03a = (
        {row[0]: row[1] for row in read_columns(ps_path, ("word", "morphs"))}
        if ps_path.is_file()
        else {}
    )
    splits_03a = Stage03aSplits(prefix_03a, suffix_03a, ps_03a)
    nocut_path = stage03a_dir / "no_cut.tsv"
    no_cut_03a = (
        {row[0] for row in read_columns(nocut_path, ("word",))}
        if nocut_path.is_file()
        else set()
    )
    comp_path = stage03b_dir / "compounds_o.tsv"
    compounds_03b = (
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
        set(prefix_03a) | set(suffix_03a) | set(ps_03a) | set(compounds_03b)
    )
    lemma_spans = {
        word: build_lemma_spans(word, splits_03a, compounds_03b)
        for word in segmented_words
    }
    return splits_03a, no_cut_03a, compounds_03b, lemma_spans


def _load_upstream_context(opts: Stage04Options) -> _UpstreamContext:
    stage01_masks = _load_stage01_masks(opts.stage01_dir)
    identity_meta = _load_identity_meta(opts.stage02_dir)
    deriv_sources, deriv_pos, word_target_pos = _load_deriv_meta(
        opts.stage02_dir
    )
    (
        splits_03a,
        no_cut_03a,
        compounds_03b,
        lemma_spans,
    ) = _load_stage03ab(opts.stage03a_dir, opts.stage03b_dir)
    return _UpstreamContext(
        stage01_masks=stage01_masks,
        identity_meta=identity_meta,
        deriv_sources=deriv_sources,
        deriv_pos=deriv_pos,
        word_target_pos=word_target_pos,
        splits_03a=splits_03a,
        no_cut_03a=no_cut_03a,
        compounds_03b=compounds_03b,
        lemma_spans=lemma_spans,
    )


def _find_seen_03ab_in_03c(
    stage03c_dir: Path,
    stage03ab_words: set[str],
) -> set[str]:
    seen: set[str] = set()
    if not stage03ab_words:
        return seen
    for filename in (
        "inflection_segmentations.tsv",
        "proper_inflection_segmentations.tsv",
        "adverb_segmentations.tsv",
        "uninflected_words.tsv",
    ):
        path = stage03c_dir / filename
        if not path.is_file():
            continue
        for (word,) in read_columns(path, ("word",)):
            if word in stage03ab_words:
                seen.add(word)
    return seen


def _iter_stage02_infl_meta(
    path: Path,
) -> Iterator[tuple[tuple[str, str], _InflMeta]]:
    if not path.is_file():
        return
    header = _tsv_header(path)
    has_rich = {"nkjp1m_freq", "tags"} <= header
    columns: tuple[str, ...] = (
        (
            "word",
            "base_lemma",
            "in_metamorphosis",
            "in_sgjp",
            "in_polimorf",
            "in_nkjp1m",
            "nkjp1m_freq",
            "tags",
        )
        if has_rich
        else (
            "word",
            "base_lemma",
            "in_metamorphosis",
            "in_sgjp",
            "in_polimorf",
            "in_nkjp1m",
        )
    )
    for row in read_columns(path, columns):
        mask = source_mask_from_flags(
            metamorphosis=row[2],
            sgjp=row[3],
            polimorf=row[4],
            nkjp1m=row[5],
        )
        freq = int(row[6]) if has_rich and row[6] else 0
        tags = _clean_tags(row[7]) if has_rich else ""
        yield (row[0], row[1]), (mask, freq, tags)


def _lookup_pos(
    word: str,
    base_lemma: str,
    ctx: _UpstreamContext,
) -> str:
    if word == base_lemma:
        id_pos = ctx.identity_meta.get(word, _EMPTY_ID)[1]
        return id_pos or ctx.word_target_pos.get(word, "")
    id_pos = ctx.identity_meta.get(base_lemma, _EMPTY_ID)[1]
    return id_pos or ctx.word_target_pos.get(base_lemma, "")


def _classify_propagated(
    clipped: list[MorphPiece],
    lemma: str,
    ctx: _UpstreamContext,
) -> str:
    if len(clipped) <= 1:
        return "03c_inflection"
    if lemma in ctx.compounds_03b and any(
        piece.role == "interfix" for piece in clipped
    ):
        return "03c_propagated_compound"
    has_prefix = any(piece.role == "prefix" for piece in clipped)
    has_suffix = any(piece.role == "suffix" for piece in clipped)
    if has_prefix and has_suffix:
        return "03c_propagated_prefix_suffix"
    if has_prefix:
        return "03c_propagated_prefix"
    return "03c_propagated_suffix"


def _iter_infl_rows(
    path: Path,
) -> Iterator[tuple[str, str, str, str, str, str, str]]:
    has_clitics = "clitics" in _tsv_header(path)
    columns: tuple[str, ...] = (
        (
            "word",
            "base_lemma",
            "prefix",
            "stem",
            "separator",
            "ending",
            "clitics",
        )
        if has_clitics
        else ("word", "base_lemma", "prefix", "stem", "separator", "ending")
    )
    for row in read_columns(path, columns):
        yield (
            row[0],
            row[1],
            row[2],
            row[3],
            row[4],
            row[5],
            row[6] if has_clitics else "",
        )


def _iter_inflections(
    stage02_dir: Path,
    stage03c_dir: Path,
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
    path = stage03c_dir / "inflection_segmentations.tsv"
    if not path.is_file():
        return
    infl_iter = _iter_stage02_infl_meta(stage02_dir / "inflections.tsv")
    current_infl = next(infl_iter, None)

    for (
        word,
        lemma,
        prefix,
        stem,
        separator,
        ending,
        clitics_col,
    ) in _iter_infl_rows(path):
        is_citation = word == lemma
        if is_citation:
            id_mask, _, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
            mask = id_mask | ctx.deriv_sources.get(word, 0)
        else:
            key = (word, lemma)
            while current_infl is not None and current_infl[0] < key:
                current_infl = next(infl_iter, None)
            mask, freq, tags = (
                current_infl[1]
                if current_infl is not None and current_infl[0] == key
                else _EMPTY_INFL
            )

        pieces: list[MorphPiece] = []
        if prefix:
            pieces.append(
                MorphPiece(morph=prefix, role="prefix", origin="inflectional")
            )
        spans = ctx.lemma_spans.get(lemma)
        if spans is not None:
            clipped = clip_spans(stem, spans, propagated=True)
            analysis_source = _classify_propagated(clipped, lemma, ctx)
            pieces.extend(clipped)
        else:
            pieces.append(MorphPiece(morph=stem, role="stem"))
            analysis_source = "03c_inflection"
        if separator:
            pieces.append(MorphPiece(morph=separator, role="separator"))
        if ending:
            pieces.append(MorphPiece(morph=ending, role="ending"))
        if clitics_col:
            pieces.extend(
                MorphPiece(morph=clitic, role="clitic")
                for clitic in clitics_col.split("+")
                if clitic
            )

        yield WordRecord(
            word=word,
            base_lemma=lemma,
            pieces=tuple(pieces),
            analysis_source=analysis_source,
            is_citation=is_citation,
            pos=_lookup_pos(word, lemma, ctx),
            source_mask=mask,
            nkjp1m_freq=freq,
            tags=tags,
            zero_ending=not ending,
            has_infl_prefix=bool(prefix),
        )


def _iter_proper_inflections(
    stage02_dir: Path,
    stage03c_dir: Path,
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
    path = stage03c_dir / "proper_inflection_segmentations.tsv"
    if not path.is_file():
        return
    infl_iter = _iter_stage02_infl_meta(
        stage02_dir / "proper_name_inflections.tsv"
    )
    current_infl = next(infl_iter, None)

    for (
        word,
        lemma,
        prefix,
        stem,
        separator,
        ending,
        clitics_col,
    ) in _iter_infl_rows(path):
        is_citation = word == lemma
        if is_citation:
            mask, _, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
        else:
            key = (word, lemma)
            while current_infl is not None and current_infl[0] < key:
                current_infl = next(infl_iter, None)
            mask, freq, tags = (
                current_infl[1]
                if current_infl is not None and current_infl[0] == key
                else _EMPTY_INFL
            )

        pieces: list[MorphPiece] = []
        if prefix:
            pieces.append(
                MorphPiece(morph=prefix, role="prefix", origin="inflectional")
            )
        pieces.append(MorphPiece(morph=stem, role="stem"))
        if separator:
            pieces.append(MorphPiece(morph=separator, role="separator"))
        if ending:
            pieces.append(MorphPiece(morph=ending, role="ending"))
        if clitics_col:
            pieces.extend(
                MorphPiece(morph=clitic, role="clitic")
                for clitic in clitics_col.split("+")
                if clitic
            )

        yield WordRecord(
            word=word,
            base_lemma=lemma,
            pieces=tuple(pieces),
            analysis_source="03c_proper_inflection",
            is_citation=is_citation,
            pos="proper",
            source_mask=mask,
            nkjp1m_freq=freq,
            tags=tags,
            zero_ending=not ending,
            has_infl_prefix=bool(prefix),
        )


def _iter_adverbs(
    stage03c_dir: Path,
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
    path = stage03c_dir / "adverb_segmentations.tsv"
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
                "03c_adverb_propagated" if len(clipped) > 1 else "03c_adverb"
            )
            pieces.extend(clipped)
        else:
            pieces.append(MorphPiece(morph=stem, role="stem"))
            analysis_source = "03c_adverb"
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
            source_mask=id_mask | ctx.stage01_masks.get(word, 0),
            nkjp1m_freq=freq,
            tags=tags,
            has_infl_prefix=bool(prefix),
        )


def _iter_uninflected(
    stage03c_dir: Path,
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
    path = stage03c_dir / "uninflected_words.tsv"
    if not path.is_file():
        return
    for word, pos in read_columns(path, ("word", "pos")):
        id_mask, _, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
        yield WordRecord(
            word=word,
            base_lemma=word,
            pieces=(MorphPiece(morph=word, role="stem"),),
            analysis_source="03c_uninflected",
            is_citation=True,
            pos="" if pos == EMPTY_CELL else pos,
            source_mask=id_mask | ctx.stage01_masks.get(word, 0),
            nkjp1m_freq=freq,
            tags=tags,
        )


def _iter_stage03ab_only(
    words: list[str],
    ctx: _UpstreamContext,
) -> Iterator[WordRecord]:
    for word in words:
        spans = ctx.lemma_spans.get(word)
        if word in ctx.compounds_03b and spans is not None:
            analysis_source = "03b_compound"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        elif word in ctx.splits_03a.prefix_suffix and spans is not None:
            analysis_source = "03a_prefix_suffix"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        elif word in ctx.splits_03a.prefix and spans is not None:
            analysis_source = "03a_prefix"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        elif word in ctx.splits_03a.suffix and spans is not None:
            analysis_source = "03a_suffix"
            pieces = tuple(clip_spans(word, spans, propagated=False))
        else:
            analysis_source = "03a_no_cut"
            pieces = (MorphPiece(morph=word, role="stem"),)

        id_mask, _, freq, tags = ctx.identity_meta.get(word, _EMPTY_ID)
        mask = (
            id_mask
            | ctx.deriv_sources.get(word, 0)
            | ctx.stage01_masks.get(word, 0)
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


def _upstream_digests(opts: Stage04Options) -> dict[str, dict[str, object]]:
    inputs: list[tuple[str, Path]] = [
        ("01_base_lemmas/lemmas.tsv", opts.stage01_dir / "lemmas.tsv"),
        (
            "02_word_relations/inflections.tsv",
            opts.stage02_dir / "inflections.tsv",
        ),
        (
            "02_word_relations/proper_name_inflections.tsv",
            opts.stage02_dir / "proper_name_inflections.tsv",
        ),
        (
            "02_word_relations/identity_forms.tsv",
            opts.stage02_dir / "identity_forms.tsv",
        ),
        (
            "02_word_relations/derivations.tsv",
            opts.stage02_dir / "derivations.tsv",
        ),
        (
            "02_word_relations/ambiguous.tsv",
            opts.stage02_dir / "ambiguous.tsv",
        ),
        (
            "03a_segmentations/prefix_segmentations.tsv",
            opts.stage03a_dir / "prefix_segmentations.tsv",
        ),
        (
            "03a_segmentations/suffix_segmentations.tsv",
            opts.stage03a_dir / "suffix_segmentations.tsv",
        ),
        (
            "03a_segmentations/prefix_suffix_segmentations.tsv",
            opts.stage03a_dir / "prefix_suffix_segmentations.tsv",
        ),
        ("03a_segmentations/no_cut.tsv", opts.stage03a_dir / "no_cut.tsv"),
        ("03b_words/compounds_o.tsv", opts.stage03b_dir / "compounds_o.tsv"),
        (
            "03c_inflections/inflection_segmentations.tsv",
            opts.stage03c_dir / "inflection_segmentations.tsv",
        ),
        (
            "03c_inflections/proper_inflection_segmentations.tsv",
            opts.stage03c_dir / "proper_inflection_segmentations.tsv",
        ),
        (
            "03c_inflections/adverb_segmentations.tsv",
            opts.stage03c_dir / "adverb_segmentations.tsv",
        ),
        (
            "03c_inflections/uninflected_words.tsv",
            opts.stage03c_dir / "uninflected_words.tsv",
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
    opts: Stage04Options,
    ctx: _UpstreamContext,
    collector: MorphCollector,
    stage03ab_only: list[str],
) -> dict[str, object]:
    out = opts.output_dir
    full_path = out / "word_morphs.tsv"
    sample_path = out / "sample_word_morphs.tsv"
    header = "\t".join(WORD_MORPHS_COLUMNS) + "\n"
    sample_rows = 0

    streams = (
        _iter_inflections(opts.stage02_dir, opts.stage03c_dir, ctx),
        _iter_proper_inflections(opts.stage02_dir, opts.stage03c_dir, ctx),
        _iter_adverbs(opts.stage03c_dir, ctx),
        _iter_uninflected(opts.stage03c_dir, ctx),
        _iter_stage03ab_only(stage03ab_only, ctx),
    )
    merged = heapq.merge(
        *streams,
        key=lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
    )

    with (
        full_path.open("w", encoding="utf-8", newline="\n") as full_handle,
        sample_path.open("w", encoding="utf-8", newline="\n") as sample_handle,
    ):
        full_handle.write(header)
        sample_handle.write(header)
        for rec in merged:
            collector.record(rec)
            line = "\t".join(rec.as_tsv_tuple()) + "\n"
            full_handle.write(line)
            if in_pair_sample(
                rec.word, rec.base_lemma, opts.word_sample_modulus
            ):
                sample_handle.write(line)
                sample_rows += 1

    return {
        "path": full_path.relative_to(out).as_posix(),
        "storage": "local",
        "rows": collector.total_rows,
        "bytes": full_path.stat().st_size,
        "sha256": compute_sha256(full_path),
        "columns": list(WORD_MORPHS_COLUMNS),
        "sample_file": {
            "path": sample_path.relative_to(out).as_posix(),
            "storage": "git",
            "rows": sample_rows,
            "sha256": compute_sha256(sample_path),
        },
    }


def build_stage04(options: Stage04Options | None = None) -> Stage04Result:
    """Build unified word decompositions and morph inventories."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage04Options()
    out = opts.output_dir
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "SUMMARY.yaml"
    summary_path.unlink(missing_ok=True)

    ctx = _load_upstream_context(opts)
    stage03ab_words = (
        set(ctx.splits_03a.prefix)
        | set(ctx.splits_03a.suffix)
        | set(ctx.splits_03a.prefix_suffix)
        | ctx.no_cut_03a
        | set(ctx.compounds_03b)
    )
    seen_in_03c = _find_seen_03ab_in_03c(opts.stage03c_dir, stage03ab_words)
    stage03ab_only = sorted(stage03ab_words - seen_in_03c)

    collector = MorphCollector(set(ctx.stage01_masks), ctx.deriv_pos)
    word_morphs_summary = _stream_word_morphs(
        opts, ctx, collector, stage03ab_only
    )
    morph_tables, morph_inventory = collector.write_morph_tables(
        out, opts.stem_sample_modulus
    )

    tables_summary: dict[str, dict[str, object]] = {
        "word_morphs": word_morphs_summary,
        **morph_tables,
    }
    summary = {
        "stage": "04_morphs",
        "description": (
            "Unified typed word-to-morph decompositions across all active "
            "Stages 03a, 03b, and 03c outputs (including proper names, "
            "agglutinative verb clitics, NKJP1M frequencies, and full "
            "grammatical tags), plus rich per-morph-type inventories."
        ),
        "upstream_inputs": _upstream_digests(opts),
        "pipeline_coverage": collector.coverage_summary(),
        "morph_inventory": morph_inventory,
        "tables": tables_summary,
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    return Stage04Result(
        word_morphs_path=out / "word_morphs.tsv",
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
