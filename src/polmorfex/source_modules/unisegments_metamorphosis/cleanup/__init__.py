"""Stage 00b compaction of the UniSegments word table."""

from .compaction import UniSegmentsCompaction
from .constants import (
    COMPACT_COLUMNS,
    INCONSISTENT_ANIMACY_REASON,
    SEGMENTATION_MISMATCH_REASON,
    UD_FEATURES,
    UNRESTORABLE_FEATURES_REASON,
)

__all__ = [
    "COMPACT_COLUMNS",
    "INCONSISTENT_ANIMACY_REASON",
    "SEGMENTATION_MISMATCH_REASON",
    "UD_FEATURES",
    "UNRESTORABLE_FEATURES_REASON",
    "UniSegmentsCompaction",
]
