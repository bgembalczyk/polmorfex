"""Index of headwords and senses known from the UW tables."""

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _ENTRY_ID,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import (
    _plain,
    _url_key,
    split_homonym,
)


@dataclass(frozen=True, slots=True)
class UwIndex:
    """Every headword of Stage 00a, deferred ones included."""

    headwords: frozenset[str]
    by_id: dict[str, str]
    by_url: dict[str, str]
    with_separator: re.Pattern[str] | None
    # Headwords without their homonym numbers.
    titles: frozenset[str]
    # Capitalized copies of another headword with the same examples.
    duplicates: frozenset[str]

    def knows(self, target: str, homonym: str) -> bool:
        """Tell whether a headword is the target of a reference."""
        if homonym:
            return f"{target} {homonym}" in self.headwords
        return target in self.titles

    def linked(self, href: str) -> str:
        """Return the headword a link leads to, or nothing."""
        if match := _ENTRY_ID.search(href):
            return self.by_id.get(match[1], "")
        return self.by_url.get(_url_key(href), "")


def _sense_examples(cells: Mapping[str, str]) -> str:
    """Return the example texts of the Stage 00a senses."""
    return "\n".join(
        _plain(field["text"])
        for sense in json.loads(cells.get("senses") or "[]")
        for field in sense.get("fields", ())
        if field["label"] == "Przykłady użycia" and field.get("text")
    )


def uw_index(records: Iterable[Mapping[str, str]]) -> UwIndex:
    """Index the headwords of the Stage 00a cells of ``records``."""
    headwords: set[str] = set()
    by_id: dict[str, str] = {}
    by_url: dict[str, str] = {}
    # Spellings of one word which share their examples.
    spellings: dict[tuple[str, str], set[str]] = {}
    for cells in records:
        values: dict[str, Any] = {
            name: json.loads(cells[name])
            for name in ("headword", "id", "url", "lookup_url")
            if cells.get(name)
        }
        if not (headword := _plain(str(values.get("headword") or ""))):
            continue
        headwords.add(headword)
        if examples := _sense_examples(cells):
            key = headword.casefold(), examples
            spellings.setdefault(key, set()).add(headword)
        if "id" in values:
            by_id[str(values["id"])] = headword
        for name in ("url", "lookup_url"):
            if url := values.get(name):
                by_url[_url_key(str(url))] = headword
    joined = sorted(
        (word for word in headwords if "," in word or ";" in word),
        key=lambda word: (-len(word), word),
    )
    # A link may leave out the commas of the headword it names.
    patterns = [
        r"[,;]?\s*".join(map(re.escape, re.split(r"[,;]\s*", word)))
        for word in joined
    ]
    return UwIndex(
        frozenset(headwords),
        by_id,
        by_url,
        re.compile("|".join(patterns)) if patterns else None,
        frozenset(split_homonym(word)[0] for word in headwords),
        frozenset(
            word
            for words in spellings.values()
            if any(word == word.lower() for word in words)
            for word in words
            if word != word.lower()
        ),
    )
