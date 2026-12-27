"""JSONL record reading for Stage 00b."""

from polmorfex.core.constants import XML_ID
from polmorfex.pipeline.word_extraction.constants import (
    BASE_COLUMNS,
)
from polmorfex.pipeline.word_extraction.record import Record

__all__ = [
    "BASE_COLUMNS",
    "XML_ID",
    "Record",
]
