"""Key tables of the Kaikki Wiktionary PL source."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.keys import Keys

if TYPE_CHECKING:
    from collections.abc import Mapping

KAIKKI_PL_LISTS = Keys(
    {
        "antonyms": ("word", "sense_index", "tags", "topics", "raw_tags"),
        "categories": ("name", "kind", "parents", "source", "orig"),
        "forms": ("form", "tags", "sense_index", "raw_tags"),
        "holonyms": ("word", "sense_index", "tags", "topics"),
        "hypernyms": ("word", "sense_index", "topics", "tags", "raw_tags"),
        "hyphenations": ("parts",),
        "hyponyms": ("word", "sense_index", "tags", "raw_tags", "topics"),
        "meronyms": ("word", "sense_index", "tags", "topics", "raw_tags"),
        "related": (
            "word",
            "sense_index",
            "tags",
            "translation",
            "raw_tags",
            "topics",
        ),
        "senses": (
            "glosses",
            "sense_index",
            "examples",
            "id",
            "topics",
            "notes",
            "raw_tags",
            "tags",
            "form_of",
            "categories",
            "attestations",
        ),
        "senses.categories": ("name", "kind", "parents", "source", "orig"),
        "senses.form_of": ("word",),
        "sounds": (
            "ipa",
            "tags",
            "audio",
            "ogg_url",
            "mp3_url",
            "wav_url",
            "homophone",
            "oga_url",
            "sense_index",
        ),
        "synonyms": (
            "word",
            "sense_index",
            "tags",
            "topics",
            "raw_tags",
            "translation",
        ),
    }
)


KAIKKI_PL_SKIP: Mapping[str, tuple[str, ...]] = {
    "related": ("translation", "topics"),
    "senses": ("examples", "notes", "attestations"),
}


KAIKKI_PL_DEPTHS: dict[str, int] = {
    "senses.categories": 2,
    "senses.form_of": 2,
}


KAIKKI_PL_DROP = frozenset(
    {
        "lang",
        "lang_code",
        "proverbs",
        "translations",
        "holonyms",
        "meronyms",
        "hyphenations",
        "sounds",
        "antonyms",
        "hypernyms",
        "hyponyms",
        "synonyms",
    }
)


KAIKKI_PL_SPARSE_COLUMNS: tuple[str, ...] = (
    "categories.parents",
    "forms.raw_tags",
    "raw_tags",
    "related.raw_tags",
    "senses.raw_tags",
    "senses.form_of.word",
    "senses.categories.parents",
    "senses.categories.orig",
)


KAIKKI_PL_REQUIRED_COLUMNS: tuple[str, ...] = ("pos_title",)


# Columns expected to hold a constant value in active Kaikki PL rows;
# non-matching rows move to ``deferred/`` and the columns are stored
# once in ``SUMMARY.yaml`` (``constant_columns``).
KAIKKI_PL_CONSTANT_COLUMNS: dict[str, str] = {
    "categories.name": '["Polski (indeks)"]',
    "categories.kind": '["other"]',
    "categories.source": '["w"]',
    "categories.orig": '["polski (indeks)"]',
    "dataset": "kaikki_plwiktionary",
}


# Technical Wiktionary maintenance categories stripped from active
# ``senses.categories.name`` cells in Stage 00b.
KAIKKI_PL_ADMIN_CATEGORIES: tuple[str, ...] = (
    "Cudzysłowy w parametrze „hasło”",
    "Hasła wymagające uzupełnienia źródeł",
    "Nieznany region",
    "Zerwane miękkie przekierowania",
)
