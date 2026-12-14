"""Stage 03b: split further the stems that are words split by Stage 03a.

``ręcznik+owy`` becomes ``ręcz+nik+owy`` because Stage 03a also has
``ręcz+nik``. After the stems, a prefix that is a word of the prefix
table and a suffix that is a word of the suffix table are split too.
Only the two split tables are used, never the deferred splits. Both end
up in one list.

Each row is the word, then its split after each successive cut
(``anty+kopernikowski``, ``anty+kopernik+owski``; empty cells when there
are fewer), then a (morph, type) pair per morph of the last split. The
types are ``stem``, ``prefix`` (cut off before the stem) and ``suffix``
(cut off after it).
"""

import time
from collections import Counter
from dataclasses import dataclass
from functools import cache
from itertools import chain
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


def expander(splits: Splits) -> Callable[[str], tuple[Morphs, ...]]:
    """Return a function giving a word's splits, each one cut finer."""

    @cache
    def expand(word: str) -> tuple[Morphs, ...]:
        if word not in splits:
            return ()
        affix_type, head, tail = splits[word]
        affix, rest = (head, tail) if affix_type == "prefix" else (tail, head)
        # A stem is shorter than its word, so the recursion ends.
        inner = (((rest, "stem"),), *expand(rest))
        if affix_type == "prefix":
            return tuple(((affix, affix_type), *morphs) for morphs in inner)
        return tuple((*morphs, (affix, affix_type)) for morphs in inner)

    return expand


def split_affixes(
    steps: tuple[Morphs, ...], splits: Splits
) -> tuple[Morphs, ...]:
    """Append a step for every affix its own table splits."""
    morphs = list(steps[-1])
    index = 0
    while index < len(morphs):
        morph, kind = morphs[index]
        affix_type, head, tail = splits.get(morph, ("", "", ""))
        if affix_type == kind:
            # Both halves stay on the same side of the stem.
            morphs[index : index + 1] = [(head, kind), (tail, kind)]
            steps = (*steps, tuple(morphs))
        else:
            index += 1
    return steps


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
    all_steps = {
        word: split_affixes(expand(word), splits) for word in sorted(splits)
    }
    affixes_split = sum(
        len(steps) > len(expand(word)) for word, steps in all_steps.items()
    )
    depth = max(map(len, all_steps.values()), default=0)
    for word, steps in all_steps.items():
        cuts_per_word[len(steps)] += 1
        expanded += len(steps) > 1
        history = [
            _SEPARATOR.join(morph for morph, _ in morphs) for morphs in steps
        ]
        history += [""] * (depth - len(steps))
        row = "\t".join((word, *history, *chain.from_iterable(steps[-1])))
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
