"""Functions of the sample-words package."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.constants import (
    SAMPLE_FIELDS,
    SAMPLE_LISTED_FIELDS,
    SAMPLE_SEPARATORS,
    SAMPLE_TOKEN_COLUMNS,
)
from polmorfex.pipeline.sample_words.constants import RECORD_WORDS

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping


def listed_words(value: object, *, listed: bool) -> list[str]:
    """Return the words in a cell of text, without empty ones.

    In a list a ``-`` stands for no word; a single cell, such as the
    token of a corpus, is a word even if it is a dash.
    """
    if not isinstance(value, str):
        return []
    parts = SAMPLE_SEPARATORS.split(value) if listed else [value]
    return [
        word
        for part in parts
        if (word := part.strip()) and not (listed and word == "-")
    ]


def record_words(source: str, record: Mapping[str, Any]) -> list[str]:
    """Return the words of a record of Stage 00a, or ``[]``."""
    if (custom := RECORD_WORDS.get(source)) is not None:
        return custom(record)
    words: list[str] = []
    for field in SAMPLE_FIELDS.get(source, ()):
        words += listed_words(
            record.get(field), listed=field in SAMPLE_LISTED_FIELDS
        )
    return words


def row_words(
    source: str, cells: Mapping[str, str], json_columns: Collection[str]
) -> list[str]:
    """Return the words of a row of Stage 00b, or ``[]``.

    A row of tokens has the word of its token only.
    """
    column = SAMPLE_TOKEN_COLUMNS.get(source)
    fields: tuple[str, ...] = (
        (column,) if column else SAMPLE_FIELDS.get(source, ())
    )
    words: list[str] = []
    for field in fields:
        cell = cells.get(field, "")
        value: object = cell
        if field in json_columns and cell:
            value = json.loads(cell)
        words += listed_words(
            value, listed=field in SAMPLE_LISTED_FIELDS and not column
        )
    return words


def in_sample(words: Iterable[str]) -> bool:
    """Tell whether any of the ``words`` is in the canary sample."""
    return any(in_canary_sample(word, SAMPLE_MODULUS) for word in words)


def sample_key(words: list[str], fallback: object) -> str:
    """Return the word that orders a record when its sample is cut.

    A record without words (a synset of the wordnet, say) is ordered,
    and sampled, by its ``fallback``.
    """
    if words:
        return words[0]
    return fallback if isinstance(fallback, str) else repr(fallback)
