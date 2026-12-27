"""Helpers for the listed-deferral tests (REF-426)."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_TYPE_KEY,
)
from tests.helpers.manifests import load_yaml_mapping, write_manifest
from tests.helpers.plwordnet import entry, synset
from tests.helpers.raw_exports import write_raw_jsonl

if TYPE_CHECKING:
    from pathlib import Path


def rows_of(path: Path) -> list[dict[str, str]]:
    """Return the rows of a TSV as cells by column."""
    header, *lines = path.read_text(encoding="utf-8").splitlines()
    names = header.split("\t")
    return [dict(zip(names, line.split("\t"), strict=True)) for line in lines]


def reasons_of(path: Path, key: str) -> list[tuple[str, str]]:
    """Return the key and reason of each deferred row."""
    return [(row[key], row["defer_reason"]) for row in rows_of(path)]


def export_source(
    tmp_path: Path, source: str, records: list[dict[str, str]]
) -> tuple[Path, dict[str, Any]]:
    """Export one source of one raw table."""
    write_manifest(tmp_path / "sources" / source, ["data.tsv"], "git")
    write_raw_jsonl(
        tmp_path / "raw",
        source,
        "data.tsv",
        records,
        json_columns=[],
    )
    out = tmp_path / "words"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(source,),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    return out, summary["tables"][source]


def annotated(
    form: str, lemma: str, upos: str = "NOUN", feats: str = ""
) -> dict[str, str]:
    """Return a raw UniSegments record of one morph."""
    return {
        "form": form,
        "lemma": lemma,
        "upos": upos,
        "segmentation": form,
        "annotation_json": json.dumps(
            {
                "UD_feats": feats,
                "segmentation": [{"span": list(range(len(form)))}],
            }
        ),
        "dataset": "unisegments_metamorphosis",
    }


def affix(key: str, name: str, **cells: str) -> dict[str, str]:
    """Return a raw affix record which no condition takes."""
    return {
        key: name,
        "variants": "-",
        "meaning_en": f"about {name}",
        "meaning_pl": "-",
        "source_languages": "la",
        "etymology_pl": "-",
        "examples": "x",
        "sources": "en",
        "dataset": "",
    } | cells


IDENTIFIED = {
    PLWN_DC_DESC_KEY: "mieszkaniec",
    PLWN_DC_ID_KEY: "plwn:58",
    PLWN_DC_TYPE_KEY: "derivation",
}


def word(
    number: int, form: str, senses: dict[str, tuple[str, list[Any]]]
) -> dict[str, Any]:
    """Return a raw entry with its headword."""
    return entry(number, senses) | {"written_form": form}


def defined(
    position: int, name: str, text: str, *relations: dict[str, Any]
) -> dict[str, Any]:
    """Return a raw synset; an empty ``text`` gives no definition."""
    definition = [{"tag": "Definition", "text": text}] if text else []
    return synset(position, name, [*definition, *relations])
