"""Stage 03b: split further the stems that are words split by Stage 03a.

``ręcznik+owy`` becomes ``ręcz+nik+owy`` because Stage 03a also has
``ręcz+nik``. After the stems, a prefix that is a word of the prefix
table and a suffix that is a word of the suffix table are split too.
Only the two split tables are used, never the deferred splits. Both end
up in one list.

Each row is the word, then its split after each successive cut (empty
cells when there are fewer), then a (morph, type) pair per morph of the
last split. The cuts are ordered so that each one takes off the longest
fragment still possible (``ameryk+anka``, then ``ameryk+an+ka``). The
types are ``stem``, ``prefix`` (cut off before the stem) and ``suffix``
(cut off after it).
"""

import time
from bisect import bisect, insort
from collections import Counter
from dataclasses import dataclass
from functools import cache
from itertools import accumulate, chain, pairwise
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.output import read_columns
from polmorfex.stages.sampling import in_canary_sample
from polmorfex.stages.stage02_tables import write_tsv
from polmorfex.stages.stage03a_segmentation import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03A_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_OUTPUT_DIR = Path("data/stages/03b_expanded_segmentations")
_SEPARATOR = "+"
_INPUT_COLUMNS = ["word", "morphs"]
_AFFIX_TYPES = ("prefix", "suffix")

# A word's Stage 03a split: affix type and the two morphs.
type Splits = dict[str, tuple[str, str, str]]
# Pairs of a morph and its type, left to right.
type Morphs = tuple[tuple[str, str], ...]


def load_splits(stage03a_dir: Path) -> Splits:
    """Read the prefix and suffix tables of Stage 03a."""
    splits: Splits = {}
    for affix_type in _AFFIX_TYPES:
        path = stage03a_dir / f"{affix_type}_segmentations.tsv"
        for word, morphs in read_columns(path, _INPUT_COLUMNS):
            if word in splits:
                msg = f"'{word}' is split twice; second time in {path}"
                raise ValueError(msg)
            head, tail = morphs.split(_SEPARATOR)
            splits[word] = (affix_type, head, tail)
    return splits


def expander(splits: Splits) -> Callable[[str], Morphs]:
    """Return a function splitting a stem as far as ``splits`` allow."""

    @cache
    def expand(word: str) -> Morphs:
        if word not in splits:
            return ((word, "stem"),)
        affix_type, head, tail = splits[word]
        # A stem is shorter than its word, so the recursion ends.
        if affix_type == "prefix":
            return ((head, "prefix"), *expand(tail))
        return (*expand(head), (tail, "suffix"))

    return expand


def split_affixes(morphs: Morphs, splits: Splits) -> Morphs:
    """Split every affix that its own table splits."""

    def split(morph: str, kind: str) -> Morphs:
        affix_type, head, tail = splits.get(morph, ("", "", ""))
        if kind == "stem" or affix_type != kind:
            return ((morph, kind),)
        # Both halves stay on the same side of the stem.
        return (*split(head, kind), *split(tail, kind))

    return tuple(chain.from_iterable(split(*pair) for pair in morphs))


def cut_history(morphs: Morphs) -> list[str]:
    """Return the split after each cut, longest fragment first.

    A cut takes the part of a block away from the stem, or the longer
    part of a block of affixes. Ties go to the leftmost cut.
    """
    words = [morph for morph, _ in morphs]
    stem = [kind for _, kind in morphs].index("stem")
    ends = [0, *accumulate(map(len, words))]
    bounds = [0, len(words)]

    def fragment(cut: int) -> int:
        right = bisect(bounds, cut)
        start, end = bounds[right - 1], bounds[right]
        before, after = ends[cut] - ends[start], ends[end] - ends[cut]
        if start <= stem < cut:
            return after
        if cut <= stem < end:
            return before
        return max(before, after)

    history: list[str] = []
    free = list(range(1, len(words)))
    while free:
        best = max(free, key=fragment)
        free.remove(best)
        insort(bounds, best)
        history.append(
            _SEPARATOR.join("".join(words[a:b]) for a, b in pairwise(bounds))
        )
    return history


@dataclass(frozen=True, slots=True)
class Stage03bOptions:
    """Paths and sampling parameters for Stage 03b."""

    stage03a_dir: Path = DEFAULT_STAGE03A_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = 10


@dataclass(frozen=True, slots=True)
class Stage03bResult:
    """Summary of a completed Stage 03b build."""

    output_dir: Path
    summary_path: Path
    words: int
    expanded: int
    cuts_per_word: dict[int, int]
    elapsed_seconds: float


def build_stage03b(options: Stage03bOptions | None = None) -> Stage03bResult:
    """Substitute the splits of stems into the Stage 03a tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage03bOptions()
    out = opts.output_dir
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "SUMMARY.yaml"
    summary_path.unlink(missing_ok=True)

    splits = load_splits(opts.stage03a_dir)
    expand = expander(splits)
    rows: list[str] = []
    sample: list[str] = []
    expanded = 0
    cuts_per_word: Counter[int] = Counter()
    stemmed = {word: expand(word) for word in sorted(splits)}
    split = {
        word: split_affixes(morphs, splits) for word, morphs in stemmed.items()
    }
    affixes_split = sum(
        len(morphs) > len(stemmed[word]) for word, morphs in split.items()
    )
    depth = max(map(len, split.values()), default=1) - 1
    for word, morphs in split.items():
        history = cut_history(morphs)
        cuts_per_word[len(history)] += 1
        expanded += len(history) > 1
        history += [""] * (depth - len(history))
        row = "\t".join((word, *history, *chain.from_iterable(morphs)))
        rows.append(row)
        if in_canary_sample(word, opts.sample_modulus):
            sample.append(row)
    columns = ["word", *(f"split_{number}" for number in range(1, depth + 1))]
    for number in range(1, depth + 2):
        columns += [f"morph_{number}", f"type_{number}"]
    path = out / "segmentations.tsv"
    sample_path = out / "sample_segmentations.tsv"
    # Morph pairs are not padded: the whitespace hook would strip the
    # trailing tabs from the committed sample.
    write_tsv(path, columns, rows)
    write_tsv(sample_path, columns, sample)

    summary = {
        "stage": "03b_expanded_segmentations",
        "description": (
            "Stage 03a splits in which a stem, prefix or suffix that is "
            "itself a split word is replaced by its morphs, recursively."
        ),
        "words": len(rows),
        "words_expanded": expanded,
        "words_with_affixes_split": affixes_split,
        "words_by_number_of_cuts": dict(sorted(cuts_per_word.items())),
        "tables": {
            "segmentations": {
                "path": path.name,
                "rows": len(rows),
                "sha256": compute_sha256(path),
                "columns": columns,
                "sample_file": {
                    "path": sample_path.name,
                    "rows": len(sample),
                    "sha256": compute_sha256(sample_path),
                },
            },
        },
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return Stage03bResult(
        output_dir=out,
        summary_path=summary_path,
        words=len(rows),
        expanded=expanded,
        cuts_per_word=dict(sorted(cuts_per_word.items())),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
