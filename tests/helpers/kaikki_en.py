"""Helpers for the Kaikki EN cleanup tests (REF-426)."""

import json
from typing import Any

from polmorfex.pipeline.etymology_cleanup import EtymologyNode
from polmorfex.pipeline.kaikki_en_cleanup import paradigm_summary

KAikki_EN_SOURCE = "kaikki_enwiktionary"

KAikki_EN_TREE = "Etymology tree\nLatin radiusbor.\nPolish radio\n"


def kaikki_en_row(**cells: object) -> dict[str, str]:
    """Build a processed row from plain values."""
    columns = {
        "word": "word",
        "forms": "forms.form",
        "arg1": "head_templates.args.1",
        "args2": "head_templates.args.2",
        "lemma": "senses.form_of.word",
        "tags": "senses.tags",
        "names": "etymology_templates.name",
        "template_arg": "etymology_templates.args.2",
    }
    return {
        columns[key]: json.dumps(value, ensure_ascii=False)
        for key, value in cells.items()
    }


def kaikki_en_node(**changes: Any) -> EtymologyNode:  # noqa: ANN401
    """Return a complete ``ety`` node with ``changes``."""
    fields: dict[str, Any] = {
        "template_index": 0,
        "template_name": "ety",
        "arg_index": 3,
        "node_id": 1,
        "parent_node_id": None,
        "relation": "inh",
        "lang": "sla-pro",
        "term": "*zima",
        "sense_id": "",
        "alt": "",
        "gloss": "",
        "uncertain": False,
    }
    return EtymologyNode(**fields | changes)


def kaikki_en_paradigm_row(word: str, *extra: list[str]) -> dict[str, str]:
    """Build a cleaned declinable row with the regular paradigm."""
    rule = paradigm_summary()
    forms = [word.removesuffix("y") + ending for ending in rule["endings"]]
    tags = list(rule["tags"])
    for form_tags in extra:
        forms.append("inna")
        tags.append(form_tags)
    cells = {
        "word": word,
        "pos": "verb",
        "forms.form": forms,
        "forms.tags": tags,
        "senses.tags": ["form-of", "participle"],
    }
    return {
        key: json.dumps(value, ensure_ascii=False)
        for key, value in cells.items()
    }


def kaikki_en_record(
    word: str,
    **fields: Any,  # noqa: ANN401
) -> dict[str, Any]:
    """Return one raw Kaikki EN record with defaults."""
    tags = fields.pop("tags")
    form_of = fields.pop("form_of", None)
    pos = fields.pop("pos", "noun")
    sense: dict[str, Any] = {
        "tags": tags,
        "id": f"en-{word.replace(' ', '_')}-pl-{pos}-AbCdEf11",
        "categories": [{"name": "Polish nouns"}],
    }
    if form_of:
        sense["form_of"] = [{"word": form_of}]
    base: dict[str, Any] = {
        "word": word,
        "pos": pos,
        "senses": [sense],
        "dataset": "kaikki_enwiktionary",
    }
    return base | fields
