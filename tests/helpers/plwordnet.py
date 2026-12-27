"""Helpers for the ``plwordnet`` cleanup tests (REF-426)."""

from typing import Any

from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_REL_KEY,
    PLWN_DC_TYPE_KEY,
)

type Child = dict[str, Any]

NOTED = {
    "note": "Export compatibility: unresolved aspect orientation",
    PLWN_DC_DESC_KEY: "czystość",
    PLWN_DC_ID_KEY: "plwn:3425",
    PLWN_DC_REL_KEY: "other",
    PLWN_DC_TYPE_KEY: "plwn:3425",
}


def relation(
    level: str, target: str, rel_type: str, **dc: str
) -> dict[str, Any]:
    """Return a relation of a sense ("unt") or of a synset ("syn")."""
    tag = "SenseRelation" if level == "unt" else "SynsetRelation"
    return {
        "tag": tag,
        "attributes": {
            "target": f"plwn-{level}-{target}",
            "relType": rel_type,
            **dc,
        },
    }


def entry(
    number: int, senses: dict[str, tuple[str, list[Child]]], pos: str = "n"
) -> dict[str, Any]:
    """Return a raw entry; a sense is its synset and its children."""
    return {
        "position": number,
        "id": f"plwn-ent-{number}",
        "written_form": f"słowo{number}",
        "part_of_speech": pos,
        "record": {
            "tag": "LexicalEntry",
            "children": [
                {"tag": "Lemma"},
                *(
                    {
                        "tag": "Sense",
                        "attributes": {
                            "id": f"plwn-unt-{sense}",
                            "synset": f"plwn-syn-{synset}",
                        },
                        **({"children": children} if children else {}),
                    }
                    for sense, (synset, children) in senses.items()
                ),
            ],
        },
        "dataset": "plwordnet",
    }


def synset(
    position: int, name: str, children: list[Child], pos: str = "n"
) -> dict[str, Any]:
    """Return a raw synset."""
    return {
        "position": position,
        "id": f"plwn-syn-{name}",
        "record": {
            "tag": "Synset",
            "attributes": {
                "id": f"plwn-syn-{name}",
                "ili": "",
                "partOfSpeech": pos,
            },
            **({"children": children} if children else {}),
        },
        "dataset": "plwordnet",
    }
