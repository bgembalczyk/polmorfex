"""Split derivational pairs with a known affix into morphs.

Only ``derivations.tsv`` and ``ambiguous.tsv`` are used: they name the
affix, so stem alternations can be detected. Inflectional pairs are left
out until their alternations can be detected too.

Every word gets one row. Direct cuts on the derived word itself
(``prefix`` or ``suffix``) take priority over reverse ``base_end`` cuts
projected back from child derivations:

- One direct prefix cut -> ``prefix_segmentations.tsv``.
- One direct suffix cut (or, when a word has no direct cuts, a single
  reverse ``base_end`` cut) -> ``suffix_segmentations.tsv``.
- One direct prefix cut and one non-overlapping direct suffix cut ->
  ``prefix_suffix_segmentations.tsv``.
- Multiple direct suffix cuts -> ``deferred/several_cuts.tsv``.
- Multiple reverse ``base_end`` cuts with no direct cut, multiple
  direct prefix cuts, or overlapping affixes ->
  ``linguistic/ambiguous_cuts.tsv`` (alongside stem/prefix alternations
  in ``linguistic/alternations.tsv``).
- Words with no cut -> ``no_cut.tsv``.

A Polish WFN link names no affix of the base. An uncut base known only
from such links goes to ``deferred/wfn_only_bases.tsv`` instead.
"""

import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    prepare_output_dir,
    read_columns,
    sample_path_of,
    write_count_table,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    INTERFIXES,
    MORPH_SEPARATOR,
    SplitReason,
    render_cuts,
    split_prefix,
    split_suffix,
)
from polmorfex.core.paths import (
    AMBIGUOUS_FILENAME,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    NO_CUT_FILENAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample, in_pair_sample
from polmorfex.core.source_flags import (
    SourceFlag,
    format_sources,
    mask_from_csv,
    public_source_mask,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.morphology import Split

_COLUMNS = ["word", "morphs", "sources"]
_TABLE_FILENAMES = {
    "prefix": PREFIX_SEGMENTATIONS_FILENAME,
    "suffix": SUFFIX_SEGMENTATIONS_FILENAME,
    "prefix_suffix": PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
}
_MORPH_LISTS = ("prefixes", "suffixes", "stems")
_AMBIGUOUS_CUT_COLUMNS = ["word", "morphs", "reason", "sources"]
_DEFERRED_COLUMNS = [
    "word",
    "base_lemma",
    "relation",
    "morpheme",
    "affix_type",
    "reason",
]


@dataclass(frozen=True, slots=True)
class DerivationalSegmentationOptions:
    """Paths and sampling parameters for derivational segmentation."""

    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = 10
    alternation_sample_modulus: int = 5


@dataclass(frozen=True, slots=True)
class DerivationalSegmentationResult:
    """Summary of a completed derivational segmentation."""

    prefixes_path: Path
    suffixes_path: Path
    prefix_suffix_path: Path
    summary_path: Path
    prefix_words: int
    suffix_words: int
    prefix_suffix_words: int
    segmented: dict[str, int]
    linguistic: dict[str, int]
    ambiguous_cuts: dict[str, int]
    words_with_several_cuts: int
    words_with_no_cut: int
    morphs: dict[str, int]
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class _Pair:
    word: str
    base: str
    relation: str
    morpheme: str
    affix_type: str
    split: Split | SplitReason
    sources: int


def _affixed_pairs(
    path: Path, relation: str, sources_column: str
) -> Iterator[_Pair]:
    columns = (
        "word",
        "base_lemma",
        "morpheme",
        "affix_type",
        sources_column,
    )
    for word, base, morpheme, affix_type, sources in read_columns(
        path, columns
    ):
        if affix_type == "suffix":
            split = split_suffix(word, base, morpheme)
        elif affix_type == "prefix":
            split = split_prefix(word, base, morpheme)
        else:
            msg = f"Unsupported affix_type '{affix_type}' in {path}"
            raise ValueError(msg)
        yield _Pair(
            word,
            base,
            relation,
            morpheme,
            affix_type,
            split,
            mask_from_csv(sources),
        )


@dataclass(slots=True)
class _CutSets:
    all_words: set[str]
    direct_prefix: defaultdict[str, set[int]]
    direct_suffix: defaultdict[str, set[int]]
    base_end: defaultdict[str, set[int]]
    wfn_bases: set[str]
    word_sources: defaultdict[str, int]
    direct_sources: defaultdict[str, int]
    base_sources: defaultdict[str, int]


@dataclass(slots=True)
class _SortedOutputs:
    several: list[str]
    uncut: list[str]
    ambiguous: list[str]
    ambiguous_reasons: Counter[str]


@dataclass(slots=True)
class _SortContext:
    tables: dict[str, SampledTsvWriter]
    morph_counts: dict[str, Counter[str]]
    morph_sources: dict[str, dict[str, int]]
    sample_modulus: int
    out: _SortedOutputs

    def record_morph(self, name: str, morph: str, sources: int) -> None:
        self.morph_counts[name][morph] += 1
        masks = self.morph_sources[name]
        masks[morph] = masks.get(morph, 0) | sources


def _classify_direct_word(
    word: str,
    prefs: set[int],
    suffs: set[int],
    sources: int,
    sctx: _SortContext,
) -> None:
    out = sctx.out
    source_text = format_sources(sources)
    if len(prefs) > 1:
        morphs = render_cuts(word, prefs | suffs)
        out.ambiguous.append(
            f"{word}\t{morphs}\tmultiple_prefix_cuts\t{source_text}"
        )
        out.ambiguous_reasons["multiple_prefix_cuts"] += 1
        return
    if len(suffs) > 1:
        morphs = render_cuts(word, prefs | suffs)
        out.several.append(f"{word}\t{morphs}\t{source_text}")
        return
    if len(prefs) == 1 and not suffs:
        morphs = render_cuts(word, prefs)
        sctx.tables["prefix"].write(
            (word, morphs, source_text),
            sampled=in_canary_sample(word, sctx.sample_modulus),
        )
        head, tail = morphs.split(MORPH_SEPARATOR)
        sctx.record_morph("prefixes", head, sources)
        sctx.record_morph("stems", tail, sources)
        return
    if len(suffs) == 1 and not prefs:
        morphs = render_cuts(word, suffs)
        sctx.tables["suffix"].write(
            (word, morphs, source_text),
            sampled=in_canary_sample(word, sctx.sample_modulus),
        )
        head, tail = morphs.split(MORPH_SEPARATOR)
        sctx.record_morph("stems", head, sources)
        sctx.record_morph("suffixes", tail, sources)
        return
    p_cut = next(iter(prefs))
    s_cut = next(iter(suffs))
    if p_cut >= s_cut:
        morphs = render_cuts(word, prefs | suffs)
        out.ambiguous.append(
            f"{word}\t{morphs}\toverlapping_affixes\t{source_text}"
        )
        out.ambiguous_reasons["overlapping_affixes"] += 1
        return
    morphs = render_cuts(word, {p_cut, s_cut})
    sctx.tables["prefix_suffix"].write(
        (word, morphs, source_text),
        sampled=in_canary_sample(word, sctx.sample_modulus),
    )
    pref_part, stem_part, suff_part = morphs.split(MORPH_SEPARATOR)
    sctx.record_morph("prefixes", pref_part, sources)
    sctx.record_morph("stems", stem_part, sources)
    sctx.record_morph("suffixes", suff_part, sources)


def _sort_words(
    cut_sets: _CutSets,
    tables: dict[str, SampledTsvWriter],
    morph_counts: dict[str, Counter[str]],
    morph_sources: dict[str, dict[str, int]],
    sample_modulus: int,
) -> _SortedOutputs:
    """Route every word to active, deferred, or linguistic outputs."""
    out = _SortedOutputs(
        several=[],
        uncut=[],
        ambiguous=[],
        ambiguous_reasons=Counter(),
    )
    sctx = _SortContext(
        tables, morph_counts, morph_sources, sample_modulus, out
    )
    for word in sorted(cut_sets.all_words):
        prefs = cut_sets.direct_prefix.get(word, set())
        suffs = cut_sets.direct_suffix.get(word, set())
        if prefs or suffs:
            _classify_direct_word(
                word, prefs, suffs, cut_sets.direct_sources[word], sctx
            )
            continue
        bases = cut_sets.base_end.get(word, set())
        sources = cut_sets.base_sources[word]
        if not bases:
            out.uncut.append(
                f"{word}\t{format_sources(cut_sets.word_sources[word])}"
            )
        elif len(bases) == 1:
            morphs = render_cuts(word, bases)
            tables["suffix"].write(
                (word, morphs, format_sources(sources)),
                sampled=in_canary_sample(word, sample_modulus),
            )
            head, tail = morphs.split(MORPH_SEPARATOR)
            sctx.record_morph("stems", head, sources)
            sctx.record_morph("suffixes", tail, sources)
        else:
            morphs = render_cuts(word, bases)
            out.ambiguous.append(
                f"{word}\t{morphs}\tmultiple_base_cuts\t{format_sources(sources)}"
            )
            out.ambiguous_reasons["multiple_base_cuts"] += 1
    return out


def _record_cuts(pair: _Pair, split: Split, cut_sets: _CutSets) -> None:
    word_cut, base_cut = split
    cut_sets.all_words.add(pair.word)
    cut_sets.word_sources[pair.word] |= pair.sources
    if pair.sources != SourceFlag.POLISH_WFN:
        cut_sets.all_words.add(pair.base)
        cut_sets.word_sources[pair.base] |= pair.sources
    else:
        cut_sets.wfn_bases.add(pair.base)
    if 0 < word_cut < len(pair.word):
        cut_sets.direct_sources[pair.word] |= pair.sources
        if pair.affix_type == "prefix":
            cut_sets.direct_prefix[pair.word].add(word_cut)
        else:
            cut_sets.direct_suffix[pair.word].add(word_cut)
    if 0 < base_cut < len(pair.base):
        cut_sets.base_end[pair.base].add(base_cut)
        cut_sets.base_sources[pair.base] |= pair.sources


def _collect_cuts(
    opts: DerivationalSegmentationOptions,
    alternations: SampledTsvWriter,
) -> tuple[_CutSets, Counter[str], Counter[str]]:
    """Collect cuts for pairs; unsplittable pairs go to alternations."""
    segmented: Counter[str] = Counter()
    linguistic: Counter[str] = Counter()
    cut_sets = _CutSets(
        all_words=set(),
        direct_prefix=defaultdict(set),
        direct_suffix=defaultdict(set),
        base_end=defaultdict(set),
        wfn_bases=set(),
        word_sources=defaultdict(int),
        direct_sources=defaultdict(int),
        base_sources=defaultdict(int),
    )
    sources = (
        _affixed_pairs(
            opts.word_relations_dir / DERIVATIONS_FILENAME,
            "derivation",
            "sources",
        ),
        _affixed_pairs(
            opts.word_relations_dir / AMBIGUOUS_FILENAME,
            "ambiguous",
            "derivation_sources",
        ),
    )
    for pairs in sources:
        for pair in pairs:
            split = pair.split
            if MORPH_SEPARATOR in pair.word or MORPH_SEPARATOR in pair.base:
                split = SplitReason.PLUS_IN_WORD
            if isinstance(split, SplitReason):
                linguistic[split.value] += 1
                alternations.write(
                    (
                        pair.word,
                        pair.base,
                        pair.relation,
                        pair.morpheme,
                        pair.affix_type,
                        split.value,
                    ),
                    sources=pair.sources,
                    sampled=in_pair_sample(
                        pair.word,
                        pair.base,
                        opts.alternation_sample_modulus,
                    ),
                )
                continue
            segmented[pair.relation] += 1
            _record_cuts(pair, split, cut_sets)
    return cut_sets, segmented, linguistic


def segment_derivations(
    options: DerivationalSegmentationOptions | None = None,
) -> DerivationalSegmentationResult:
    """Split derivational and ambiguous pairs into morphs."""
    t0 = time.perf_counter()
    opts = (
        options if options is not None else DerivationalSegmentationOptions()
    )
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    public_sources = public_source_mask(opts.sources_dir)

    with ExitStack() as stack:
        tables = {
            affix_type: SampledTsvWriter(
                stack,
                (out / filename, sample_path_of(out / filename)),
                _COLUMNS,
                public_sources=public_sources,
            )
            for affix_type, filename in _TABLE_FILENAMES.items()
        }
        alternations = SampledTsvWriter(
            stack,
            (
                out / "linguistic" / "alternations.tsv",
                out / "linguistic" / "sample_alternations.tsv",
            ),
            _DEFERRED_COLUMNS,
            public_sources=public_sources,
        )
        cut_sets, segmented, linguistic = _collect_cuts(opts, alternations)
        morph_counts: dict[str, Counter[str]] = {
            name: Counter() for name in _MORPH_LISTS
        }
        morph_sources: dict[str, dict[str, int]] = {
            name: {} for name in _MORPH_LISTS
        }
        sorted_out = _sort_words(
            cut_sets, tables, morph_counts, morph_sources, opts.sample_modulus
        )

    several_summary = write_tsv_summary(
        out,
        out / "deferred" / "several_cuts.tsv",
        _COLUMNS,
        sorted_out.several,
        TsvSampling(public_sources, opts.sample_modulus),
    )
    ambiguous_summary = write_tsv_summary(
        out,
        out / "linguistic" / "ambiguous_cuts.tsv",
        _AMBIGUOUS_CUT_COLUMNS,
        sorted_out.ambiguous,
        TsvSampling(public_sources, opts.sample_modulus),
    )
    wfn_bases = sorted(cut_sets.wfn_bases - cut_sets.all_words)
    wfn_bases_summary = write_tsv_summary(
        out,
        out / "deferred" / "wfn_only_bases.tsv",
        ["word", "sources"],
        (
            f"{word}\t{format_sources(SourceFlag.POLISH_WFN)}"
            for word in wfn_bases
        ),
        TsvSampling(public_sources, opts.sample_modulus),
    )
    uncut_summary = write_tsv_summary(
        out,
        out / NO_CUT_FILENAME,
        ["word", "sources"],
        sorted_out.uncut,
        TsvSampling(public_sources, opts.sample_modulus),
    )
    morph_summaries = {
        name: write_count_table(
            out,
            out / f"{name}.tsv",
            counts,
            morph_sources[name],
            TsvSampling(public_sources, opts.sample_modulus),
        )
        for name, counts in morph_counts.items()
    }
    interfixes_summary = write_tsv_summary(
        out,
        out / "interfixes.tsv",
        ["interfix"],
        INTERFIXES,
        TsvSampling(public_sources, opts.sample_modulus, constants=True),
    )

    summary = {
        "stage": DERIVATIONAL_SEG_DIRNAME,
        "description": (
            "One row per word of the derivational and ambiguous Stage 02 "
            "pairs, prioritizing direct word affixes over reverse base-end "
            "cuts. Words with a single prefix, a single suffix, or one "
            "non-overlapping prefix+suffix pair go to active tables; words "
            "with multiple direct suffix cuts go to deferred/; alternations "
            "and ambiguous cuts (multiple base-end or prefix cuts) live "
            "under linguistic/."
        ),
        "words": {
            affix_type: table.rows for affix_type, table in tables.items()
        },
        "pairs_used": dict(segmented),
        "linguistic": {
            "alternations": dict(sorted(linguistic.items())),
            "ambiguous_cuts": dict(
                sorted(sorted_out.ambiguous_reasons.items())
            ),
        },
        "words_with_several_cuts": len(sorted_out.several),
        "words_with_no_cut": len(sorted_out.uncut),
        "wfn_only_bases": len(wfn_bases),
        "tables": {
            "prefix_segmentations": tables["prefix"].summary(out),
            "suffix_segmentations": tables["suffix"].summary(out),
            "prefix_suffix_segmentations": tables["prefix_suffix"].summary(
                out
            ),
            "alternations": alternations.summary(out),
            "ambiguous_cuts": ambiguous_summary,
            "several_cuts": several_summary,
            "no_cut": uncut_summary,
            "wfn_only_bases": wfn_bases_summary,
            **morph_summaries,
            "interfixes": interfixes_summary,
        },
    }
    write_summary_yaml(summary_path, summary)
    return DerivationalSegmentationResult(
        prefixes_path=tables["prefix"].path,
        suffixes_path=tables["suffix"].path,
        prefix_suffix_path=tables["prefix_suffix"].path,
        summary_path=summary_path,
        prefix_words=tables["prefix"].rows,
        suffix_words=tables["suffix"].rows,
        prefix_suffix_words=tables["prefix_suffix"].rows,
        segmented=dict(segmented),
        linguistic=dict(sorted(linguistic.items())),
        ambiguous_cuts=dict(sorted(sorted_out.ambiguous_reasons.items())),
        words_with_several_cuts=len(sorted_out.several),
        words_with_no_cut=len(sorted_out.uncut),
        morphs={name: len(counts) for name, counts in morph_counts.items()},
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
