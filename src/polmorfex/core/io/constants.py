"""Names and patterns shared by the table writers."""

import re
from contextvars import ContextVar
from typing import TYPE_CHECKING

import pyarrow as pa

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

# Source name of rows defined by this project rather than imported.
PROJECT_SOURCE = "polmorfex"
EMAIL = re.compile(r"[\w.+-]@[\w-]+\.\w")
# Characters that a tab-separated cell cannot hold raw.
ESCAPE = re.compile(r'[\x00-\x1f"\\]')
COUNT_COLUMNS = ("morph", "words")
# Prefix of the public sample file kept beside a full table.
SAMPLE_PREFIX = "sample_"

# Constants for atomic publication of stage directories.
AT_FDCWD = -100
RENAME_EXCHANGE = 2
RENAME_SWAP = 2
RUN_MANIFEST_FILENAME = "RUN_MANIFEST.yaml"
HELD_ROOTS: ContextVar[frozenset[Path]] = ContextVar(
    "held_stage_roots", default=frozenset()
)
FINALIZER: ContextVar[Callable[[Path], None] | None] = ContextVar(
    "stage_finalizer", default=None
)

# Schema of the accepted lemma index written by ``write_lemma_index``.
LEMMA_INDEX_SCHEMA = pa.schema(
    [
        pa.field("lemma", pa.string(), nullable=False),
        pa.field("lemma_mask", pa.int64(), nullable=False),
        pa.field("homonyms", pa.string(), nullable=False),
    ]
)
