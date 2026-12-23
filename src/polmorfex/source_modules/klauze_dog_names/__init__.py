"""Registrations of ``klauze_dog_names``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.adapters import dog
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS

SPECS_BY_ID.register(
    "klauze_dog_names",
    SourceSpec.of("klauze_dog_names", Capability.RELATIONS),
)

DISABLED_BY_DEFAULT.register("klauze_dog_names")

SAMPLE_FIELDS.register(
    "klauze_dog_names",
    ("derivative", "gloss"),
)

ADAPTERS.register(
    "klauze_dog_names",
    partial(adapt, adapter=dog),
)

SOURCE_READERS.register(
    "klauze_dog_names",
    partial(native_words, fields=("derivative", "gloss")),
)
