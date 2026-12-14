"""Stage 01: collect all unique base lemmas across imported sources."""

from dataclasses import dataclass
from pathlib import Path

from polmorfex.stages.common import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    StageConfig,
    StageResult,
    build_vocabulary_stage,
)
from polmorfex.stages.filters import STANDARD_FILTERS
from polmorfex.stages.output import LEMMAS_FILENAME
from polmorfex.stages.source_flags import SourceFlag

DEFAULT_OUTPUT_DIR = Path("data/stages/01_base_lemmas")
DEFAULT_SAMPLE_MODULUS = 100


@dataclass(frozen=True, slots=True)
class Stage01Options:
    """Paths and parameters for Stage 01."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_OUTPUT_DIR
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS
    workers: int | None = None


def build_stage01(options: Stage01Options | None = None) -> StageResult:
    """Build Stage 01 dataset containing filtered unique base lemmas."""
    opts = options if options is not None else Stage01Options()
    cfg = StageConfig(
        stage_name="01_base_lemmas",
        description=(
            "All unique lowercase alphabetic base lemmas (homonym suffixes "
            f"stripped, case variants merged) collected across all "
            f"{len(SourceFlag)} imported "
            "Polish datasets, excluding entries with non-Latin letters "
            "(Cyrillic, Greek, etc.) or starting with punctuation or symbols."
        ),
        item_column="lemma",
        output_filename=LEMMAS_FILENAME,
        sample_modulus=opts.sample_modulus,
        sources_dir=opts.sources_dir,
        downloads_dir=opts.downloads_dir,
        output_dir=opts.output_dir,
        filters=STANDARD_FILTERS,
    )
    return build_vocabulary_stage(cfg, workers=opts.workers)
