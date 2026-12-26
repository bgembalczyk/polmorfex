"""Constants of the Kaikki PL related cleanup package."""

import re

from polmorfex.core.source_registry import SourceSet

RELATED_KEY = "related_table"
RELATED_CLEANUP_SOURCES: SourceSet = SourceSet(
    "RELATED_CLEANUP_SOURCES", set()
)
RELATED_SOURCE_COLUMNS: tuple[str, str, str] = (
    "related.word",
    "related.sense_index",
    "related.tags",
)
RELATED_COLUMNS: tuple[str, ...] = (
    "record_row",
    "relation",
    "word",
    "tags_id",
    "sense_index",
)
RELATED_JSON_COLUMNS: tuple[str, ...] = ("word",)
RELATED_PHRASES_COLUMNS: tuple[str, ...] = (
    "record_row",
    "word",
    "sense_index",
)
RELATION_LABELS = ("forma żeńska", "forma męska")
RELATED_TAGS_SCHEMA_COLUMNS: tuple[str, ...] = ("schema_id", "tags")
RELATED_TAGS_SCHEMA_JSON_COLUMNS: tuple[str, ...] = ("tags",)
RELATED_EQUAL_SENSE_MARKER = "="
# Collocations are repeated template blocks, which are not kept.
COLLOCATION_BULLET = "•"
ELLIPSIS_REASON = "ellipsis"
TRUNCATED_REASON = "truncated"
CROSS_REFERENCE_REASON = "cross_reference"
CITATION_REASON = "citation"
CROSS_REFERENCES = ("zob.", "por.", "zobacz też", "zobacz słowa")
GRAMMAR_NOTE_REASON = "grammar_note"
JOINED_WORDS_REASON = "joined_words"
MARKUP_REASON = "markup"
RELATION_TAG_CONFLICT_REASON = "relation_tag_conflict"
GRAMMAR_NOTE_RE = re.compile(r"(?<!\w)(?:lm n?mos|mos)\Z")
JOINED_WORDS_RE = re.compile(r"\w ?\. (?=\w)")
WORD_LABELS = (
    "gw.",
    "reg.",
    "wykrz.",
    "lub ",
    *(f"{label}:" for label in RELATION_LABELS),
)
MARKUP = frozenset("{}<>[]|")
# The tag a relation label has, and the one which contradicts it.
RELATION_TAGS = {
    "forma męska": ("masculine", "feminine"),
    "forma żeńska": ("feminine", "masculine"),
}

PHRASE_WITHOUT_HEADWORD_REASON = "phrase_without_headword"
RELATION_REASON = "word_with_relation"
SENSE_INDEX_REASON = "word_with_sense_index"
WITHOUT_TAGS_REASON = "word_without_tags"
REPEATED_PHRASE_REASON = "repeated_phrase"
OTHER_SENSE_PHRASE_REASON = "phrase_of_other_sense"
SLASH_LIST_REASON = "slash_list"
EMBEDDED_LABEL_REASON = "embedded_label"
EXPLANATION_REASON = "explanation"
SENTENCE_REASON = "sentence"
PHRASE_LABELS = (*RELATION_LABELS, "gw.", "reg.")
WORD_RE = re.compile(r"\w+")
# A word or form this short is not looked for inside other words.
SHORT_WORD = 2
STEM_MIN = 3
SENTENCE_MIN = 45

__all__ = [
    "CITATION_REASON",
    "COLLOCATION_BULLET",
    "CROSS_REFERENCES",
    "CROSS_REFERENCE_REASON",
    "ELLIPSIS_REASON",
    "EMBEDDED_LABEL_REASON",
    "EXPLANATION_REASON",
    "GRAMMAR_NOTE_RE",
    "GRAMMAR_NOTE_REASON",
    "JOINED_WORDS_RE",
    "JOINED_WORDS_REASON",
    "MARKUP",
    "MARKUP_REASON",
    "OTHER_SENSE_PHRASE_REASON",
    "PHRASE_LABELS",
    "PHRASE_WITHOUT_HEADWORD_REASON",
    "RELATED_CLEANUP_SOURCES",
    "RELATED_COLUMNS",
    "RELATED_EQUAL_SENSE_MARKER",
    "RELATED_JSON_COLUMNS",
    "RELATED_KEY",
    "RELATED_PHRASES_COLUMNS",
    "RELATED_SOURCE_COLUMNS",
    "RELATED_TAGS_SCHEMA_COLUMNS",
    "RELATED_TAGS_SCHEMA_JSON_COLUMNS",
    "RELATION_LABELS",
    "RELATION_REASON",
    "RELATION_TAGS",
    "RELATION_TAG_CONFLICT_REASON",
    "REPEATED_PHRASE_REASON",
    "SENSE_INDEX_REASON",
    "SENTENCE_MIN",
    "SENTENCE_REASON",
    "SHORT_WORD",
    "SLASH_LIST_REASON",
    "STEM_MIN",
    "TRUNCATED_REASON",
    "WITHOUT_TAGS_REASON",
    "WORD_LABELS",
    "WORD_RE",
]
