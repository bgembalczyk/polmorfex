"""Registrations of ``morphynet``."""

from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS

SAMPLE_FIELDS.register(
    "morphynet",
    ("source_word", "target_word"),
)

HEADERLESS.register(
    "morphynet",
    (
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
    ),
)
