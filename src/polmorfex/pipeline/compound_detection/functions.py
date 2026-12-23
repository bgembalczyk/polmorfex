"""Functions of the ``compound_detection`` stage."""

import time
from collections import defaultdict
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    TsvSampling,
    atomic_stage,
    read_column_set,
    read_columns,
    write_summary_yaml,
)
from polmorfex.core.morphology import MORPH_SEPARATOR, O_INTERFIX
from polmorfex.core.paths import (
    COMPOUNDS_DIRNAME,
    DERIV_RELATION_FILES,
    PREFIXES_FILENAME,
)
from polmorfex.core.source_flags import format_sources, public_source_mask

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from polmorfex.pipeline.compound_detection.boundaries import Boundaries
    from polmorfex.pipeline.compound_detection.boundary_acc import BoundaryAcc
    from polmorfex.pipeline.compound_detection.chain_config import ChainConfig
    from polmorfex.pipeline.compound_detection.compound_rows import (
        CompoundRows,
    )
    from polmorfex.pipeline.compound_detection.types import Chain
    from polmorfex.pipeline.compound_detection.word_index import WordIndex
    from polmorfex.pipeline.types import MorphSplits, ParentRel
from polmorfex.pipeline.compound_detection.compound_detection_result import (
    CompoundDetectionResult,
)
from polmorfex.pipeline.compound_detection.compound_paths import CompoundPaths
from polmorfex.pipeline.compound_detection.dataclasses import (
    CompoundDetectionOptions,
    build_chain_configs,
)
from polmorfex.pipeline.compound_detection.morphology_data import (
    MorphologyData,
)


def read_splits(path: Path) -> MorphSplits:
    """Read ``word -> (head, tail)`` splits from a table."""
    splits: MorphSplits = {}
    for word, morphs in read_columns(path, ("word", "morphs")):
        head, tail = morphs.split(MORPH_SEPARATOR)
        splits[word] = (head, tail)
    return splits


def load_relation_parents(
    word_relations_dir: Path | None,
) -> dict[str, tuple[ParentRel, ...]]:
    """Group the derivational parent relations by word."""
    if word_relations_dir is None:
        return {}
    grouped: defaultdict[str, list[ParentRel]] = defaultdict(list)
    cols = ("word", "base_lemma", "morpheme", "affix_type")
    for filename in DERIV_RELATION_FILES:
        path = word_relations_dir / filename
        if not path.is_file():
            continue
        for word, base, morpheme, affix_type in read_columns(path, cols):
            grouped[word].append((base, morpheme, affix_type))
    return {word: tuple(rels) for word, rels in grouped.items()}


def expand_boundary_state(
    state: tuple[str, int, int],
    index: WordIndex,
    acc: BoundaryAcc,
) -> list[tuple[str, int, int]]:
    """Follow the known splits one step from ``state``."""
    return acc.expand(state, index)


def read_prefix_suffix_splits(
    path: Path,
    pref_splits: MorphSplits,
    suf_splits: MorphSplits,
) -> int:
    """Read prefix and suffix splits into both tables."""
    if not path.is_file():
        return 0
    count = 0
    for word, morphs in read_columns(path, ("word", "morphs")):
        pref, stem, suf = morphs.split(MORPH_SEPARATOR)
        pref_splits[word] = (pref, stem + suf)
        suf_splits[word] = (pref + stem, suf)
        count += 1
    return count


def format_compound_row(word: str, match: Chain) -> str:
    """Format the TSV row of a compound ``match``."""
    start, end, parts = match
    return "\t".join(
        (
            word,
            word[:start],
            MORPH_SEPARATOR.join(parts),
            word[end:],
            str((len(parts) + 1) // 2),
        )
    )


def process_word_for_compounds(
    word: str,
    mask: int,
    boundaries: Boundaries,
    configs: tuple[ChainConfig, ChainConfig],
    suf_splits: MorphSplits,
) -> tuple[str | None, str | None]:
    """Process a single word and return compound rows if found."""
    cfg_o, cfg_other = configs
    sources = format_sources(mask)
    match_o = cfg_o.find_chain(word, boundaries, suf_splits)
    match_other = cfg_other.find_chain(word, boundaries, suf_splits)

    row_o = None
    row_other = None
    if match_o is not None:
        row_o = f"{format_compound_row(word, match_o)}\t{sources}"
    if match_other is not None:
        row_other = f"{format_compound_row(word, match_other)}\t{sources}"

    return row_o, row_other


def o_combining_stems(
    derivations_seg_dir: Path,
    all_stems: set[str],
    min_stem_length: int,
) -> frozenset[str]:
    """Return the stems of ``o``-ending prefixes usable in compounds."""
    prefixes_path = derivations_seg_dir / PREFIXES_FILENAME
    if not prefixes_path.is_file():
        return frozenset()
    prefixes = read_column_set(prefixes_path, "morph")
    return frozenset(
        prefix[:-1]
        for prefix in prefixes
        if prefix.endswith(O_INTERFIX)
        and len(prefix) - 1 >= min_stem_length
        and prefix[:-1] in all_stems
    )


def compound_summary(
    opts: CompoundDetectionOptions,
    morph: MorphologyData,
    ordered: Sequence[str],
    rows: CompoundRows,
    tables: dict[str, dict[str, object]],
) -> dict[str, object]:
    """Build the ``SUMMARY.yaml`` mapping for this stage."""
    return {
        "stage": COMPOUNDS_DIRNAME,
        "description": (
            "Words listed in the Stage 03b prefix and suffix segmentation "
            "tables, with morphologically aligned interfix compounds split "
            "into -o- and deferred other interfixes."
        ),
        "words": len(ordered),
        **morph.summary_section(rows.counts()),
        "min_stem_length": opts.min_stem_length,
        "zero_interfix": opts.zero_interfix,
        "tables": tables,
    }


def compound_detection_result(
    paths: CompoundPaths,
    morph: MorphologyData,
    ordered: Sequence[str],
    rows: CompoundRows,
    t0: float,
) -> CompoundDetectionResult:
    """Assemble the result of the compound detection stage."""
    return CompoundDetectionResult.from_run(
        paths=paths,
        morph=morph,
        ordered=ordered,
        rows=rows,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )


@atomic_stage(CompoundDetectionOptions)
def detect_compounds(
    options: CompoundDetectionOptions | None = None,
) -> CompoundDetectionResult:
    """List derivationally split words and compounds by interfix."""
    t0 = time.perf_counter()
    opts = options if options is not None else CompoundDetectionOptions()

    paths = CompoundPaths.prepare(opts)
    morph = MorphologyData.load(opts)
    ordered = sorted(morph.words)
    configs = build_chain_configs(
        morph.word_stems,
        morph.o_stems,
        opts.min_stem_length,
        opts.zero_interfix,
    )
    rows = morph.scan_words(ordered, configs)
    sampling = TsvSampling(
        public_source_mask(opts.sources_dir), opts.sample_modulus
    )
    tables = {
        "words": morph.write_words_table(paths, sampling, ordered),
        **rows.write_tables(paths, sampling),
    }
    summary = compound_summary(opts, morph, ordered, rows, tables)
    write_summary_yaml(paths.summary_path, summary)
    return CompoundDetectionResult.from_run(
        paths=paths,
        morph=morph,
        ordered=ordered,
        rows=rows,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
