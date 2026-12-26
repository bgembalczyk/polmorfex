"""Functions of the Kaikki PL related cleanup package."""

import json
from typing import TYPE_CHECKING, cast

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.pl_cleanup import PlDeferred
from polmorfex.pipeline.related_cleanup.constants import (
    CITATION_REASON,
    COLLOCATION_BULLET,
    CROSS_REFERENCE_REASON,
    CROSS_REFERENCES,
    ELLIPSIS_REASON,
    EMBEDDED_LABEL_REASON,
    EXPLANATION_REASON,
    GRAMMAR_NOTE_RE,
    GRAMMAR_NOTE_REASON,
    JOINED_WORDS_RE,
    JOINED_WORDS_REASON,
    MARKUP,
    MARKUP_REASON,
    OTHER_SENSE_PHRASE_REASON,
    PHRASE_LABELS,
    PHRASE_WITHOUT_HEADWORD_REASON,
    RELATED_EQUAL_SENSE_MARKER,
    RELATED_TAGS_SCHEMA_COLUMNS,
    RELATION_LABELS,
    RELATION_REASON,
    RELATION_TAG_CONFLICT_REASON,
    RELATION_TAGS,
    REPEATED_PHRASE_REASON,
    SENSE_INDEX_REASON,
    SENTENCE_MIN,
    SENTENCE_REASON,
    SHORT_WORD,
    SLASH_LIST_REASON,
    STEM_MIN,
    TRUNCATED_REASON,
    WITHOUT_TAGS_REASON,
    WORD_LABELS,
    WORD_RE,
)
from polmorfex.pipeline.related_cleanup.related_notes import RelatedNotes
from polmorfex.pipeline.related_cleanup.related_phrase import RelatedPhrase
from polmorfex.pipeline.related_cleanup.related_row import RelatedRow
from polmorfex.pipeline.related_cleanup.related_split import RelatedSplit
from polmorfex.pipeline.sense_coverage import decode_sense

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


def phrase_defer_reason(
    phrase: str, forms: list[str], others: set[str]
) -> str:
    """Return why an untagged phrase is broken, or an empty string.

    ``forms`` are the headword and its forms, ``others`` the words of
    the related words of the record, all lower case.
    """
    text = phrase.lower()
    if not _names_headword(text, forms, others):
        return PHRASE_WITHOUT_HEADWORD_REASON
    if text.count(" / ") > 1:
        return SLASH_LIST_REASON
    if text.startswith(PHRASE_LABELS):
        return EMBEDDED_LABEL_REASON
    if "=" in text:
        return EXPLANATION_REASON
    if (
        phrase[:1].isupper()
        and phrase.endswith(".")
        and len(phrase) > SENTENCE_MIN
    ):
        return SENTENCE_REASON
    return ""


def _names_headword(text: str, forms: list[str], others: set[str]) -> bool:
    """Tell whether a phrase has anything to do with its headword.

    ponytail: a stem is just the word without three letters, so some
    good phrases of short headwords are deferred too.
    """
    words = set(WORD_RE.findall(text))
    stems = (
        word[: max(STEM_MIN, len(word) - STEM_MIN)]
        for word in WORD_RE.findall(forms[0])
        if len(word) >= STEM_MIN
    )
    return (
        any(len(form) > SHORT_WORD and form in text for form in forms)
        or not words.isdisjoint(forms)
        or any(stem in text for stem in stems)
        or any(len(word) > SHORT_WORD for word in words & others)
    )


def related_defer_reason(word: str) -> str:
    """Return why a related word is broken, or an empty string."""
    if "…" in word or word == "...":
        return ELLIPSIS_REASON
    if (
        word.count("(") != word.count(")")
        or (word[:1] == "(" and word[1:2].isdigit())
        or word.startswith((",", "/"))
        or word.endswith((",", "/", "=", " +"))
    ):
        return TRUNCATED_REASON
    if word.startswith(CROSS_REFERENCES):
        return CROSS_REFERENCE_REASON
    if "^(" in word:
        return CITATION_REASON
    return ""


def word_defer_reason(word: str, tags: object) -> tuple[str, str]:
    """Return why a related word, not a phrase, is broken.

    The second value is the column which shows it.
    """
    for reason, broken in (
        (GRAMMAR_NOTE_REASON, GRAMMAR_NOTE_RE.search(word)),
        (JOINED_WORDS_REASON, JOINED_WORDS_RE.search(word)),
        (EMBEDDED_LABEL_REASON, word.startswith(WORD_LABELS)),
        (EXPLANATION_REASON, "=" in word),
        (MARKUP_REASON, not MARKUP.isdisjoint(word)),
    ):
        if broken:
            return reason, "related.word"
    own, other = RELATION_TAGS.get(split_relation(word)[0], ("", ""))
    if isinstance(tags, list) and other in tags and own not in tags:
        return RELATION_TAG_CONFLICT_REASON, "related.tags"
    return "", ""


def extract_related_rows(
    row: Mapping[str, str], repeated_phrases: set[str] | None = None
) -> RelatedSplit:
    """Split ``related.*`` into clean and broken rows.

    ``repeated_phrases`` also applies the listed conditions; it holds
    the phrases which occur more than once in ``related_phrases``.
    """
    words_raw = row.get("related.word", "")
    if not words_raw:
        return RelatedSplit([], [], 0, 0, [], RelatedNotes())
    words = cast("list[object]", json.loads(words_raw))
    si_raw = row.get("related.sense_index", "")
    tags_raw = row.get("related.tags", "")
    sense_indices = (
        cast("list[object]", json.loads(si_raw))
        if si_raw
        else [None] * len(words)
    )
    tags_list = (
        cast("list[object]", json.loads(tags_raw))
        if tags_raw
        else [None] * len(words)
    )
    if not (len(words) == len(sense_indices) == len(tags_list)):
        msg = "Unsynchronized list lengths in related.*"
        raise ValueError(msg)
    row_sense = decode_sense(row.get("senses.sense_index", ""))
    headword_raw = row.get("word", "")
    headword_val = json.loads(headword_raw) if headword_raw else None
    headword = headword_val if isinstance(headword_val, str) else ""

    items: list[tuple[str, object, object]] = []
    collocations = 0
    deferred: list[PlDeferred] = []
    notes = RelatedNotes()
    for word_val, si_val, tag_val in zip(
        words, sense_indices, tags_list, strict=True
    ):
        word = word_val if isinstance(word_val, str) else ""
        if COLLOCATION_BULLET in word:
            collocations += 1
        elif found := _entry_defer_reason((word, si_val, tag_val)):
            deferred.append(
                PlDeferred("related", (word, si_val, tag_val), *found)
            )
        else:
            if headword and word == headword:
                notes.self_references += 1
            items.append((word, si_val, tag_val))

    forms = [
        str(form).lower()
        for form in [headword, *json.loads(row.get("forms.form", "") or "[]")]
    ]
    kept = drop_poorer_duplicates(items)
    poorer = len(items) - len(kept)
    kept = _defer_phrases(kept, forms, deferred)
    if repeated_phrases is not None:
        kept = _defer_listed(kept, row_sense, repeated_phrases, deferred)
    related, phrases = _encode_related(kept, row_sense)
    return RelatedSplit(
        related,
        phrases,
        poorer,
        collocations,
        deferred,
        notes,
        json_text([item for item in kept if not _is_phrase(item)]),
    )


def _entry_defer_reason(
    item: tuple[str, object, object],
) -> tuple[str, str] | None:
    """Return the reason and column of a broken entry, if broken.

    The rules of a phrase depend on the other words, so they are
    applied by ``_defer_phrases``.
    """
    word, _, tags = item
    if reason := related_defer_reason(word):
        return reason, "related.word"
    if _is_phrase(item):
        return None
    reason, column = word_defer_reason(word, tags)
    return (reason, column) if reason else None


def _is_phrase(item: tuple[str, object, object]) -> bool:
    """Tell whether an entry is an untagged phrase with a sense."""
    _, sense, tags = item
    return tags is None and isinstance(sense, str) and bool(sense)


def _defer_phrases(
    kept: list[tuple[str, object, object]],
    forms: list[str],
    deferred: list[PlDeferred],
) -> list[tuple[str, object, object]]:
    """Move the broken phrases of ``kept`` to ``deferred``."""
    others = {
        found
        for item in kept
        if not _is_phrase(item)
        for found in WORD_RE.findall(split_relation(item[0])[1].lower())
    }
    active = []
    for item in kept:
        reason = (
            phrase_defer_reason(item[0], forms, others)
            if _is_phrase(item)
            else ""
        )
        if reason:
            deferred.append(
                PlDeferred("related", item, reason, "related.word")
            )
        else:
            active.append(item)
    return active


def _sense_code(sense: object, row_sense: str) -> str:
    """Return the written ``sense_index`` of a related word."""
    if sense is None:
        return ""
    text = sense if isinstance(sense, str) else ""
    if row_sense and text == row_sense:
        return RELATED_EQUAL_SENSE_MARKER
    return text


def _defer_listed(
    kept: list[tuple[str, object, object]],
    row_sense: str,
    repeated_phrases: set[str],
    deferred: list[PlDeferred],
) -> list[tuple[str, object, object]]:
    """Move the related words of the listed conditions aside."""
    active = []
    checks: tuple[tuple[str, str, bool], ...]
    for item in kept:
        word, sense, tags = item
        code = _sense_code(sense, row_sense)
        if _is_phrase(item):
            other = code not in {"", RELATED_EQUAL_SENSE_MARKER}
            checks = (
                (
                    REPEATED_PHRASE_REASON,
                    "related.word",
                    word in repeated_phrases,
                ),
                (OTHER_SENSE_PHRASE_REASON, "related.sense_index", other),
            )
        else:
            checks = (
                (
                    RELATION_REASON,
                    "related.word",
                    bool(split_relation(word)[0]),
                ),
                (SENSE_INDEX_REASON, "related.sense_index", bool(code)),
                (WITHOUT_TAGS_REASON, "related.tags", tags is None),
            )
        for reason, column, hit in checks:
            if hit:
                deferred.append(PlDeferred("related", item, reason, column))
                break
        else:
            active.append(item)
    return active


def _encode_related(
    kept: list[tuple[str, object, object]], row_sense: str
) -> tuple[list[RelatedRow], list[RelatedPhrase]]:
    """Split related words into table rows and untagged phrases."""
    related: list[RelatedRow] = []
    phrases: list[RelatedPhrase] = []
    for word, si_val, tag_val in kept:
        si_code = _sense_code(si_val, row_sense)
        if _is_phrase((word, si_val, tag_val)):
            code = "" if si_code == RELATED_EQUAL_SENSE_MARKER else si_code
            phrases.append(RelatedPhrase(word, code))
            continue
        relation, rest = split_relation(word)
        related.append(
            RelatedRow(
                relation=relation,
                word=rest,
                tags_json="" if tag_val is None else json_text(tag_val),
                sense_index_code=si_code,
            )
        )
    return related, phrases


def drop_poorer_duplicates(
    items: list[tuple[str, object, object]],
) -> list[tuple[str, object, object]]:
    """Drop entries whose tags another entry of the word contains."""
    tag_sets: dict[str, list[set[str]]] = {}
    keys: list[tuple[str, set[str]]] = []
    for word, sense, tags in items:
        key = json_text([word, sense])
        tag_set = (
            {str(tag) for tag in tags} if isinstance(tags, list) else set()
        )
        tag_sets.setdefault(key, []).append(tag_set)
        keys.append((key, tag_set))
    return [
        item
        for item, (key, tags) in zip(items, keys, strict=True)
        if not any(tags < other for other in tag_sets[key])
    ]


def split_relation(word: str) -> tuple[str, str]:
    """Split a leading relation label off a related word."""
    for label in RELATION_LABELS:
        if word.startswith(f"{label} "):
            return label, word.removeprefix(f"{label} ")
    return "", word


def iter_groups(
    path: Path,
    columns: tuple[str, ...],
    dropped: Mapping[str, str] | None,
) -> Iterator[tuple[int, list[tuple[str, ...]]]]:
    """Stream the rows of ``path`` grouped by ``record_row``."""
    current_row: int | None = None
    items: list[tuple[str, ...]] = []
    for batch in read_tsv_batches_arrow(path, list(columns), dropped):
        cells = [str_column(batch, name) for name in columns]
        for r_s, *values in zip(*cells, strict=True):
            r_num = int(r_s)
            if current_row is not None and r_num != current_row:
                yield current_row, items
                items = []
            current_row = r_num
            items.append(tuple(values))
    if current_row is not None:
        yield current_row, items


def load_related_tags(path: Path) -> dict[str, object]:
    """Load ``related_tags_schemas.tsv`` into a lookup dictionary."""
    lookup: dict[str, object] = {}
    for batch in read_tsv_batches_arrow(
        path, list(RELATED_TAGS_SCHEMA_COLUMNS)
    ):
        ids = str_column(batch, "schema_id")
        vals = str_column(batch, "tags")
        for sid, val in zip(ids, vals, strict=True):
            lookup[sid] = json.loads(val)
    return lookup
