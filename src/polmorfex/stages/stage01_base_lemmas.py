"""Stage 01: collect all unique base lemmas across imported sources."""

import sys
from pathlib import Path

from polmorfex.stages.common import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    FilterRule,
    StageConfig,
    StageResult,
    build_vocabulary_stage,
    contains_cyrillic,
    contains_non_latin_letter,
    starts_with_punctuation,
    starts_with_symbol,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/01_base_lemmas")
DEFAULT_SAMPLE_MODULUS = 100

STAGE01_FILTERS: tuple[FilterRule, ...] = (
    FilterRule(
        name="contains_cyrillic",
        description="Exclude lemmas containing any Cyrillic character.",
        matches=contains_cyrillic,
    ),
    FilterRule(
        name="contains_non_latin_letter",
        description="Exclude lemmas containing any non-Latin letter.",
        matches=contains_non_latin_letter,
    ),
    FilterRule(
        name="starts_with_punctuation",
        description="Exclude lemmas starting with Unicode punctuation.",
        matches=starts_with_punctuation,
    ),
    FilterRule(
        name="starts_with_symbol",
        description="Exclude lemmas starting with a Unicode symbol.",
        matches=starts_with_symbol,
    ),
)


def build_stage01(
    *,
    sources_dir: Path = DEFAULT_SOURCES_DIR,
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS,
    workers: int | None = None,
) -> StageResult:
    """Build Stage 01 dataset containing filtered unique base lemmas."""
    cfg = StageConfig(
        stage_name="01_base_lemmas",
        description=(
            "All unique lowercase alphabetic base lemmas (homonym suffixes "
            "stripped, case variants merged) collected across all 5 imported "
            "Polish datasets, excluding entries with non-Latin letters "
            "(Cyrillic, Greek, etc.) or starting with punctuation or symbols."
        ),
        mode="lemmas",
        item_column="lemma",
        output_filename="lemmas.tsv",
        sample_modulus=sample_modulus,
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=output_dir,
        filters=STAGE01_FILTERS,
    )
    return build_vocabulary_stage(cfg, workers=workers)


def main() -> None:
    """Run Stage 01 builder with default repository paths."""
    result = build_stage01()
    sys.stdout.write(
        f"Stage 01 complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): "
        f"{result.total_unique} unique base lemmas "
        f"(merged {result.case_variants_merged} case variants, "
        f"removed {result.total_removed}) -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


if __name__ == "__main__":
    main()
