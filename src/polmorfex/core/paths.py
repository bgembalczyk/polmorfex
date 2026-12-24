"""Default directories and canonical artifact names of the pipeline."""

from pathlib import Path

DEFAULT_SOURCES_DIR = Path("data/sources")
DEFAULT_DOWNLOADS_DIR = Path("data/downloads")
DEFAULT_STAGES_DIR = Path("data/stages")

RAW_SOURCES_DIRNAME = "00a_raw_sources"
SOURCE_WORDS_DIRNAME = "00b_source_words"
PARSED_SOURCES_DIRNAME = "00c_normalized_sources"

DEFAULT_RAW_SOURCES_DIR = DEFAULT_STAGES_DIR / RAW_SOURCES_DIRNAME
DEFAULT_SOURCE_WORDS_DIR = DEFAULT_STAGES_DIR / SOURCE_WORDS_DIRNAME
DEFAULT_PARSED_SOURCES_DIR = DEFAULT_STAGES_DIR / PARSED_SOURCES_DIRNAME

SUMMARY_FILENAME = "SUMMARY.yaml"
LEMMA_INDEX_FILENAME = "lemma_index.parquet"
