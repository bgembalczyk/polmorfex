"""Functions of the ``compound_detection`` stage."""

import time
from collections import defaultdict
from typing import TYPE_CHECKING, Literal

from polmorfex.core.io import (
    TsvSampling,
    atomic_stage,
    prepare_output_dir,
    read_column_set,
    read_columns,
    read_source_masks,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    INTERFIXES,
    MORPH_SEPARATOR,
    O_INTERFIX,
    SplitReason,
    split_prefix,
    split_suffix,
)
from polmorfex.core.paths import (
    COMPOUNDS_DIRNAME,
    COMPOUNDS_O_FILENAME,
    DERIV_RELATION_FILES,
    NO_CUT_FILENAME,
    PREFIXES_FILENAME,
    STEMS_FILENAME,
)
from polmorfex.core.source_flags import format_sources, public_source_mask

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.types import Chain, ParentRel
from polmorfex.pipeline.compound_detection.dataclasses import (
    Boundaries,
    BoundaryAcc,
    ChainConfig,
    CompoundDetectionOptions,
    CompoundDetectionResult,
    WordIndex,
)
from polmorfex.pipeline.constants import (
    COMPOUND_COLUMNS,
    PREFIX_SUFFIX_TABLE,
    PREFIX_TABLE,
    SUFFIX_TABLE,
)


def find_compound_chain(
    word: str,
    stems: frozenset[str],
    interfixes: tuple[str, ...],
    min_stem_length: int,
) -> Chain | None:
    """Return the longest run of two or more stems and interfixes."""
    best: Chain | None = None

    def walk(start: int, at: int, parts: tuple[str, ...]) -> None:
        nonlocal best
        for end in range(at + min_stem_length, len(word) + 1):
            stem = word[at:end]
            if stem not in stems:
                continue
            found = (*parts, stem)
            if len(found) > 1 and (
                best is None or end - start > best[1] - best[0]
            ):
                best = (start, end, found)
            for interfix in interfixes:
                if word.startswith(interfix, end):
                    walk(start, end + len(interfix), (*found, interfix))

    for start in range(len(word)):
        walk(start, start, ())
    return best


def read_splits(path: Path) -> dict[str, tuple[str, str]]:
    """Read ``word -> (head, tail)`` splits from a table."""
    splits: dict[str, tuple[str, str]] = {}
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
    cur, off, end = state
    next_states: list[tuple[str, int, int]] = []
    if cur in index.pref_splits:
        head, tail = index.pref_splits[cur]
        new_off = off + len(head)
        acc.pref_ends.add(new_off)
        acc.pref_cuts.add(new_off)
        next_states.append((tail, new_off, end))
    if cur in index.suf_splits:
        head, tail = index.suf_splits[cur]
        cut_pos = off + len(head)
        acc.suf_starts.add(cut_pos)
        acc.suf_at[cut_pos].add(tail)
        if head in index.known:
            next_states.append((head, off, cut_pos))
    for base, morph, atype in index.parents_02.get(cur, ()):
        if atype == "prefix":
            split = split_prefix(cur, base, morph)
            if not isinstance(split, SplitReason):
                new_off = off + split[0]
                acc.pref_ends.add(new_off)
                acc.pref_cuts.add(new_off)
                next_states.append((base, new_off, end))
        elif atype == "suffix":
            split = split_suffix(cur, base, morph)
            if not isinstance(split, SplitReason):
                cut_pos = off + split[0]
                acc.suf_starts.add(cut_pos)
                acc.suf_at[cut_pos].add(morph)
                next_states.append((base, off, off + len(base)))
    return next_states


def read_prefix_suffix_splits(
    path: Path,
    pref_splits: dict[str, tuple[str, str]],
    suf_splits: dict[str, tuple[str, str]],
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


def collect_boundaries(word: str, index: WordIndex) -> Boundaries:
    """Gather valid prefix/suffix boundaries from Stage 03b and 02."""
    acc = BoundaryAcc(
        pref_ends={0},
        suf_starts={len(word)},
        pref_cuts=set(),
        suf_at=defaultdict(set),
    )

    direct_cuts: list[tuple[str, int]] = []
    if word in index.pref_splits:
        direct_cuts.append(("prefix", len(index.pref_splits[word][0])))
    if word in index.suf_splits:
        direct_cuts.append(("suffix", len(index.suf_splits[word][0])))

    initial = (word, 0, len(word))
    visited: set[tuple[str, int, int]] = {initial}
    queue: list[tuple[str, int, int]] = [initial]
    while queue:
        state = queue.pop()
        for nxt in expand_boundary_state(state, index, acc):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    return Boundaries(
        pref_ends=frozenset(acc.pref_ends),
        suf_starts=frozenset(acc.suf_starts),
        pref_cuts=frozenset(acc.pref_cuts),
        suf_at={pos: frozenset(morphs) for pos, morphs in acc.suf_at.items()},
        direct_cuts=tuple(direct_cuts),
    )


def valid_chain_end(
    start: int,
    end: int,
    parts: tuple[str, ...],
    boundaries: Boundaries,
    suf_splits: dict[str, tuple[str, str]],
) -> bool:
    """Check Stage 03b/02 boundary and cut alignment for a candidate."""
    if end not in boundaries.suf_starts:
        return False

    pos = start
    chain_bounds = {start, end}
    for part in parts:
        pos += len(part)
        chain_bounds.add(pos)

    last_stem = parts[-1]
    last_start = end - len(last_stem)
    for direct_kind, direct_cut in boundaries.direct_cuts:
        if not (start < direct_cut < end) or direct_cut in chain_bounds:
            continue
        if direct_kind != "suffix" or not (last_start < direct_cut < end):
            return False
        split = suf_splits.get(last_stem)
        if split is None or len(split[0]) != direct_cut - last_start:
            return False
    return True


def interfix_allowed(
    word: str,
    interfix: str,
    start: int,
    end: int,
    boundaries: Boundaries,
) -> bool:
    """Return True if ``interfix`` fits at ``end`` of a chain part."""
    if not word.startswith(interfix, end):
        return False
    if end in boundaries.pref_cuts and end > start:
        return False
    return not (
        interfix
        and any(
            morph.startswith(interfix)
            for morph in boundaries.suf_at.get(end, ())
        )
    )


def pick_longer(best: Chain | None, candidate: Chain) -> Chain:
    """Return the longer chain; ``best`` wins a tie."""
    if best is None or candidate[1] - candidate[0] > best[1] - best[0]:
        return candidate
    return best


def find_filtered_chain(
    word: str,
    boundaries: Boundaries,
    suf_splits: dict[str, tuple[str, str]],
    config: ChainConfig,
) -> Chain | None:
    """Return the longest morphologically aligned interfix chain."""
    if not config.interfixes:
        return None
    best: Chain | None = None

    def walk(start: int, at: int, parts: tuple[str, ...]) -> None:
        nonlocal best
        for end in range(at + config.min_stem_length, len(word) + 1):
            seg = word[at:end]
            if (
                parts
                and seg in config.last_stems
                and valid_chain_end(
                    start, end, (*parts, seg), boundaries, suf_splits
                )
            ):
                best = pick_longer(best, (start, end, (*parts, seg)))
            allowed = (
                config.first_stems if not parts else config.continue_stems
            )
            if seg not in allowed:
                continue
            for interfix in config.interfixes:
                if interfix_allowed(word, interfix, start, end, boundaries):
                    walk(start, end + len(interfix), (*parts, seg, interfix))

    for start in sorted(boundaries.pref_ends):
        if start < len(word):
            walk(start, start, ())
    return best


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


def prepare_compound_detection(
    opts: CompoundDetectionOptions,
) -> tuple[Path, Path, Path, Path]:
    """Prepare output directories and return paths."""
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    compounds_o_path = out / COMPOUNDS_O_FILENAME
    compounds_other_path = out / "deferred" / "compounds_other.tsv"
    # Clean up existing files
    (out / "compounds.tsv").unlink(missing_ok=True)
    (out / "compounds_other.tsv").unlink(missing_ok=True)
    return out, summary_path, compounds_o_path, compounds_other_path


def load_morphology_data(
    opts: CompoundDetectionOptions,
) -> tuple[
    dict[str, tuple[str, str]],
    dict[str, tuple[str, str]],
    dict[str, int],
    set[str],
    frozenset[str],
    WordIndex,
    frozenset[str],
    frozenset[str],
    dict[str, int],
]:
    """Load all morphology data needed for compound detection."""
    seg_dir = opts.derivations_seg_dir
    pref_splits, suf_splits, per_table = load_splits(opts)
    words = set(pref_splits) | set(suf_splits)

    masks: defaultdict[str, int] = defaultdict(int)
    for name in (PREFIX_TABLE, SUFFIX_TABLE, PREFIX_SUFFIX_TABLE):
        for (word,), mask in read_source_masks(
            seg_dir / name, ("word",)
        ).items():
            masks[word] |= mask

    known = frozenset(
        words | read_column_set(seg_dir / NO_CUT_FILENAME, "word")
    )
    index = WordIndex(
        pref_splits=pref_splits,
        suf_splits=suf_splits,
        known=known,
        parents_02=load_relation_parents(opts.word_relations_dir),
    )

    all_stems = read_column_set(seg_dir / STEMS_FILENAME, "morph")
    word_stems = frozenset(all_stems & known)
    o_stems = word_stems | o_combining_stems(
        seg_dir, all_stems, opts.min_stem_length
    )

    return (
        pref_splits,
        suf_splits,
        per_table,
        words,
        known,
        index,
        o_stems,
        word_stems,
        dict(masks),
    )


def build_chain_configs(
    word_stems: frozenset[str],
    o_stems: frozenset[str],
    min_stem_length: int,
    zero_interfix: Literal[True, False],
) -> tuple[ChainConfig, ChainConfig]:
    """Build ChainConfig for -o- and other interfixes."""
    other_interfixes = tuple(
        "" if interfix == "0" else interfix
        for interfix in INTERFIXES
        if interfix != O_INTERFIX and (interfix != "0" or zero_interfix)
    )
    cfg_o = ChainConfig(
        first_stems=o_stems,
        last_stems=word_stems,
        continue_stems=o_stems | word_stems,
        interfixes=(O_INTERFIX,),
        min_stem_length=min_stem_length,
    )
    cfg_other = ChainConfig(
        first_stems=word_stems,
        last_stems=word_stems,
        continue_stems=word_stems,
        interfixes=other_interfixes,
        min_stem_length=min_stem_length,
    )
    return cfg_o, cfg_other


def process_word_for_compounds(
    word: str,
    mask: int,
    boundaries: Boundaries,
    configs: tuple[ChainConfig, ChainConfig],
    suf_splits: dict[str, tuple[str, str]],
) -> tuple[str | None, str | None]:
    """Process a single word and return compound rows if found."""
    cfg_o, cfg_other = configs
    sources = format_sources(mask)
    match_o = find_filtered_chain(word, boundaries, suf_splits, cfg_o)
    match_other = find_filtered_chain(word, boundaries, suf_splits, cfg_other)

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


def load_splits(
    opts: CompoundDetectionOptions,
) -> tuple[
    dict[str, tuple[str, str]], dict[str, tuple[str, str]], dict[str, int]
]:
    """Read the prefix/suffix splits and count words per table."""
    seg_dir = opts.derivations_seg_dir
    pref_splits = read_splits(seg_dir / PREFIX_TABLE)
    suf_splits = read_splits(seg_dir / SUFFIX_TABLE)
    per_table = {
        PREFIX_TABLE: len(pref_splits),
        SUFFIX_TABLE: len(suf_splits),
    }
    both_path = seg_dir / PREFIX_SUFFIX_TABLE
    both_count = read_prefix_suffix_splits(both_path, pref_splits, suf_splits)
    if both_count or both_path.is_file():
        per_table[PREFIX_SUFFIX_TABLE] = both_count
    return pref_splits, suf_splits, per_table


@atomic_stage(CompoundDetectionOptions)
def detect_compounds(
    options: CompoundDetectionOptions | None = None,
) -> CompoundDetectionResult:
    """List derivationally split words and compounds by interfix."""
    t0 = time.perf_counter()
    opts = options if options is not None else CompoundDetectionOptions()

    # Prepare output
    (
        out,
        summary_path,
        compounds_o_path,
        compounds_other_path,
    ) = prepare_compound_detection(opts)
    public_sources = public_source_mask(opts.sources_dir)

    # Load morphology data
    (
        _pref_splits,
        suf_splits,
        per_table,
        words,
        _known,
        index,
        o_stems,
        word_stems,
        masks,
    ) = load_morphology_data(opts)
    ordered = sorted(words)

    # Build chain configs
    cfg_o, cfg_other = build_chain_configs(
        word_stems, o_stems, opts.min_stem_length, opts.zero_interfix
    )

    # Process words
    compounds_o: list[str] = []
    compounds_other: list[str] = []
    for word in ordered:
        boundaries = collect_boundaries(word, index)
        row_o, row_other = process_word_for_compounds(
            word,
            masks.get(word, 0),
            boundaries,
            (cfg_o, cfg_other),
            suf_splits,
        )
        if row_o is not None:
            compounds_o.append(row_o)
        if row_other is not None:
            compounds_other.append(row_other)

    # Prepare summary
    words_path = out / "words.tsv"
    counts = {"o": len(compounds_o), "other": len(compounds_other)}
    summary = {
        "stage": COMPOUNDS_DIRNAME,
        "description": (
            "Words listed in the Stage 03b prefix and suffix segmentation "
            "tables, with morphologically aligned interfix compounds split "
            "into -o- and deferred other interfixes."
        ),
        "words": len(ordered),
        "words_per_table": per_table,
        "compounds": counts,
        "stems_that_are_words": len(word_stems),
        "o_combining_stems": len(o_stems - word_stems),
        "min_stem_length": opts.min_stem_length,
        "zero_interfix": opts.zero_interfix,
        "tables": {
            "words": write_tsv_summary(
                out,
                words_path,
                ["word"],
                ((word, masks.get(word, 0)) for word in ordered),
                TsvSampling(public_sources, opts.sample_modulus),
            ),
            "compounds_o": write_tsv_summary(
                out,
                compounds_o_path,
                [*COMPOUND_COLUMNS, "sources"],
                compounds_o,
                TsvSampling(public_sources, opts.sample_modulus),
            ),
            "compounds_other": write_tsv_summary(
                out,
                compounds_other_path,
                [*COMPOUND_COLUMNS, "sources"],
                compounds_other,
                TsvSampling(public_sources, opts.sample_modulus),
            ),
        },
    }
    write_summary_yaml(summary_path, summary)
    return CompoundDetectionResult(
        words_path=words_path,
        compounds_o_path=compounds_o_path,
        compounds_other_path=compounds_other_path,
        summary_path=summary_path,
        words=per_table | {"total": len(ordered)},
        compounds=counts,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
