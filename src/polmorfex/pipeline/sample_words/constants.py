"""Constants of the sample-words package."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.sample_words.types import RecordWords

# Sources whose words are not in the plain fields of their records.
RECORD_WORDS: SourceRegistry[RecordWords] = SourceRegistry("RECORD_WORDS")

__all__ = [
    "RECORD_WORDS",
]
