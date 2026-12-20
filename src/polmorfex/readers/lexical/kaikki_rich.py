"""What a Kaikki entry says besides its words: senses, templates."""

import json
from typing import Any

from polmorfex.readers.base import single_word
from polmorfex.readers.base.entry import (
    Analysis,
    Etymology,
    Feature,
    Relation,
    Sense,
    Template,
)
from polmorfex.readers.lexical.constants import (
    KAIKKI_LISTS,
    KAIKKI_SYMMETRIC,
    KAIKKI_TEMPLATES,
)


def texts(value: object) -> tuple[str, ...]:
    """Flatten a gloss or a list of them into texts."""
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list):
        return tuple(text for item in value for text in texts(item))
    return ()


def words_of(items: object, key: str = "word") -> tuple[str, ...]:
    """Return the ``key`` of each object of a list, as text."""
    if not isinstance(items, list):
        return ()
    return tuple(
        item[key]
        for item in items
        if isinstance(item, dict) and isinstance(item.get(key), str)
    )


def kaikki_senses(data: dict[str, Any]) -> tuple[Sense, ...]:
    """Return the senses of an entry, numbered as its page does."""
    senses = []
    for position, sense in enumerate(data.get("senses", []), start=1):
        qualifier = sense.get("qualifier")
        senses.append(
            Sense(
                id=sense.get("id", ""),
                number=sense.get("sense_index") or str(position),
                glosses=texts(sense.get("glosses")),
                tags=tuple(sense.get("tags", ())),
                qualifiers=(
                    *sense.get("raw_tags", ()),
                    *((qualifier,) if isinstance(qualifier, str) else ()),
                ),
                categories=words_of(sense.get("categories"), "name"),
                topics=tuple(sense.get("topics", ())),
                sense_ids=tuple(sense.get("senseid", ())),
                form_of=words_of(sense.get("form_of")),
                alt_of=words_of(sense.get("alt_of")),
            )
        )
    return tuple(senses)


def kaikki_templates(data: dict[str, Any]) -> tuple[Template, ...]:
    """Return the head, inflection and etymology templates."""
    return tuple(
        Template(
            kind,
            template["name"],
            json.dumps(
                template.get("args", {}), ensure_ascii=False, sort_keys=True
            ),
        )
        for key, kind in KAIKKI_TEMPLATES.items()
        for template in data.get(key, [])
    )


def kaikki_etymology(data: dict[str, Any], languages: str) -> Etymology | None:
    """Return the etymology text, its links and source languages."""
    text = data.get("etymology_text") or "\n".join(
        texts(data.get("etymology_texts"))
    )
    links = tuple(
        Feature(item[0], item[1])
        for item in data.get("etymology_links", [])
        if isinstance(item, list) and len(item) == 2  # noqa: PLR2004
    )
    found = tuple(code for code in languages.split("|") if code)
    return Etymology(text, links, found) if text or links or found else None


def kaikki_relations(
    data: dict[str, Any], headword: str, lists: tuple[str, ...]
) -> tuple[Relation, ...]:
    """Return the related words, with their direction and sense."""
    found = []
    for position, holder in enumerate((data, *data.get("senses", []))):
        for name in lists:
            relation, listed_first = KAIKKI_LISTS[name]
            for item in holder.get(name, []):
                word = single_word(item.get("word", ""))
                if not word:
                    continue
                sense = item.get("sense_index") or item.get("sense", "")
                if position and not sense:
                    sense = holder.get("sense_index") or str(position)
                if relation in KAIKKI_SYMMETRIC:
                    direction = "symmetric"
                else:
                    direction = "reverse" if listed_first else "forward"
                found.append(
                    Relation(
                        headword,
                        word,
                        relation,
                        source=name,
                        direction=direction,
                        sense=str(sense),
                        tags=(
                            *item.get("tags", ()),
                            *item.get("raw_tags", ()),
                        ),
                    )
                )
    return tuple(found)


def kaikki_form_analysis(
    form: dict[str, Any], lemma: str, pos: str, text: str, default: str
) -> Analysis:
    """Return the analysis of one form of an inflection table."""
    features = [Feature("tag", tag) for tag in form.get("tags", [])]
    for key in ("sense_index", "source"):
        value = form.get(key) or (default if key == "source" else "")
        if value:
            features.append(Feature(key, str(value)))
    return Analysis(
        lemma,
        pos=pos,
        features=tuple(features),
        qualifiers=tuple(form.get("raw_tags", ())),
        form=text,
    )
