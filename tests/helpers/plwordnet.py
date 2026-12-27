"""Helpers for the ``plwordnet`` cleanup tests (REF-426)."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_REL_KEY,
    PLWN_DC_TYPE_KEY,
)
from tests.helpers.manifests import (
    load_yaml_mapping,
    singleton_lists_write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path

type Child = dict[str, Any]
type Summary = dict[str, Any]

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


def export_plwordnet(
    tmp_path: Path,
    entries: list[dict[str, Any]],
    synsets: list[dict[str, Any]],
) -> tuple[Path, Summary]:
    """Run Stage 00b on the records; return its directory and tables."""
    raw = tmp_path / "raw"
    (raw / "plwordnet").mkdir(parents=True)
    tables = {}
    for table, records in (("lexical_entries", entries), ("synsets", synsets)):
        path = f"plwordnet/{table}.jsonl"
        (raw / path).write_text(
            "".join(json.dumps(record) + "\n" for record in records), "utf-8"
        )
        tables[table] = {
            "path": path,
            "columns": list(records[0]),
            "json_columns": ["record"],
        }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"plwordnet": {"wn.xml.gz": tables}}}), "utf-8"
    )
    singleton_lists_write_manifest(tmp_path / "sources", "plwordnet")
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=tmp_path / "sources",
            output_dir=tmp_path / "out",
            sources=("plwordnet",),
        )
    )
    summary = load_yaml_mapping((tmp_path / "out/SUMMARY.yaml").read_text())
    return tmp_path / "out", summary["tables"]["plwordnet"]


def table_lines(path: Path) -> list[list[str]]:
    """Return the cells of the lines of a TSV without its header."""
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    return [line.split("\t") for line in lines]


def deferred_synsets(out: Path) -> list[tuple[str, str, str]]:
    """Return the id, reason and columns of each deferred synset."""
    path = out / "deferred/plwordnet/synsets.tsv"
    header = path.read_text(encoding="utf-8").splitlines()[0].split("\t")
    at = header.index("id")
    return [(row[at], row[-2], row[-1]) for row in table_lines(path)]
