"""Helpers for building UW, UniSegments and kaikki cells (REF-397)."""

import json
from typing import Any, cast

from polmorfex.pipeline.kaikki_en_cleanup import paradigm_summary


def uw_cells(fields: str) -> dict[str, str]:
    """Return the cells of a Stage 00a Observatory row."""
    return {
        "fields": fields,
        "headword": '"a"',
        "senses": "[]",
        "tags": "[]",
        "dataset": "obserwatorium_uw",
    }


def unisegments_cells(feats: str) -> dict[str, str]:
    """Return the cells of a Stage 00a UniSegments row."""
    payload = json.dumps(
        {
            "PPM": "7.1",
            "UD_feats": feats,
            "annot_name": "x",
            "segmentation": [{"span": [0, 1]}],
        }
    )
    return {
        "form": "ab",
        "annotation_json": payload.replace('"', '\\"'),
        "dataset": "unisegments_metamorphosis",
    }


def kaikki_cells() -> dict[str, str]:
    """Return the cells of a Stage 00a row of the English Wiktionary."""
    forms = [
        {"form": "kota", "tags": ["genitive"], "source": "declension"},
        {"form": "kot"},
    ]
    return {
        "forms": json.dumps(forms, separators=(",", ":")),
        "lang": '"Polish"',
        "lang_code": '"pl"',
        "senses": "",
        "sounds": "[]",
        "word": '"kot"',
        "wikipedia": '["Kot"]',
        "dataset": "kaikki_enwiktionary",
    }


def make_sense(word: str, pos: str, *tags: str) -> dict[str, Any]:
    """Return the kaikki-en sense JSON of a form."""
    slug = word.replace(" ", "_")
    return {
        "tags": ["masculine", *tags],
        "id": f"en-{slug}-pl-{pos}-AbCdEf18",
        "categories": [{"name": "Polish nouns"}],
    }


def adecl_paradigm(word: str) -> list[dict[str, Any]]:
    """Return the regular declension forms of an adjectival ``word``."""
    rule = paradigm_summary()
    return [
        {
            "form": word.removesuffix("y") + ending,
            "source": "declension",
            "tags": tags,
        }
        for ending, tags in zip(rule["endings"], rule["tags"], strict=True)
    ]


def us_rec(form: str, feats: str) -> dict[str, Any]:
    """Build a record dict with the given form and feats."""
    payload = json.dumps(
        {
            "UD_feats": feats,
            "segmentation": [{"span": list(range(len(form)))}],
        }
    )
    return {
        "form": form,
        "lemma": form,
        "upos": "VERB",
        "segmentation": form,
        "annotation_json": payload,
        "dataset": "unisegments_metamorphosis",
    }


def without_html[T](value: T) -> T:
    """Return UW values as 00b reads them back, without the HTML."""
    if isinstance(value, dict):
        kept = {
            key: without_html(item)
            for key, item in value.items()
            if key != "html"
        }
        return cast("T", kept)
    if isinstance(value, list):
        return cast("T", [without_html(item) for item in value])
    return value
