"""Helpers for the Kaikki EN cleanup tests (REF-426)."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.etymology_cleanup import EtymologyNode
from polmorfex.pipeline.kaikki_en_cleanup import paradigm_summary
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from tests.helpers.manifests import (
    load_yaml_mapping,
    singleton_lists_write_manifest,
)
from tests.helpers.raw_exports import write_raw_jsonl

if TYPE_CHECKING:
    from pathlib import Path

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


def kaikki_en_declined(
    arg1: str, gender: list[str], word: str = ""
) -> dict[str, Any]:
    """Return a noun whose repeated forms follow ``arg1``."""
    forms = [
        ("nominative singular", "kra"),
        ("genitive singular", "kry"),
        ("dative singular", "krze"),
        ("accusative singular", "kra"),
        ("locative singular", "krze"),
        ("nominative plural", "kry"),
        ("genitive plural", "kier"),
        ("accusative plural", "kier" if arg1 == "m-pr" else "kry"),
        ("vocative plural", "kry"),
    ]
    word = word or f"kra {arg1}"
    repeated = {"nominative singular"}
    if arg1 in {"m-in", "n"}:
        repeated.add("accusative singular")
    return kaikki_en_record(
        word,
        tags=gender,
        head_templates=[{"name": "pl-noun", "args": {"1": arg1}}],
        forms=[
            {
                "form": word if tags in repeated else f,
                "source": "declension",
                "tags": sorted(tags.split()),
            }
            for tags, f in forms
        ],
    )


def kaikki_en_listed(
    word: str,
    sense: str,
    **fields: Any,  # noqa: ANN401
) -> dict[str, Any]:
    """Return a record with its own sense hash ``sense``."""
    record = kaikki_en_record(
        word, tags=fields.pop("tags", ["rare"]), **fields
    )
    pos = record["pos"]
    record["senses"][0]["id"] = f"en-{word}-pl-{pos}-{sense}"
    return record


def kaikki_en_form_record(
    word: str, sense: str, form_of: str, *alternatives: list[str]
) -> dict[str, Any]:
    """Return a record of an inflected form with its variants."""
    fields: dict[str, Any] = {"tags": ["form-of"], "form_of": form_of}
    if alternatives:
        fields["forms"] = [
            {"form": f"{word}{index}", "tags": tags}
            for index, tags in enumerate(alternatives)
        ]
    return kaikki_en_listed(word, sense, **fields)


def kaikki_en_adjective_record(word: str, sense: str) -> dict[str, Any]:
    """Return a participle which declines itself."""
    rule = paradigm_summary()
    return kaikki_en_listed(
        word,
        sense,
        pos="verb",
        form_of="pić",
        tags=["form-of"],
        inflection_templates=[{"name": "pl-adecl", "args": {}}],
        forms=[
            {"form": word.removesuffix("y") + ending, "tags": tags}
            for ending, tags in zip(rule["endings"], rule["tags"], strict=True)
        ],
    )


def kaikki_en_export_listed(
    tmp_path: Path, records: list[dict[str, Any]]
) -> tuple[Path, dict[str, Any]]:
    """Run Stage 00b on ``records``; return its directory and tables."""
    singleton_lists_write_manifest(tmp_path / "sources", KAikki_EN_SOURCE)
    keys = {key: None for record in records for key in record}
    keys.pop("dataset")
    write_raw_jsonl(
        tmp_path / "raw",
        KAikki_EN_SOURCE,
        "en.jsonl.gz",
        records,
        json_columns=list(keys),
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(KAikki_EN_SOURCE,),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    return out, summary["tables"][KAikki_EN_SOURCE]


def kaikki_en_rows(path: Path) -> list[dict[str, str]]:
    """Return the rows of a TSV table."""
    header, *lines = path.read_text("utf-8").splitlines()
    names = header.split("\t")
    return [dict(zip(names, line.split("\t"), strict=True)) for line in lines]


def kaikki_en_words(path: Path) -> list[tuple[str, str]]:
    """Return ``(word, reason)`` of the deferred records."""
    return [
        (json.loads(row["word"]), row["defer_reason"])
        for row in kaikki_en_rows(path)
    ]
