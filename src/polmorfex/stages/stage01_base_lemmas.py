"""Stage 01: collect all unique base lemmas across imported sources."""

from pathlib import Path

from polmorfex.stages.common import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    LEMMAS_FILENAME,
    SOURCE_BITS,
    STANDARD_FILTERS,
    StageConfig,
    StageResult,
    build_vocabulary_stage,
)

DEFAULT_OUTPUT_DIR = Path("data/stages/01_base_lemmas")
DEFAULT_SAMPLE_MODULUS = 100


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
            f"stripped, case variants merged) collected across all "
            f"{len(SOURCE_BITS)} imported "
            "Polish datasets, excluding entries with non-Latin letters "
            "(Cyrillic, Greek, etc.) or starting with punctuation or symbols."
        ),
        item_column="lemma",
        output_filename=LEMMAS_FILENAME,
        sample_modulus=sample_modulus,
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=output_dir,
        filters=STANDARD_FILTERS,
    )
    return build_vocabulary_stage(cfg, workers=workers)
