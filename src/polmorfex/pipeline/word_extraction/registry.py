"""The ``SOURCE_READERS`` registry of the ``word_extraction`` stage."""

from functools import partial
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline.word_extraction.ccpl import ccpl
from polmorfex.pipeline.word_extraction.kaikki import kaikki
from polmorfex.pipeline.word_extraction.korba import korba
from polmorfex.pipeline.word_extraction.native import (
    native_words,
    nkjp,
    token_words,
)
from polmorfex.pipeline.word_extraction.slang import mtg, psych, youth
from polmorfex.pipeline.word_extraction.wfn import wfn
from polmorfex.pipeline.word_extraction.wordnet import wordnet

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Extractor

# Register one source at a time; each has its own native word table.
SOURCE_READERS: SourceRegistry[Extractor] = SourceRegistry(
    "SOURCE_READERS",
    {
        "8tags": partial(token_words, field="sentence", json_cells=True),
        "ban_pl": partial(token_words, field="Text", json_cells=False),
        "ban_pl_vulgarisms": partial(
            native_words, fields=("text",), tables=("lines",)
        ),
        "ccpl": ccpl,
        "it_english_borrowings": partial(
            native_words,
            fields=("english", "polonized", "polish_equivalent"),
            lists=("english", "polonized", "polish_equivalent"),
        ),
        "kaikki_enwiktionary": kaikki,
        "kaikki_plwiktionary": kaikki,
        "klauze_dog_names": partial(
            native_words, fields=("derivative", "gloss")
        ),
        "korba": korba,
        "morphynet": partial(
            native_words, fields=("source_word", "target_word")
        ),
        "mtg_sociolect_wojcik": mtg,
        "nkjp1m": nkjp,
        "obserwatorium_uw": partial(
            native_words,
            fields=("headword",),
            tables=("records", "redirects"),
        ),
        "ojikm_korpus": partial(token_words, field="context", json_cells=True),
        "ojikm_slownik": partial(native_words, fields=("headword",)),
        "plwordnet": wordnet,
        "polimorf": partial(native_words, fields=("form",)),
        "polish_wfn": wfn,
        "polish_youth_slang_classification": youth,
        "psychatog_mtg_slang": psych,
        "sgjp": partial(native_words, fields=("form",)),
        "slangu_pl": partial(native_words, fields=("headword",)),
        "unisegments_metamorphosis": partial(native_words, fields=("form",)),
        "wiktionary_prefixes": partial(
            native_words,
            fields=("prefix", "variants", "examples"),
            lists=("variants", "examples"),
        ),
        "wiktionary_suffixes": partial(
            native_words,
            fields=("suffix", "variants", "examples"),
            tables=("records", "suffix_forms"),
            lists=("variants", "examples"),
        ),
        "zabawa_english_loans": partial(
            native_words,
            fields=("loan", "english_model"),
            lists=("loan", "english_model"),
        ),
    },
)
