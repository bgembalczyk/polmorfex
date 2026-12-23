"""Helper functions of ``obserwatorium_uw``."""

from typing import TYPE_CHECKING, Any

from polmorfex.readers.base import Entry, joined, single_word, variants
from polmorfex.readers.base.entry import (
    Analysis,
    Etymology,
    Feature,
    Relation,
    Sense,
)
from polmorfex.readers.lexical.constants import CROSS_REFERENCE
from polmorfex.source_modules.obserwatorium_uw.constants import (
    UW_LINKS,
    UW_ORIGINS,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.core.types import RelationKey


def uw_field(field: dict[str, Any]) -> str:
    """Return the text of a field, or its HTML if it has no text."""
    return str(field.get("text") or field.get("html") or "")


def uw_link_fields(
    entry: dict[str, Any],
) -> Iterator[tuple[int, str, str, str]]:
    """Yield sense number, label, relation and text of link fields."""
    for number, holder in enumerate((entry, *entry.get("senses", []))):
        for field in holder.get("fields", []):
            if relation := UW_LINKS.get(field["label"]):
                text = CROSS_REFERENCE.sub(" ", uw_field(field))
                yield number, field["label"], relation, text


def uw_links(entry: dict[str, Any], word: str) -> Iterator[RelationKey]:
    """Yield cross-reference and variant links from a UW entry."""
    for _, _, relation, text in uw_link_fields(entry):
        for other in variants(text, ",;"):
            yield word, other, relation


def uw_relations(entry: dict[str, Any], word: str) -> Iterator[Relation]:
    """Yield the links of a UW entry with their sense and label."""
    for number, label, relation, text in uw_link_fields(entry):
        for other in variants(text, ",;"):
            yield Relation(
                word,
                other,
                relation,
                source=label,
                direction="forward",
                sense=str(number) if number else "",
            )


def uw_sense(number: int, sense: dict[str, Any]) -> Sense:
    """Return a sense of a UW entry with its fields and labels."""
    fields = {
        field["label"]: uw_field(field) for field in sense.get("fields", [])
    }
    return Sense(
        number=str(number),
        glosses=(fields.pop("Definicja"),) if "Definicja" in fields else (),
        qualifiers=tuple(tag["label"] for tag in sense.get("tags", [])),
        examples=(
            (fields.pop("Przykłady użycia"),)
            if "Przykłady użycia" in fields
            else ()
        ),
        fields=tuple(Feature(label, text) for label, text in fields.items()),
    )


def uw_entries(entry: dict[str, Any]) -> Iterator[Entry]:
    """Normalize an observatory headword and its lexical relations."""
    title = entry["headword"].strip()
    if not title:
        return
    word = single_word(title)
    origins = {
        UW_ORIGINS.get(tag["label"].removeprefix("Pochodzenie "), "")
        for tag in entry["tags"]
    }
    fields = {
        field["label"]: uw_field(field) for field in entry.get("fields", [])
    }
    origin_note = fields.pop("Informacja o pochodzeniu jednostki", "")
    code = joined(origins)
    yield Entry(
        word,
        word,
        qualifiers="neol.",
        origin=code,
        links=tuple(uw_links(entry, word)) if word else (),
        analyses=() if word else (Analysis(form=title),),
        senses=tuple(
            uw_sense(number, sense)
            for number, sense in enumerate(entry.get("senses", []), start=1)
        ),
        etymology=(
            Etymology(
                origin_note, languages=tuple(filter(None, code.split("|")))
            )
            if origin_note or code
            else None
        ),
        relations=tuple(uw_relations(entry, word or title)),
        fields=tuple(Feature(label, text) for label, text in fields.items()),
        labels=tuple(tag["label"] for tag in entry["tags"]),
    )
