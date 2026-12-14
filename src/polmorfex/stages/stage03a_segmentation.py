"""Stage 03a: split Stage 02 word pairs into morphs.

Each pair is split on its own, so two pairs may split the same lemma
differently. ``+`` separates morphs and ``0`` is the empty ending.
"""

import os
import time
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.output import read_columns
from polmorfex.stages.sampling import in_pair_sample
from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

DEFAULT_OUTPUT_DIR = Path("data/stages/03a_segmentations")
_SEPARATOR = "+"
_EMPTY = "0"
_COLUMNS = [
    "word",
    "word_morphs",
    "base_lemma",
    "base_morphs",
    "relation",
    "affix_type",
]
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
    NO_COMMON_PREFIX = "no_common_prefix"
    PLUS_IN_WORD = "plus_in_word"


type Split = tuple[str, str]


def _join(*morphs: str) -> str:
    return _SEPARATOR.join(morphs)


def split_suffix(word: str, base: str, suffix: str) -> Split | Reason:
    """``word = stem + suffix``; the stem must also start ``base``."""
    stem = word.removesuffix(suffix)
    if stem == word or not stem:
        return Reason.AFFIX_NOT_IN_WORD
    if not base.startswith(stem):
        return Reason.STEM_MISMATCH
    return _join(stem, suffix), _join(stem, base[len(stem) :] or _EMPTY)


def split_prefix(word: str, base: str, prefix: str) -> Split | Reason:
    """``word = prefix + base``, with the base unchanged."""
    if word == prefix or not word.startswith(prefix):
        return Reason.AFFIX_NOT_IN_WORD
    if word != prefix + base:
        return Reason.PREFIX_MISMATCH
    return _join(prefix, base), _join(base, _EMPTY)


def split_inflection(word: str, base: str) -> Split | Reason:
    """Split both forms after their longest common prefix."""
    # Character-wise on purpose; commonpath() compares path components.
    stem = os.path.commonprefix([word, base])  # noqa: RUF071
    if not stem:
        return Reason.NO_COMMON_PREFIX
    size = len(stem)
    return (
        _join(stem, word[size:] or _EMPTY),
        _join(stem, base[size:] or _EMPTY),
    )


@dataclass(frozen=True, slots=True)
class Stage03aOptions:
    """Paths and sampling parameters for Stage 03a."""

    stage02_dir: Path = DEFAULT_STAGE02_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    inflection_sample_modulus: int = 1500
    derivation_sample_modulus: int = 20
    ambiguous_sample_modulus: int = 5
    alternation_sample_modulus: int = 5
    no_prefix_sample_modulus: int = 300


@dataclass(frozen=True, slots=True)
class Stage03aResult:
    """Summary of a completed Stage 03a build."""

    segmentations_path: Path
    summary_path: Path
    segmented: dict[str, int]
    deferred: dict[str, int]
    lemmas_with_conflicting_splits: int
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


def _inflection_pairs(path: Path) -> Iterator[_Pair]:
    for word, base in read_columns(path, ("word", "base_lemma")):
        split = split_inflection(word, base)
        yield _Pair(word, base, "inflection", "", "ending", split)


def build_stage03a(options: Stage03aOptions | None = None) -> Stage03aResult:
    """Split derivational, ambiguous, and inflectional pairs."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage03aOptions()
    out = opts.output_dir
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "SUMMARY.yaml"
    summary_path.unlink(missing_ok=True)

    sources = (
        (
            _affixed_pairs(opts.stage02_dir / "derivations.tsv", "derivation"),
            opts.derivation_sample_modulus,
        ),
        (
            _affixed_pairs(opts.stage02_dir / "ambiguous.tsv", "ambiguous"),
            opts.ambiguous_sample_modulus,
        ),
        (
            _inflection_pairs(opts.stage02_dir / "inflections.tsv"),
            opts.inflection_sample_modulus,
        ),
    )
    segmented: Counter[str] = Counter()
    deferred: Counter[str] = Counter()
    base_splits: dict[str, str] = {}
    conflicting: set[str] = set()

    with ExitStack() as stack:
        main = _Table(
            stack,
            out / "segmentations.tsv",
            out / "sample_segmentations.tsv",
            _COLUMNS,
        )
        alternations = _Table(
            stack,
            out / "deferred" / "alternations.tsv",
            out / "deferred" / "sample_alternations.tsv",
            _DEFERRED_COLUMNS,
        )
        no_prefix = _Table(
            stack,
            out / "deferred" / "no_common_prefix.tsv",
            out / "deferred" / "sample_no_common_prefix.tsv",
            _DEFERRED_COLUMNS,
        )
        for pairs, modulus in sources:
            for pair in pairs:
                split = pair.split
                if _SEPARATOR in pair.word or _SEPARATOR in pair.base:
                    split = Reason.PLUS_IN_WORD
                if isinstance(split, Reason):
                    deferred[split.value] += 1
                    table, step = (
                        (no_prefix, opts.no_prefix_sample_modulus)
                        if pair.relation == "inflection"
                        else (alternations, opts.alternation_sample_modulus)
                    )
                    table.write(
                        (
                            pair.word,
                            pair.base,
                            pair.relation,
                            pair.morpheme or "-",
                            pair.affix_type,
                            split.value,
                        ),
                        sampled=in_pair_sample(pair.word, pair.base, step),
                    )
                    continue
                segmented[pair.relation] += 1
                word_morphs, base_morphs = split
                if base_splits.setdefault(pair.base, base_morphs) != (
                    base_morphs
                ):
                    conflicting.add(pair.base)
                main.write(
                    (
                        pair.word,
                        word_morphs,
                        pair.base,
                        base_morphs,
                        pair.relation,
                        pair.affix_type,
                    ),
                    sampled=in_pair_sample(pair.word, pair.base, modulus),
                )

    summary = {
        "stage": "03a_segmentations",
        "description": (
            "Morph splits of Stage 02 pairs. Derivational and ambiguous "
            "pairs use the annotated affix and are deferred when the stem "
            "changes; inflectional pairs are split after their longest "
            "common prefix."
        ),
        "segmented": dict(segmented),
        "deferred": dict(sorted(deferred.items())),
        "lemmas_with_conflicting_splits": len(conflicting),
        "tables": {
            "segmentations": main.summary(out),
            "alternations": alternations.summary(out),
            "no_common_prefix": no_prefix.summary(out),
        },
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return Stage03aResult(
        segmentations_path=main.path,
        summary_path=summary_path,
        segmented=dict(segmented),
        deferred=dict(sorted(deferred.items())),
        lemmas_with_conflicting_splits=len(conflicting),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
