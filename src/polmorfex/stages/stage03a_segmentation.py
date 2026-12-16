"""Stage 03a: split Stage 02 pairs with a known affix into morphs.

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
"""

import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.output import read_columns
from polmorfex.stages.sampling import in_canary_sample, in_pair_sample
from polmorfex.stages.stage02_tables import write_tsv
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

DEFAULT_OUTPUT_DIR = Path("data/stages/03a_segmentations")
_SEPARATOR = "+"
_COLUMNS = ["word", "morphs"]
_AFFIX_TYPES = ("prefix", "suffix", "prefix_suffix")
_MORPH_LISTS = ("prefixes", "suffixes", "stems")
# The Polish interfixes; ``0`` is the empty one.
INTERFIXES = ("o", "i", "y", "u", "0")
_AMBIGUOUS_CUT_COLUMNS = ["word", "morphs", "reason"]
_DEFERRED_COLUMNS = [
    "word",
    "base_lemma",
    "relation",
    "morpheme",
    "affix_type",
    "reason",
]


class Reason(StrEnum):
    """Why a pair could not be split."""

    STEM_MISMATCH = "stem_mismatch"
    PREFIX_MISMATCH = "prefix_mismatch"
    AFFIX_NOT_IN_WORD = "affix_not_in_word"
    PLUS_IN_WORD = "plus_in_word"


# Cut positions in the word and in its base lemma. A position equal to
# the length of the string means no cut there.
type Split = tuple[int, int]


def split_suffix(word: str, base: str, suffix: str) -> Split | Reason:
    """``word = stem + suffix``; the stem must also start ``base``."""
    stem = word.removesuffix(suffix)
    if stem == word or not stem:
        return Reason.AFFIX_NOT_IN_WORD
    if not base.startswith(stem):
        return Reason.STEM_MISMATCH
    return len(stem), len(stem)


def split_prefix(word: str, base: str, prefix: str) -> Split | Reason:
    """``word = prefix + base``, with the base unchanged."""
    if word == prefix or not word.startswith(prefix):
        return Reason.AFFIX_NOT_IN_WORD
    if word != prefix + base:
        return Reason.PREFIX_MISMATCH
    return len(prefix), len(base)


def segment(word: str, cuts: set[int]) -> str:
    """Render ``word`` cut at every position in ``cuts`` inside it."""
    inner = sorted(cut for cut in cuts if 0 < cut < len(word))
    bounds = [0, *inner, len(word)]
    return _SEPARATOR.join(word[start:end] for start, end in pairwise(bounds))


@dataclass(frozen=True, slots=True)
class Stage03aOptions:
    """Paths and sampling parameters for Stage 03a."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = 10
    alternation_sample_modulus: int = 5


@dataclass(frozen=True, slots=True)
class Stage03aResult:
    """Summary of a completed Stage 03a build."""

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


class _Table:
    """A TSV written row by row, together with its canary sample."""

    def __init__(
        self,
        stack: ExitStack,
        path: Path,
        sample_path: Path,
        columns: list[str],
    ) -> None:
        self.path = path
        self.sample_path = sample_path
        self.columns = columns
        self.rows = 0
        self.sample_rows = 0
        self._full = self._open(stack, path)
        self._sample = self._open(stack, sample_path)

    def _open(self, stack: ExitStack, path: Path) -> TextIO:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = stack.enter_context(
            path.open("w", encoding="utf-8", newline="\n")
        )
        handle.write("\t".join(self.columns) + "\n")
        return handle

    def write(self, values: tuple[str, ...], *, sampled: bool) -> None:
        line = "\t".join(values) + "\n"
        self._full.write(line)
        self.rows += 1
        if sampled:
            self._sample.write(line)
            self.sample_rows += 1

    def summary(self, root: Path) -> dict[str, object]:
        """Describe the closed files for ``SUMMARY.yaml``."""
        return {
            "path": self.path.relative_to(root).as_posix(),
            "rows": self.rows,
            "bytes": self.path.stat().st_size,
            "sha256": compute_sha256(self.path),
            "columns": list(self.columns),
            "sample_file": {
                "path": self.sample_path.relative_to(root).as_posix(),
                "rows": self.sample_rows,
                "sha256": compute_sha256(self.sample_path),
            },
        }


@dataclass(frozen=True, slots=True)
class _Pair:
    word: str
    base: str
    relation: str
    morpheme: str
    affix_type: str
    split: Split | Reason


def _affixed_pairs(path: Path, relation: str) -> Iterator[_Pair]:
    columns = ("word", "base_lemma", "morpheme", "affix_type")
    for word, base, morpheme, affix_type in read_columns(path, columns):
        if affix_type == "suffix":
            split = split_suffix(word, base, morpheme)
        elif affix_type == "prefix":
            split = split_prefix(word, base, morpheme)
        else:
            msg = f"Unsupported affix_type '{affix_type}' in {path}"
            raise ValueError(msg)
        yield _Pair(word, base, relation, morpheme, affix_type, split)


@dataclass(slots=True)
class _CutSets:
    all_words: set[str]
    direct_prefix: defaultdict[str, set[int]]
    direct_suffix: defaultdict[str, set[int]]
    base_end: defaultdict[str, set[int]]


@dataclass(slots=True)
class _SortedOutputs:
    several: list[str]
    uncut: list[str]
    ambiguous: list[str]
    ambiguous_reasons: Counter[str]


@dataclass(slots=True)
class _SortContext:
    tables: dict[str, _Table]
    morph_counts: dict[str, Counter[str]]
    sample_modulus: int
    out: _SortedOutputs


def _classify_direct_word(
    word: str,
    prefs: set[int],
    suffs: set[int],
    sctx: _SortContext,
) -> None:
    out = sctx.out
    if len(prefs) > 1:
        morphs = segment(word, prefs | suffs)
        out.ambiguous.append(f"{word}\t{morphs}\tmultiple_prefix_cuts")
        out.ambiguous_reasons["multiple_prefix_cuts"] += 1
        return
    if len(suffs) > 1:
        morphs = segment(word, prefs | suffs)
        out.several.append(f"{word}\t{morphs}")
        return
    if len(prefs) == 1 and not suffs:
        morphs = segment(word, prefs)
        sctx.tables["prefix"].write(
            (word, morphs),
            sampled=in_canary_sample(word, sctx.sample_modulus),
        )
        head, tail = morphs.split(_SEPARATOR)
        sctx.morph_counts["prefixes"][head] += 1
        sctx.morph_counts["stems"][tail] += 1
        return
    if len(suffs) == 1 and not prefs:
        morphs = segment(word, suffs)
        sctx.tables["suffix"].write(
            (word, morphs),
            sampled=in_canary_sample(word, sctx.sample_modulus),
        )
        head, tail = morphs.split(_SEPARATOR)
        sctx.morph_counts["stems"][head] += 1
        sctx.morph_counts["suffixes"][tail] += 1
        return
    p_cut = next(iter(prefs))
    s_cut = next(iter(suffs))
    if p_cut >= s_cut:
        morphs = segment(word, prefs | suffs)
        out.ambiguous.append(f"{word}\t{morphs}\toverlapping_affixes")
        out.ambiguous_reasons["overlapping_affixes"] += 1
        return
    morphs = segment(word, {p_cut, s_cut})
    sctx.tables["prefix_suffix"].write(
        (word, morphs),
        sampled=in_canary_sample(word, sctx.sample_modulus),
    )
    pref_part, stem_part, suff_part = morphs.split(_SEPARATOR)
    sctx.morph_counts["prefixes"][pref_part] += 1
    sctx.morph_counts["stems"][stem_part] += 1
    sctx.morph_counts["suffixes"][suff_part] += 1


def _sort_words(
    cut_sets: _CutSets,
    tables: dict[str, _Table],
    morph_counts: dict[str, Counter[str]],
    sample_modulus: int,
) -> _SortedOutputs:
    """Route every word to active, deferred, or linguistic outputs."""
    out = _SortedOutputs(
        several=[],
        uncut=[],
        ambiguous=[],
        ambiguous_reasons=Counter(),
    )
    sctx = _SortContext(tables, morph_counts, sample_modulus, out)
    for word in sorted(cut_sets.all_words):
        prefs = cut_sets.direct_prefix.get(word, set())
        suffs = cut_sets.direct_suffix.get(word, set())
        if prefs or suffs:
            _classify_direct_word(word, prefs, suffs, sctx)
            continue
        bases = cut_sets.base_end.get(word, set())
        if not bases:
            out.uncut.append(word)
        elif len(bases) == 1:
            morphs = segment(word, bases)
            tables["suffix"].write(
                (word, morphs),
                sampled=in_canary_sample(word, sample_modulus),
            )
            head, tail = morphs.split(_SEPARATOR)
            morph_counts["stems"][head] += 1
            morph_counts["suffixes"][tail] += 1
        else:
            morphs = segment(word, bases)
            out.ambiguous.append(f"{word}\t{morphs}\tmultiple_base_cuts")
            out.ambiguous_reasons["multiple_base_cuts"] += 1
    return out


def _write_list(
    root: Path, path: Path, columns: list[str], rows: list[str]
) -> dict[str, object]:
    """Write a plain word list and describe it for the summary."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_tsv(path, columns, rows)
    return {
        "path": path.relative_to(root).as_posix(),
        "rows": len(rows),
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
        "columns": list(columns),
    }


def build_stage03a(options: Stage03aOptions | None = None) -> Stage03aResult:
    """Split derivational and ambiguous pairs."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage03aOptions()
    out = opts.output_dir
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "SUMMARY.yaml"
    summary_path.unlink(missing_ok=True)

    sources = (
        _affixed_pairs(opts.stage02_dir / "derivations.tsv", "derivation"),
        _affixed_pairs(opts.stage02_dir / "ambiguous.tsv", "ambiguous"),
    )
    segmented: Counter[str] = Counter()
    linguistic: Counter[str] = Counter()
    cut_sets = _CutSets(
        all_words=set(),
        direct_prefix=defaultdict(set),
        direct_suffix=defaultdict(set),
        base_end=defaultdict(set),
    )

    with ExitStack() as stack:
        tables = {
            affix_type: _Table(
                stack,
                out / f"{affix_type}_segmentations.tsv",
                out / f"sample_{affix_type}_segmentations.tsv",
                _COLUMNS,
            )
            for affix_type in _AFFIX_TYPES
        }
        alternations = _Table(
            stack,
            out / "linguistic" / "alternations.tsv",
            out / "linguistic" / "sample_alternations.tsv",
            _DEFERRED_COLUMNS,
        )
        for pairs in sources:
            for pair in pairs:
                split = pair.split
                if _SEPARATOR in pair.word or _SEPARATOR in pair.base:
                    split = Reason.PLUS_IN_WORD
                if isinstance(split, Reason):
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
                        sampled=in_pair_sample(
                            pair.word,
                            pair.base,
                            opts.alternation_sample_modulus,
                        ),
                    )
                    continue
                segmented[pair.relation] += 1
                word_cut, base_cut = split
                cut_sets.all_words.add(pair.word)
                cut_sets.all_words.add(pair.base)
                if 0 < word_cut < len(pair.word):
                    if pair.affix_type == "prefix":
                        cut_sets.direct_prefix[pair.word].add(word_cut)
                    else:
                        cut_sets.direct_suffix[pair.word].add(word_cut)
                if 0 < base_cut < len(pair.base):
                    cut_sets.base_end[pair.base].add(base_cut)

        morph_counts: dict[str, Counter[str]] = {
            name: Counter() for name in _MORPH_LISTS
        }
        sorted_out = _sort_words(
            cut_sets, tables, morph_counts, opts.sample_modulus
        )
    several_path = out / "deferred" / "several_cuts.tsv"
    ambiguous_path = out / "linguistic" / "ambiguous_cuts.tsv"
    uncut_path = out / "no_cut.tsv"
    several_summary = _write_list(
        out, several_path, _COLUMNS, sorted_out.several
    )
    ambiguous_summary = _write_list(
        out, ambiguous_path, _AMBIGUOUS_CUT_COLUMNS, sorted_out.ambiguous
    )
    uncut_summary = _write_list(out, uncut_path, ["word"], sorted_out.uncut)

    morph_summaries = {
        name: _write_list(
            out,
            out / f"{name}.tsv",
            ["morph", "words"],
            [f"{morph}\t{words}" for morph, words in sorted(counts.items())],
        )
        for name, counts in morph_counts.items()
    }

    interfixes_summary = _write_list(
        out, out / "interfixes.tsv", ["interfix"], list(INTERFIXES)
    )

    summary = {
        "stage": "03a_segmentations",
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
            **morph_summaries,
            "interfixes": interfixes_summary,
        },
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return Stage03aResult(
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
