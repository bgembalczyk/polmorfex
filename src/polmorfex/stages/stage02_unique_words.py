"""Stage 02: collect all unique words (forms and base lemmas)."""

import sys
from pathlib import Path

from polmorfex.stages.common import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    StageConfig,
    StageResult,
    build_vocabulary_stage,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/02_unique_words")
DEFAULT_SAMPLE_MODULUS = 1500


def build_stage02(
    *,
    sources_dir: Path = DEFAULT_SOURCES_DIR,
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS,
    workers: int | None = None,
) -> StageResult:
    """Build Stage 02 dataset containing all unique words."""
    cfg = StageConfig(
        stage_name="02_unique_words",
        description=(
            "All unique lowercase alphabetic words (inflected forms and base "
            "lemmas, case variants merged) collected across all 5 imported "
            "Polish datasets."
        ),
        mode="words",
        item_column="word",
        output_filename="words.tsv",
        sample_modulus=sample_modulus,
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=output_dir,
    )
    return build_vocabulary_stage(cfg, workers=workers)


def main() -> None:
    """Run Stage 02 builder with default repository paths."""
    result = build_stage02()
    sys.stdout.write(
        f"Stage 02 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): "
        f"{result.total_unique} unique words "
        f"(merged {result.case_variants_merged} case variants, "
        f"removed {result.total_removed}) -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


if __name__ == "__main__":
    main()
