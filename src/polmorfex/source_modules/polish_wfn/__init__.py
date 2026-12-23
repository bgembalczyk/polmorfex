"""Registrations of ``polish_wfn``."""

from functools import partial

from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.adapters import wfn
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.pipeline.word_extraction.wfn import wfn as wfn_
from polmorfex.readers.lexical import PolishWfnReader
from polmorfex.readers.registry import READERS_BY_ID

SAMPLE_FIELDS.register(
    "polish_wfn",
    ("word",),
)

LIFTS.register(
    "polish_wfn",
    Lift(frozenset({"field_3", "field_4"})),
)

ADAPTERS.register(
    "polish_wfn",
    partial(adapt, adapter=wfn),
)

SOURCE_READERS.register(
    "polish_wfn",
    wfn_,
)

READERS_BY_ID.register(
    "polish_wfn",
    PolishWfnReader,
)
