"""Stage 03b: split further the stems that are words split by Stage 03a.

``ręcznik+owy`` becomes ``ręcz+nik+owy`` because Stage 03a also has
``ręcz+nik``. Only stems are expanded, never affixes, and only from the
two split tables, so deferred splits are not used. A word stays in the
table (prefix or suffix) of its Stage 03a cut.
"""

import time
from collections import Counter
from dataclasses import dataclass
from functools import cache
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
_COLUMNS = ["word", "morphs"]
_AFFIX_TYPES = ("prefix", "suffix")

# A word's Stage 03a split: affix type and the two morphs.
type Splits = dict[str, tuple[str, str, str]]


def load_splits(stage03a_dir: Path) -> Splits:
    """Read the prefix and suffix tables of Stage 03a."""
    splits: Splits = {}
    for affix_type in _AFFIX_TYPES:
        path = stage03a_dir / f"{affix_type}_segmentations.tsv"
        for word, morphs in read_columns(path, _COLUMNS):
            if word in splits:
                msg = f"'{word}' is split twice; second time in {path}"
                raise ValueError(msg)
            head, tail = morphs.split(_SEPARATOR)
            splits[word] = (affix_type, head, tail)
    return splits


def expander(splits: Splits) -> Callable[[str], tuple[str, ...]]:
    """Return a function splitting a word as far as ``splits`` allow."""

    @cache
    def expand(word: str) -> tuple[str, ...]:
        if word not in splits:
            return (word,)
        affix_type, head, tail = splits[word]
        # A stem is shorter than its word, so the recursion ends.
        if affix_type == "prefix":
            return (head, *expand(tail))
        return (*expand(head), tail)

    return expand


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
    words: dict[str, int]
    expanded: dict[str, int]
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
    words: dict[str, int] = {}
    expanded: dict[str, int] = {}
    cuts_per_word: Counter[int] = Counter()
    tables: dict[str, object] = {}

    for affix_type in _AFFIX_TYPES:
        rows: list[str] = []
        sample: list[str] = []
        changed = 0
        for word, (kind, _, _) in splits.items():
            if kind != affix_type:
                continue
            morphs = expand(word)
            cuts_per_word[len(morphs) - 1] += 1
            changed += len(morphs) > 2  # noqa: PLR2004
            row = f"{word}\t{_SEPARATOR.join(morphs)}"
            rows.append(row)
            if in_canary_sample(word, opts.sample_modulus):
                sample.append(row)
        words[affix_type] = len(rows)
        expanded[affix_type] = changed
        path = out / f"{affix_type}_segmentations.tsv"
        sample_path = out / f"sample_{path.name}"
        write_tsv(path, _COLUMNS, rows)
        write_tsv(sample_path, _COLUMNS, sample)
        tables[f"{affix_type}_segmentations"] = {
            "path": path.name,
            "rows": len(rows),
            "sha256": compute_sha256(path),
            "columns": list(_COLUMNS),
            "sample_file": {
                "path": sample_path.name,
                "rows": len(sample),
                "sha256": compute_sha256(sample_path),
            },
        }

    summary = {
        "stage": "03b_expanded_segmentations",
        "description": (
            "Stage 03a splits in which a stem that is itself a split "
            "word is replaced by its morphs, recursively."
        ),
        "words": words,
        "words_expanded": expanded,
        "words_by_number_of_cuts": dict(sorted(cuts_per_word.items())),
        "tables": tables,
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return Stage03bResult(
        output_dir=out,
        summary_path=summary_path,
        words=words,
        expanded=expanded,
        cuts_per_word=dict(sorted(cuts_per_word.items())),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
