"""The words of a record that put it in the public samples.

Every sample of the pipeline is chosen by word: a row is in it if the
hash of its word is divisible by ``SAMPLE_MODULUS``. The tables of
Stages 00a and 00b hold the records of the sources, which have one
word, or several. A record is in their samples if any of the words
named here is among the sampled words. This way the words of the
samples of Stage 00c and the later stages can be found in the records
they come from. The words are those that Stage 00c reads from the same
cells (``SOURCE_READERS`` in ``word_extraction``), except that a Kaikki
entry has its headword only, not the words of its lists.

Re-exports the public API of the :mod:`polmorfex.pipeline.sample_words`
package.
"""

from polmorfex.pipeline.sample_words.constants import RECORD_WORDS
from polmorfex.pipeline.sample_words.functions import (
    in_sample,
    listed_words,
    record_words,
    row_words,
    sample_key,
)
from polmorfex.pipeline.sample_words.types import RecordWords

__all__ = [
    "RECORD_WORDS",
    "RecordWords",
    "in_sample",
    "listed_words",
    "record_words",
    "row_words",
    "sample_key",
]
