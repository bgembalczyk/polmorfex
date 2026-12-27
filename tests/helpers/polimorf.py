"""Helpers for building and checking polimorf exports (REF-426)."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from tests.helpers.manifests import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

COLUMNS = ("form", "lemma", "tag", "name_category", "qualifier", "dataset")
COMMON = "nazwa_pospolita"

KOT = ("kot", "kot", "subst:sg:nom:m2", COMMON, "")
FIRM = ("Żabka", "Żabka", "subst:sg:nom:f", f"{COMMON}|nazwa_firmy", "")
KTO = ("kto", "kto", "subst:sg:nom:m1", "", "")
PO = ("po", "po", "prep:loc", "", 'arch._(tylko_po_"ku")')
AFF = ("czytany", "czytać", "ppas:sg:nom:m1:imperf:aff", "", "rzad.")
NEG = ("nieczytany", "czytać", "ppas:sg:nom:m1:imperf:neg", "", "rzad.")


def export_polimorf(
    tmp_path: Path, rows: Sequence[tuple[str, ...]]
) -> tuple[Path, dict[str, Any]]:
    """Export ``rows`` of Stage 00a, and return the 00b tables."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "polimorf", ["p.tab"], "git")
    raw = tmp_path / "raw"
    path = raw / "polimorf" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(
            json.dumps(
                dict(zip(COLUMNS, (*row, "polimorf"), strict=True)),
                ensure_ascii=False,
            )
            + "\n"
            for row in rows
        ),
        encoding="utf-8",
    )
    table = {
        "path": "polimorf/records.jsonl",
        "columns": list(COLUMNS),
        "json_columns": [],
    }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"polimorf": {"p.tab": {"records": table}}}}),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("polimorf",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    return out, summary["tables"]["polimorf"]


def stored(out: Path, name: str = "records") -> list[str]:
    """Return the lines of a table of Stage 00b, without the header."""
    path = out / "polimorf" / f"{name}.tsv"
    return path.read_text(encoding="utf-8").splitlines()[1:]
