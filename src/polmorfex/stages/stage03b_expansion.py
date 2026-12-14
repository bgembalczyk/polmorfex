"""Stage 03b: split further the stems that are words split by Stage 03a.

``ręcznik+owy`` becomes ``ręcz+nik+owy`` because Stage 03a also has
``ręcz+nik``. Only stems are expanded, never affixes, and only from the
two split tables, so deferred splits are not used. Both tables end up in
one list.

Each row is the word followed by a (morph, type) pair per morph. The
types are ``prefix``, ``suffix``, ``stem`` and ``other_affix``: what a
suffix cut leaves on the base word, such as the ``ać`` of
``abdykow+ać``, which no source names as a suffix of that word.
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
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)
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


def load_suffixed(stage02_dir: Path) -> set[tuple[str, str]]:
    """Read the (word, suffix) pairs that Stage 02 annotates."""
    columns = ("word", "morpheme", "affix_type")
    return {
        (word, morpheme)
        for name in ("derivations.tsv", "ambiguous.tsv")
        for word, morpheme, affix_type in read_columns(
            stage02_dir / name, columns
        )
        if affix_type == "suffix"
    }


def expander(
    splits: Splits, suffixed: set[tuple[str, str]]
) -> Callable[[str], Morphs]:
    """Return a function splitting a word as far as ``splits`` allow."""

    @cache
    def expand(word: str) -> Morphs:
        if word not in splits:
            return ((word, "stem"),)
        affix_type, head, tail = splits[word]
        # A stem is shorter than its word, so the recursion ends.
        if affix_type == "prefix":
            return ((head, "prefix"), *expand(tail))
        kind = "suffix" if (word, tail) in suffixed else "other_affix"
        return (*expand(head), (tail, kind))

    return expand


@dataclass(frozen=True, slots=True)
class Stage03bOptions:
    """Paths and sampling parameters for Stage 03b."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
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
    expand = expander(splits, load_suffixed(opts.stage02_dir))
    rows: list[str] = []
    sample: list[str] = []
    expanded = 0
    cuts_per_word: Counter[int] = Counter()
    for word in sorted(splits):
        morphs = expand(word)
        cuts_per_word[len(morphs) - 1] += 1
        expanded += len(morphs) > 2  # noqa: PLR2004
        row = "\t".join((word, *chain.from_iterable(morphs)))
        rows.append(row)
        if in_canary_sample(word, opts.sample_modulus):
            sample.append(row)
    columns = ["word"]
    for number in range(1, max(cuts_per_word, default=0) + 2):
        columns += [f"morph_{number}", f"type_{number}"]
    path = out / "segmentations.tsv"
    sample_path = out / "sample_segmentations.tsv"
    # Rows are not padded: trailing tabs would be stripped from the
    # committed sample by the whitespace hook.
    write_tsv(path, columns, rows)
    write_tsv(sample_path, columns, sample)

    summary = {
        "stage": "03b_expanded_segmentations",
        "description": (
            "Stage 03a splits in which a stem that is itself a split "
            "word is replaced by its morphs, recursively."
        ),
        "words": len(rows),
        "words_expanded": expanded,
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
