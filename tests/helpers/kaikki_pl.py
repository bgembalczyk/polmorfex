"""Helpers for the Kaikki PL cleanup tests (REF-426)."""

import json
from typing import TYPE_CHECKING, Any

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


def cell(value: object) -> str:
    """Return ``value`` encoded as compact JSON."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def forms_row(
    word: str, forms: list[str], senses: list[str] | None = None
) -> dict[str, str]:
    """Return a forms row with ``word``, ``forms`` and ``senses``."""
    return {
        "word": cell(word),
        "senses.sense_index": cell("1.1"),
        "forms.form": cell(forms),
        "forms.sense_index": cell(senses or ["1.1"] * len(forms)),
    }


def round_trip(
    tmp_path: Path, records: list[dict[str, Any]]
) -> tuple[Path, dict[str, Any], list[dict[str, str]]]:
    """Run Stage 00b on ``records`` and read the rows back."""
    sources = tmp_path / "sources"
    singleton_lists_write_manifest(sources, "kaikki_plwiktionary")
    records = [{**r, "dataset": "kaikki_plwiktionary"} for r in records]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=list(
            dict.fromkeys(k for r in records for k in r if k != "dataset")
        ),
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    tables = summary["tables"]["kaikki_plwiktionary"]
    return (
        out,
        tables["pl.jsonl.gz"]["records"],
        [],
    )


def listed_record(word: str, **fields: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return a record which meets no condition, with ``fields``."""
    sense: dict[str, Any] = {"glosses": ["a"], "sense_index": "1.1"}
    return {
        "word": word,
        "pos": "noun",
        "pos_title": "rzeczownik",
        "senses": [sense | fields.pop("sense", {})],
        "forms": [{"form": f"{word}a", "tags": ["genitive"]}],
        "tags": ["masculine"],
    } | fields


def phrases(*words: str) -> list[dict[str, str]]:
    """Return untagged phrases of the first sense."""
    return [{"word": word, "sense_index": "1.1"} for word in words]
