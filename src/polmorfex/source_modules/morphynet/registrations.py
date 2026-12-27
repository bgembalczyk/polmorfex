"""Registrations of the ``morphynet`` source."""

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS

SPECS_BY_ID.register(
    "morphynet",
    SourceSpec.of("morphynet"),
)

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
