"""Stage 03b: the words that Stage 03a split into morphs."""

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

DEFAULT_OUTPUT_DIR = Path("data/stages/03b_words")
_TABLES = ("prefix_segmentations.tsv", "suffix_segmentations.tsv")


@dataclass(frozen=True, slots=True)
class Stage03bOptions:
    """Paths and sampling parameters for Stage 03b."""

    stage03a_dir: Path = DEFAULT_STAGE03A_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = 10


@dataclass(frozen=True, slots=True)
class Stage03bResult:
    """Summary of a completed Stage 03b build."""

    words_path: Path
    summary_path: Path
    words: dict[str, int]
    elapsed_seconds: float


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
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
