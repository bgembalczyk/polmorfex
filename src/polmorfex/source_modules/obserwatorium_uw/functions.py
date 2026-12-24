"""Helper functions of ``obserwatorium_uw``."""

import re
from typing import TYPE_CHECKING, Any

from polmorfex.core.constants import OBSERVATORIUM_SEE_ALSO_LABEL
from polmorfex.pipeline.obserwatorium_uw_cleanup import split_homonym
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

_PARENTHESES = re.compile(r"\(.*?\)")


def uw_field(field: dict[str, Any]) -> str:
    """Return the text of a field, or its HTML if it has no text."""
    value = field.get("text") or field.get("html") or ""
    if isinstance(value, list):
        return _rendered(field["label"], value)
    return str(value)


def _rendered(label: str, items: list[dict[str, str]]) -> str:
    """Write the values of a cleaned field as one line of text."""
    if label != OBSERVATORIUM_SEE_ALSO_LABEL:
        parts = (
            (", ", item["variant"])
            if item["variant"]
            else ("\n", item["note"])
            for item in items
        )
        return "".join(sep + value for sep, value in parts).lstrip(", \n")
    names = (
        item.get("label")
        or " ".join(filter(None, (item["target"], item["target_homonym"])))
        for item in items
    )
    senses = (item.get("target_sense", "") for item in items)
    return "por. " + ", ".join(
        f"{name} w zn. {sense}" if sense else name
        for name, sense in zip(names, senses, strict=True)
    )


def uw_targets(field: dict[str, Any]) -> Iterator[str]:
    """Yield the words a link field names.

    A field of Stage 00b lists its targets; the text of a raw field
    is split, and only its single words are kept.
    """
    value = field.get("text")
    if not isinstance(value, list):
        text = CROSS_REFERENCE.sub(" ", uw_field(field))
        yield from variants(text, ",;")
        return
    for item in value:
        if "target" in item:
            yield item["target"]
        elif word := _PARENTHESES.sub("", item["variant"]).strip(" ?"):
            yield word


def uw_link_fields(
    entry: dict[str, Any],
) -> Iterator[tuple[int, str, str, str]]:
    """Yield sense number, label, relation and word of link fields."""
    for number, holder in enumerate((entry, *entry.get("senses", []))):
        for field in holder.get("fields", []):
            if relation := UW_LINKS.get(field["label"]):
                for other in uw_targets(field):
                    yield number, field["label"], relation, other


def uw_links(entry: dict[str, Any], word: str) -> Iterator[RelationKey]:
    """Yield cross-reference and variant links from a UW entry."""
    for _, _, relation, other in uw_link_fields(entry):
        yield word, other, relation


def uw_relations(entry: dict[str, Any], word: str) -> Iterator[Relation]:
    """Yield the links of a UW entry with their sense and label."""
    for number, label, relation, other in uw_link_fields(entry):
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
    examples: tuple[str, ...] = ()
    fields = {}
    for field in sense.get("fields", []):
        label, value = field["label"], field.get("text")
        if label != "Przykłady użycia":
            fields[label] = uw_field(field)
        elif isinstance(value, list):
            examples = tuple(value)
        else:
            examples = (uw_field(field),)
    return Sense(
        number=str(number),
        glosses=(fields.pop("Definicja"),) if "Definicja" in fields else (),
        qualifiers=tuple(tag["label"] for tag in sense.get("tags", [])),
        examples=examples,
        fields=tuple(Feature(label, text) for label, text in fields.items()),
    )


def uw_entries(entry: dict[str, Any]) -> Iterator[Entry]:
    """Normalize an observatory headword and its lexical relations."""
    title, homonym = split_homonym(entry["headword"].strip())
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
        homonym=homonym,
        analyses=() if word else (Analysis(form=title, homonym=homonym),),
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
