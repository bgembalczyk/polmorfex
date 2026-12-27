"""Helpers for the UW source cleanup tests of Stages 00b and 00c."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from tests.helpers.manifests import singleton_lists_write_manifest
from tests.helpers.raw_exports import write_raw_jsonl

if TYPE_CHECKING:
    from pathlib import Path

UW_URL = "https://obserwatoriumjezykowe.uw.edu.pl/hasla"


def uw_link(path: str, text: str) -> str:
    """Return the anchor HTML of a linked entry."""
    return f'<a href="{UW_URL}/{path}/">{text}</a>'


def uw_record(
    number: int,
    headword: str,
    fields: list[tuple[str, str, str]] | None = None,
    senses: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """Return the raw UW JSON of one entry."""

    def labelled(items: list[tuple[str, str, str]]) -> list[dict[str, str]]:
        return [
            {"label": label, "text": text, **({"html": html} if html else {})}
            for label, text, html in items
        ]

    # Only a redirect may lack a definition by default.
    if senses is None and [f[0] for f in fields or []][:1] != ["Odsyłacze"]:
        senses = [("Definicja", "d", "")]
    return {
        "id": number,
        "headword": headword,
        "url": f"{UW_URL}/slug{number}/",
        "fields": labelled(
            fields or [("Informacja o pochodzeniu jednostki", "x", "")]
        ),
        "senses": [{"fields": labelled(senses)}] if senses else [],
        "tags": [{"label": "Rzeczownik"}],
        "dataset": "obserwatorium_uw",
    }


def export_uw(
    tmp_path: Path, records: list[dict[str, Any]]
) -> dict[str, list[dict[str, str]]]:
    """Return the Stage 00b tables."""
    sources = tmp_path / "sources"
    singleton_lists_write_manifest(sources, "obserwatorium_uw")
    write_raw_jsonl(
        tmp_path / "raw",
        "obserwatorium_uw",
        "uw.jsonl",
        records,
        json_columns=["id", "headword", "url", "fields", "senses", "tags"],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("obserwatorium_uw",),
        )
    )
    tables = {}
    for prefix, folder in (("", out), ("deferred/", out / "deferred")):
        for path in (folder / "obserwatorium_uw").glob("[!s]*.tsv"):
            header, *lines = path.read_text("utf-8").splitlines()
            names = split_tsv_line(header + "\n")
            tables[prefix + path.stem] = [
                dict(zip(names, split_tsv_line(line + "\n"), strict=True))
                for line in lines
            ]
    return tables


def uw_references(
    tables: dict[str, list[dict[str, str]]],
) -> list[tuple[str, ...]]:
    """Return target, homonym and sense of every reference."""
    return [
        (row["target"], row["target_homonym"], row["target_sense"])
        for row in tables["references"]
    ]


def uw_texts(tables: dict[str, list[dict[str, str]]]) -> list[str]:
    """Return the parsed example texts of the tables."""
    return [json.loads(row["text"]) for row in tables["examples"]]


UW_YEARS = [
    {"label": "Zarejestrowane w 2021"},
    {"label": "Opracowane w 2022"},
]


def uw_listed(
    number: int,
    headword: str,
    fields: list[tuple[str, str, str]] | None = None,
    senses: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """Return a record which no listed condition takes by itself."""
    record = uw_record(number, headword, senses=senses)
    del record["fields"]
    if fields:
        record["fields"] = [
            {"label": label, "text": text, **({"html": html} if html else {})}
            for label, text, html in fields
        ]
    record["tags"] += UW_YEARS
    return record


def uw_reasons(rows: list[dict[str, str]]) -> list[tuple[str, str, str]]:
    """Return headword, reason and columns of every deferred row."""
    return [
        (
            json.loads(row["headword"]),
            row["defer_reason"],
            row["defer_columns"],
        )
        for row in rows
    ]
