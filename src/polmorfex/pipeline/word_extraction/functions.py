"""Functions of the ``word_extraction`` stage."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.pipeline.word_extraction.word_table import WordTable

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.word_extraction.raw_source import RawSource


def extract_words(raw: RawSource, directory: Path) -> Path:
    """Write the word table of ``raw`` into ``directory``.

    The table has one row per word, with the native cells of the record
    it comes from, and is returned as the path of ``words.tsv``.
    """
    with ExitStack() as stack:
        out = WordTable(stack, directory, raw.source, public=False)
        SOURCE_READERS[raw.source](raw, out)
    return directory / "words.tsv"
