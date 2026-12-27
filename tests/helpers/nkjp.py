"""Helpers for building and checking NKJP exports (REF-397)."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)

if TYPE_CHECKING:
    from pathlib import Path

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    dump_yaml,
)
from tests.helpers.constants import NKJP_COLUMNS
from tests.helpers.manifests import load_yaml_mapping, write_manifest

# Token, lemma, tag, no space before and the reason of the deferral.
WORDS = [
    ("Kot", "kot", "subst:sg:nom:m2", False, "sentence_start_token"),
    ("i", "i", "conj", False, ""),
    ("koty", "kot", "subst:pl:nom:m2", False, "lemma_other_than_token"),
    ("em", "em", "aglt:sg:pri:imperf:wok", True, "wrong_agglutinate_lemma"),
    ("śmy", "być", "aglt:pl:pri:imperf:nwok", True, "lemma_other_than_token"),
    ("ż", "+ż", "qub", True, "affix_notation_lemma"),
    ("+", "+", "interp", False, ""),
    (".", ".", "interp", True, "no_space_before"),
    ("_", "_", "interp", False, ""),
    ("pro\xadszył", "proszył", "praet:sg:m1:imperf", False, ""),
]


def nkjp_sentence(*words: tuple[str, str, str, bool]) -> dict[str, Any]:
    """Return a sentence of ``(token, lemma, tag, no space)`` words."""
    tokens, lemmas, tags, nps = (
        list(column) for column in zip(*words, strict=True)
    )
    return {
        "cposes": ["X"] * len(words),
        "lemmas": lemmas,
        "nps": nps,
        "poses": [tag.partition(":")[0] for tag in tags],
        "tags": tags,
        "tokens": tokens,
        "split": "train",
        "dataset": "nkjp1m",
    }


def write_nkjp(root: Path, sentences: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of NKJP1M, one file."""
    path = root / "nkjp1m" / "nkjp1m" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(item) + "\n" for item in sentences),
        encoding="utf-8",
    )
    columns = [*NKJP_COLUMNS, "split", "dataset"]
    table = {
        "path": path.relative_to(root).as_posix(),
        "columns": columns,
        "json_columns": NKJP_COLUMNS,
    }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"nkjp1m": {"nkjp1m": {"records": table}}}}),
        encoding="utf-8",
    )


def export_nkjp(
    tmp_path: Path,
    sentences: list[dict[str, Any]] | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Run Stage 00b over NKJP1M ``sentences``."""
    if sentences is None:
        sentences = [
            {
                "cposes": ["N", "V"],
                "lemmas": ["kot", "spać"],
                "nps": [False, True],
                "poses": ["subst", "fin"],
                "tags": ["subst:sg:nom:m1", "fin:sg:ter:imperf"],
                "tokens": ["Kot", "śpi"],
                "split": "train",
                "dataset": "nkjp1m",
            },
            {
                "cposes": ["N"],
                "lemmas": ["pies"],
                "nps": [False],
                "poses": ["subst"],
                "tags": ["subst:sg:nom:m1"],
                "tokens": ["Pies"],
                "split": "test",
                "dataset": "nkjp1m",
            },
        ]
    sources_dir = tmp_path / "sources"
    write_manifest(sources_dir / "lexical" / "nkjp1m", ["a.jsonl"], "git")
    write_nkjp(tmp_path / "raw", sentences)
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources_dir,
            output_dir=tmp_path / "words",
            sources=("nkjp1m",),
        )
    )
    directory = result.summary_path.parent
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    return directory, summary["tables"]["nkjp1m"]
