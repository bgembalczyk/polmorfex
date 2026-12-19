"""The Stage 00b table of the English Wiktionary: a column per key.

Most columns of a Kaikki entry hold a list of objects, such as
``forms``: ``[{"form": "kota", "tags": ["genitive"]}, ...]``. Stage 00b
gives each key of such a column a column of its own, ``forms.form``,
``forms.tags`` and so on, holding the list of the values of that key,
one for each object (``null`` where the object has no such key). The
nested values stay JSON. The columns ``lang``, ``lang_code`` and
``wikipedia`` are not kept. The order of the keys inside an object is
not kept either.
"""

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Sequence

DROPPED = frozenset({"lang", "lang_code", "wikipedia"})
SEPARATOR = "."
# The keys of the objects of each list column, in the order of the
# columns they give.
OBJECT_KEYS = {
    "antonyms": ("word", "source", "tags"),
    "categories": (
        "name",
        "kind",
        "parents",
        "source",
        "orig",
        "langcode",
        "_dis",
    ),
    "coordinate_terms": ("word", "_dis1", "sense", "english", "translation"),
    "derived": (
        "tags",
        "word",
        "_dis1",
        "sense",
        "english",
        "translation",
        "roman",
        "alt",
    ),
    "descendants": (
        "lang",
        "lang_code",
        "word",
        "raw_tags",
        "roman",
        "descendants",
        "sense",
        "tags",
    ),
    "etymology_templates": ("name", "args", "expansion"),
    "forms": (
        "form",
        "source",
        "tags",
        "links",
        "head_nr",
        "roman",
        "raw_tags",
    ),
    "head_templates": ("name", "args", "expansion"),
    "hypernyms": ("word", "source", "_dis1"),
    "hyphenations": ("parts",),
    "hyponyms": ("word", "source", "_dis1"),
    "inflection_templates": ("name", "args"),
    "info_templates": ("args", "name", "extra_data", "expansion"),
    "meronyms": ("word", "source", "_dis1", "sense", "english", "translation"),
    "related": (
        "tags",
        "word",
        "_dis1",
        "sense",
        "english",
        "translation",
        "source",
        "roman",
    ),
    "senses": (
        "links",
        "glosses",
        "tags",
        "id",
        "synonyms",
        "antonyms",
        "derived",
        "categories",
        "topics",
        "raw_glosses",
        "qualifier",
        "wikipedia",
        "related",
        "examples",
        "coordinate_terms",
        "form_of",
        "alt_of",
        "info_templates",
        "raw_tags",
        "senseid",
        "wikidata",
        "hypernyms",
        "attestations",
        "head_nr",
        "hyponyms",
        "holonyms",
        "meronyms",
        "taxonomic",
    ),
    "sounds": (
        "ipa",
        "rhymes",
        "tags",
        "note",
        "homophone",
        "other",
        "audio",
        "ogg_url",
        "mp3_url",
    ),
    "synonyms": ("word", "source", "_dis1", "tags", "english", "translation"),
}


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def columns_of(original: Sequence[str]) -> list[str]:
    """Return the columns of the table made from ``original`` ones."""
    return [
        part
        for name in original
        if name not in DROPPED
        for part in (
            [f"{name}{SEPARATOR}{key}" for key in OBJECT_KEYS[name]]
            if name in OBJECT_KEYS
            else [name]
        )
    ]


def json_columns_of(original: Sequence[str]) -> list[str]:
    """Return the columns of the table whose cells are JSON."""
    return [name for name in columns_of(original) if name != "dataset"]


def refuse(value: object) -> None:
    """Refuse a value that the columns would not keep."""
    msg = f"Kaikki value has content outside the columns: {value}"
    raise ValueError(msg)


def spread(name: str, cell: str, row: dict[str, str]) -> None:
    """Spread the objects of one list column over its key columns."""
    keys = OBJECT_KEYS[name]
    if not cell:
        row.update({f"{name}{SEPARATOR}{key}": "" for key in keys})
        return
    objects = json.loads(cell)
    if not isinstance(objects, list):
        refuse(objects)
    for item in objects:
        if (
            not isinstance(item, dict)
            or not item.keys() <= set(keys)
            or None in item.values()
        ):
            refuse(item)
    for key in keys:
        row[f"{name}{SEPARATOR}{key}"] = json_text(
            [item.get(key) for item in objects]
        )


def split_cells(cells: dict[str, str]) -> dict[str, str]:
    """Return the cells of a Stage 00a row as the columns of 00b."""
    row: dict[str, str] = {}
    for name, cell in cells.items():
        if name in OBJECT_KEYS:
            spread(name, cell, row)
        elif name not in DROPPED:
            row[name] = cell
    return row


def original_columns(columns: Sequence[str]) -> list[str]:
    """Return the columns that ``columns`` were made from."""
    return list(
        dict.fromkeys(
            prefix if prefix in OBJECT_KEYS and key else name
            for name in columns
            for prefix, _, key in [name.partition(SEPARATOR)]
        )
    )


def join_cells(cells: dict[str, str], names: Sequence[str]) -> dict[str, str]:
    """Rebuild the list columns ``names`` from the key columns."""
    row: dict[str, str] = {}
    for name in names:
        keys = OBJECT_KEYS.get(name)
        if keys is None or f"{name}{SEPARATOR}{keys[0]}" not in cells:
            row[name] = cells[name]
            continue
        lists: dict[str, Any] = {
            key: json.loads(cells[f"{name}{SEPARATOR}{key}"] or "null")
            for key in keys
        }
        if all(values is None for values in lists.values()):
            row[name] = ""
            continue
        count = len(next(v for v in lists.values() if v is not None))
        row[name] = json_text(
            [
                {
                    key: values[index]
                    for key, values in lists.items()
                    if values[index] is not None
                }
                for index in range(count)
            ]
        )
    return row
