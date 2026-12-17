"""List derivationally segmented words and find interfix compounds.

A compound is a word of the form ``before (stem interfix)+ stem after``
whose boundaries agree with Stage 03b/02 morphology:

- ``before`` is empty or ends at a real Stage 03b/02 prefix boundary;
- ``after`` is empty or starts at a real Stage 03b/02 suffix boundary;
- no interfix starts a Stage 03b/02 suffix (e.g. ``-owiec``, ``-owaty``)
  or immediately follows a Stage 03b/02 prefix (e.g. ``nad+użyć``);
- a Stage 03b cut inside a chain stem is only accepted inside the final
  stem when that stem carries the same suffix cut on its own.

Results are written to two separate tables: ``compounds_o.tsv`` (only
the ``-o-`` interfix, including Stage 03b combining stems before ``-o``)
and ``deferred/compounds_other.tsv`` (all remaining interfixes).
"""

import time
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    TsvSampling,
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
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DERIV_RELATION_FILES,
    DERIV_SEGMENTATION_FILES,
    NO_CUT_FILENAME,
    PREFIXES_FILENAME,
    STEMS_FILENAME,
)
from polmorfex.core.source_flags import format_sources, public_source_mask

if TYPE_CHECKING:
    from pathlib import Path

_PREFIX_TABLE, _SUFFIX_TABLE, _PREFIX_SUFFIX_TABLE = DERIV_SEGMENTATION_FILES
_COMPOUND_COLUMNS = ["word", "before", "chain", "after", "stems"]


@dataclass(frozen=True, slots=True)
class CompoundDetectionOptions:
    """Paths and parameters for compound detection."""

    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    word_relations_dir: Path | None = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_COMPOUNDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = 10
    min_stem_length: int = 3
    zero_interfix: bool = False


@dataclass(frozen=True, slots=True)
class CompoundDetectionResult:
    """Summary of a completed compound detection."""

    words_path: Path
    compounds_o_path: Path
    compounds_other_path: Path
    summary_path: Path
    words: dict[str, int]
    compounds: dict[str, int]
    elapsed_seconds: float


type Chain = tuple[int, int, tuple[str, ...]]  # start, end, stems+interfixes
type _ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type


@dataclass(frozen=True, slots=True)
class _WordIndex:
    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
    known: frozenset[str]
    parents_02: dict[str, tuple[_ParentRel, ...]]


@dataclass(frozen=True, slots=True)
class _Boundaries:
    pref_ends: frozenset[int]
    suf_starts: frozenset[int]
    pref_cuts: frozenset[int]
    suf_at: dict[int, frozenset[str]]
    direct_cuts: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class _ChainConfig:
    first_stems: frozenset[str]
    last_stems: frozenset[str]
    continue_stems: frozenset[str]
    interfixes: tuple[str, ...]
    min_stem_length: int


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


def _read_splits(path: Path) -> dict[str, tuple[str, str]]:
    splits: dict[str, tuple[str, str]] = {}
    for word, morphs in read_columns(path, ("word", "morphs")):
        head, tail = morphs.split(MORPH_SEPARATOR)
        splits[word] = (head, tail)
    return splits


def _load_relation_parents(
    word_relations_dir: Path | None,
) -> dict[str, tuple[_ParentRel, ...]]:
    if word_relations_dir is None:
        return {}
    grouped: defaultdict[str, list[_ParentRel]] = defaultdict(list)
    cols = ("word", "base_lemma", "morpheme", "affix_type")
    for filename in DERIV_RELATION_FILES:
        path = word_relations_dir / filename
        if not path.is_file():
            continue
        for word, base, morpheme, affix_type in read_columns(path, cols):
            grouped[word].append((base, morpheme, affix_type))
    return {word: tuple(rels) for word, rels in grouped.items()}


@dataclass(slots=True)
class _BoundaryAcc:
    pref_ends: set[int]
    suf_starts: set[int]
    pref_cuts: set[int]
    suf_at: defaultdict[int, set[str]]


def _expand_boundary_state(
    state: tuple[str, int, int],
    index: _WordIndex,
    acc: _BoundaryAcc,
) -> list[tuple[str, int, int]]:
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


def _read_prefix_suffix_splits(
    path: Path,
    pref_splits: dict[str, tuple[str, str]],
    suf_splits: dict[str, tuple[str, str]],
) -> int:
    if not path.is_file():
        return 0
    count = 0
    for word, morphs in read_columns(path, ("word", "morphs")):
        pref, stem, suf = morphs.split(MORPH_SEPARATOR)
        pref_splits[word] = (pref, stem + suf)
        suf_splits[word] = (pref + stem, suf)
        count += 1
    return count


def _collect_boundaries(word: str, index: _WordIndex) -> _Boundaries:
    """Gather valid prefix/suffix boundaries from Stage 03b and 02."""
    acc = _BoundaryAcc(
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
        for nxt in _expand_boundary_state(state, index, acc):
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    return _Boundaries(
        pref_ends=frozenset(acc.pref_ends),
        suf_starts=frozenset(acc.suf_starts),
        pref_cuts=frozenset(acc.pref_cuts),
        suf_at={pos: frozenset(morphs) for pos, morphs in acc.suf_at.items()},
        direct_cuts=tuple(direct_cuts),
    )


def _valid_chain_end(
    start: int,
    end: int,
    parts: tuple[str, ...],
    boundaries: _Boundaries,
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


def _interfix_allowed(
    word: str,
    interfix: str,
    start: int,
    end: int,
    boundaries: _Boundaries,
) -> bool:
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


def _pick_longer(best: Chain | None, candidate: Chain) -> Chain:
    if best is None or candidate[1] - candidate[0] > best[1] - best[0]:
        return candidate
    return best


def _find_filtered_chain(
    word: str,
    boundaries: _Boundaries,
    suf_splits: dict[str, tuple[str, str]],
    config: _ChainConfig,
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
                and _valid_chain_end(
                    start, end, (*parts, seg), boundaries, suf_splits
                )
            ):
                best = _pick_longer(best, (start, end, (*parts, seg)))
            allowed = (
                config.first_stems if not parts else config.continue_stems
            )
            if seg not in allowed:
                continue
            for interfix in config.interfixes:
                if _interfix_allowed(word, interfix, start, end, boundaries):
                    walk(start, end + len(interfix), (*parts, seg, interfix))

    for start in sorted(boundaries.pref_ends):
        if start < len(word):
            walk(start, start, ())
    return best


def _format_compound_row(word: str, match: Chain) -> str:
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


def _o_combining_stems(
    derivations_seg_dir: Path,
    all_stems: set[str],
    min_stem_length: int,
) -> frozenset[str]:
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


def _load_splits(
    opts: CompoundDetectionOptions,
) -> tuple[
    dict[str, tuple[str, str]], dict[str, tuple[str, str]], dict[str, int]
]:
    """Read the prefix/suffix splits and count words per table."""
    seg_dir = opts.derivations_seg_dir
    pref_splits = _read_splits(seg_dir / _PREFIX_TABLE)
    suf_splits = _read_splits(seg_dir / _SUFFIX_TABLE)
    per_table = {
        _PREFIX_TABLE: len(pref_splits),
        _SUFFIX_TABLE: len(suf_splits),
    }
    both_path = seg_dir / _PREFIX_SUFFIX_TABLE
    both_count = _read_prefix_suffix_splits(both_path, pref_splits, suf_splits)
    if both_count or both_path.is_file():
        per_table[_PREFIX_SUFFIX_TABLE] = both_count
    return pref_splits, suf_splits, per_table


def detect_compounds(
    options: CompoundDetectionOptions | None = None,
) -> CompoundDetectionResult:
    """List derivationally split words and compounds by interfix."""
    t0 = time.perf_counter()
    opts = options if options is not None else CompoundDetectionOptions()
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    public_sources = public_source_mask(opts.sources_dir)
    (out / "compounds.tsv").unlink(missing_ok=True)
    (out / "compounds_other.tsv").unlink(missing_ok=True)

    seg_dir = opts.derivations_seg_dir
    pref_splits, suf_splits, per_table = _load_splits(opts)
    words = set(pref_splits) | set(suf_splits)
    ordered = sorted(words)
    masks: defaultdict[str, int] = defaultdict(int)
    for name in (_PREFIX_TABLE, _SUFFIX_TABLE, _PREFIX_SUFFIX_TABLE):
        for (word,), mask in read_source_masks(
            seg_dir / name, ("word",)
        ).items():
            masks[word] |= mask

    known = frozenset(
        words | read_column_set(seg_dir / NO_CUT_FILENAME, "word")
    )
    index = _WordIndex(
        pref_splits=pref_splits,
        suf_splits=suf_splits,
        known=known,
        parents_02=_load_relation_parents(opts.word_relations_dir),
    )

    all_stems = read_column_set(seg_dir / STEMS_FILENAME, "morph")
    word_stems = frozenset(all_stems & known)
    o_stems = word_stems | _o_combining_stems(
        seg_dir, all_stems, opts.min_stem_length
    )
    other_interfixes = tuple(
        "" if interfix == "0" else interfix
        for interfix in INTERFIXES
        if interfix != O_INTERFIX and (interfix != "0" or opts.zero_interfix)
    )
    cfg_o = _ChainConfig(
        first_stems=o_stems,
        last_stems=word_stems,
        continue_stems=o_stems | word_stems,
        interfixes=(O_INTERFIX,),
        min_stem_length=opts.min_stem_length,
    )
    cfg_other = _ChainConfig(
        first_stems=word_stems,
        last_stems=word_stems,
        continue_stems=word_stems,
        interfixes=other_interfixes,
        min_stem_length=opts.min_stem_length,
    )

    compounds_o: list[str] = []
    compounds_other: list[str] = []
    for word in ordered:
        sources = format_sources(masks[word])
        boundaries = _collect_boundaries(word, index)
        match_o = _find_filtered_chain(word, boundaries, suf_splits, cfg_o)
        if match_o is not None:
            compounds_o.append(
                f"{_format_compound_row(word, match_o)}\t{sources}"
            )
        match_other = _find_filtered_chain(
            word, boundaries, suf_splits, cfg_other
        )
        if match_other is not None:
            compounds_other.append(
                f"{_format_compound_row(word, match_other)}\t{sources}"
            )

    words_path = out / "words.tsv"
    compounds_o_path = out / COMPOUNDS_O_FILENAME
    compounds_other_path = out / "deferred" / "compounds_other.tsv"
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
                ((word, masks[word]) for word in ordered),
                TsvSampling(public_sources, opts.sample_modulus),
            ),
            "compounds_o": write_tsv_summary(
                out,
                compounds_o_path,
                [*_COMPOUND_COLUMNS, "sources"],
                compounds_o,
                TsvSampling(public_sources, opts.sample_modulus),
            ),
            "compounds_other": write_tsv_summary(
                out,
                compounds_other_path,
                [*_COMPOUND_COLUMNS, "sources"],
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
