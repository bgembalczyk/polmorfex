"""Stage 03b: the words that Stage 03a split, and the compounds in them.

A compound here is a word of the form ``before (stem interfix)+ stem
after``: two or more stems joined by interfixes (``aut+o+plagiat``),
where ``before`` and ``after`` are any fragments. Only stems that are
words themselves count, since many Stage 03a stems are cut-off forms.
"""

import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.output import read_columns
from polmorfex.stages.sampling import in_canary_sample
from polmorfex.stages.stage02_tables import write_tsv
from polmorfex.stages.stage03a_segmentation import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE03A_DIR,
)
from polmorfex.stages.stage03a_segmentation import INTERFIXES

DEFAULT_OUTPUT_DIR = Path("data/stages/03b_words")
_TABLES = ("prefix_segmentations.tsv", "suffix_segmentations.tsv")


@dataclass(frozen=True, slots=True)
class Stage03bOptions:
    """Paths and sampling parameters for Stage 03b."""

    stage03a_dir: Path = DEFAULT_STAGE03A_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = 10
    min_stem_length: int = 3
    zero_interfix: bool = False


@dataclass(frozen=True, slots=True)
class Stage03bResult:
    """Summary of a completed Stage 03b build."""

    words_path: Path
    summary_path: Path
    words: dict[str, int]
    compounds: int
    elapsed_seconds: float


type Chain = tuple[int, int, tuple[str, ...]]  # start, end, stems+interfixes


def find_chain(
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


def _column(path: Path, name: str) -> set[str]:
    return {value for (value,) in read_columns(path, (name,))}


def build_stage03b(options: Stage03bOptions | None = None) -> Stage03bResult:
    """List the words of the Stage 03a prefix and suffix tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else Stage03bOptions()
    out = opts.output_dir
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "SUMMARY.yaml"
    summary_path.unlink(missing_ok=True)

    words: set[str] = set()
    per_table: dict[str, int] = {}
    for name in _TABLES:
        rows = read_columns(opts.stage03a_dir / name, ("word", "morphs"))
        found = {word for word, _ in rows}
        per_table[name] = len(found)
        words |= found
    ordered = sorted(words)

    words_path = out / "words.tsv"
    sample_path = out / "sample_words.tsv"
    sample = [w for w in ordered if in_canary_sample(w, opts.sample_modulus)]

    known = words | _column(opts.stage03a_dir / "no_cut.tsv", "word")
    known |= _column(
        opts.stage03a_dir / "deferred" / "several_cuts.tsv", "word"
    )
    stems = frozenset(
        _column(opts.stage03a_dir / "stems.tsv", "morph") & known
    )
    interfixes = tuple(
        "" if interfix == "0" else interfix
        for interfix in INTERFIXES
        if interfix != "0" or opts.zero_interfix
    )
    compounds: list[str] = []
    for word in ordered:
        match = find_chain(word, stems, interfixes, opts.min_stem_length)
        if match:
            start, end, parts = match
            compounds.append(
                "\t".join(
                    (
                        word,
                        word[:start],
                        "+".join(parts),
                        word[end:],
                        str((len(parts) + 1) // 2),
                    )
                )
            )
    compounds_path = out / "compounds.tsv"
    # ``stems`` is last: the hook strips trailing empty cells.
    compound_columns = ["word", "before", "chain", "after", "stems"]
    write_tsv(compounds_path, compound_columns, compounds)
    write_tsv(words_path, ["word"], ordered)
    write_tsv(sample_path, ["word"], sample)

    summary = {
        "stage": "03b_words",
        "description": (
            "Words listed in the Stage 03a prefix and suffix "
            "segmentation tables."
        ),
        "words": len(ordered),
        "words_per_table": per_table,
        "compounds": len(compounds),
        "stems_that_are_words": len(stems),
        "min_stem_length": opts.min_stem_length,
        "zero_interfix": opts.zero_interfix,
        "tables": {
            "words": {
                "path": words_path.name,
                "rows": len(ordered),
                "sha256": compute_sha256(words_path),
                "columns": ["word"],
                "sample_file": {
                    "path": sample_path.name,
                    "rows": len(sample),
                    "sha256": compute_sha256(sample_path),
                },
            },
            "compounds": {
                "path": compounds_path.name,
                "rows": len(compounds),
                "sha256": compute_sha256(compounds_path),
                "columns": compound_columns,
            },
        },
    }
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return Stage03bResult(
        words_path=words_path,
        summary_path=summary_path,
        words=per_table | {"total": len(ordered)},
        compounds=len(compounds),
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
