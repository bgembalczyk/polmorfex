"""The words of a record that put it in the public samples.

Every sample of the pipeline is chosen by word: a row is in it if the
hash of its word is divisible by ``SAMPLE_MODULUS``. The tables of
Stages 00a and 00b hold the records of the sources, which have one
word, or several. A record is in their samples if any of the words
named here is among the sampled words, so that the words of the samples
of Stage 00c and the later stages can be found in the records they come
from. The words are those that Stage 00c reads from the same cells
(``SOURCE_READERS`` in ``word_extraction``), except that a Kaikki entry
has its headword only, not the words of its lists.
"""

import json
import re
from typing import TYPE_CHECKING, Any

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.ccpl_table import split_record

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

# The columns that name the words of a record, by source.
FIELDS: dict[str, tuple[str, ...]] = {
    "it_english_borrowings": ("english", "polonized", "polish_equivalent"),
    "kaikki_enwiktionary": ("word",),
    "kaikki_plwiktionary": ("word",),
    "klauze_dog_names": ("derivative", "gloss"),
    "morphynet": ("source_word", "target_word"),
    "obserwatorium_uw": ("headword",),
    "ojikm_slownik": ("headword",),
    "plwordnet": ("written_form",),
    "polimorf": ("form",),
    "polish_wfn": ("word",),
    "sgjp": ("form",),
    "slangu_pl": ("headword",),
    "unisegments_metamorphosis": ("form",),
    "wiktionary_prefixes": ("prefix", "variants", "examples"),
    "wiktionary_suffixes": ("suffix", "variants", "examples"),
    "zabawa_english_loans": ("loan", "english_model"),
}
# The columns with several words, which are separated by ``/,;``.
LISTED = frozenset(
    {
        "english",
        "english_model",
        "examples",
        "loan",
        "polish_equivalent",
        "polonized",
        "variants",
    }
)
# Sources whose rows of Stage 00b are tokens, and the column of a token.
TOKEN_COLUMNS = {"ccpl": "orth", "nkjp1m": "tokens"}
SEPARATORS = re.compile(r"[/,;]")


def listed_words(value: object, *, listed: bool) -> list[str]:
    """Return the words in a cell of text, without empty ones.

    In a list a ``-`` stands for no word; a single cell, such as the
    token of a corpus, is a word even if it is a dash.
    """
    if not isinstance(value, str):
        return []
    parts = SEPARATORS.split(value) if listed else [value]
    return [
        word
        for part in parts
        if (word := part.strip()) and not (listed and word == "-")
    ]


def orth_texts(node: object) -> Iterable[str]:
    """Yield the text of the ``orth`` elements of a CCL tree."""
    stack = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            if item.get("tag") == "orth" and isinstance(item.get("text"), str):
                yield item["text"]
            stack.extend(reversed(item.get("children") or []))


def ccpl_words(record: Mapping[str, Any]) -> list[str]:
    """Return the forms of the tokens of a CCPL sentence.

    The tokens of one verb form are the form that Stage 00b merges them
    into, as the table of Stage 00b has a row of the merged token. The
    tokens of a document that is not XML are the ones it recovers.
    """
    tree = record.get("record")
    cells = {
        "id": "",
        "record": json.dumps(tree, ensure_ascii=False),
        "dataset": "",
    }
    try:
        row = split_record(cells)
    except ValueError:
        # Stage 00b refuses such a sentence; here it only has to be
        # sampled, so it keeps the forms of its tokens as they are.
        return list(orth_texts(tree))
    return [orth for orth in json.loads(row["orth"] or "[]") if orth]


def record_words(source: str, record: Mapping[str, Any]) -> list[str]:
    """Return the words of a record of Stage 00a, or ``[]``."""
    if source == "ccpl":
        return ccpl_words(record)
    if source == "nkjp1m":
        tokens = record.get("tokens")
        return [t for t in tokens if t] if isinstance(tokens, list) else []
    words: list[str] = []
    for field in FIELDS.get(source, ()):
        words += listed_words(record.get(field), listed=field in LISTED)
    return words


def row_words(
    source: str, cells: Mapping[str, str], json_columns: Collection[str]
) -> list[str]:
    """Return the words of a row of Stage 00b, or ``[]``.

    A row of tokens has the word of its token only.
    """
    column = TOKEN_COLUMNS.get(source)
    fields = (column,) if column else FIELDS.get(source, ())
    words: list[str] = []
    for field in fields:
        cell = cells.get(field, "")
        value: object = cell
        if field in json_columns and cell:
            value = json.loads(cell)
        words += listed_words(value, listed=field in LISTED and not column)
    return words


def in_sample(words: Iterable[str]) -> bool:
    """Tell whether any of the ``words`` is in the canary sample."""
    return any(in_canary_sample(word, SAMPLE_MODULUS) for word in words)


def sample_key(words: list[str], fallback: object) -> str:
    """Return the word that orders a record when its sample is cut.

    A record without words (a synset of the wordnet, say) is ordered,
    and sampled, by its ``fallback``.
    """
    return words[0] if words else str(fallback)
