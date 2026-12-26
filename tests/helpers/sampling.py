"""Helpers for sampling words from tables (REF-397)."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.constants import (
    MAX_SAMPLE_ROWS,
)
from polmorfex.core.io import (
    SampledTsvWriter,
)


def sample_words_sentence(*tokens: tuple[str, str, str]) -> dict[str, object]:
    """Return the 00a record of a CCPL sentence of ``tokens``."""
    children: list[dict[str, object]] = []
    for form, base, ctag in tokens:
        children.append(
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": form},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": base},
                            {"tag": "ctag", "text": ctag},
                        ],
                    },
                ],
            }
        )
        children.append({"tag": "ns"})
    return {
        "record": {"tag": "sentence", "children": children[:-1]},
    }


def sample_words(path: Path, order: list[int]) -> list[str]:
    """Write ``order`` as sampled rows and return the sampled words."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path / "t.tsv", path / "sample_t.tsv"),
            ["word"],
        )
        for i in order:
            writer.write_public((f"w{i}",), [f"w{i}", "sgjp"], sampled=True)
    assert writer.sample_rows <= MAX_SAMPLE_ROWS
    lines = (path / "sample_t.tsv").read_text(encoding="utf-8").splitlines()
    return [line.split("\t")[0] for line in lines[1:]]


def sample_after(path: Path, order: list[int]) -> tuple[int, set[str]]:
    """Write unsampled rows and return the topped-up sample."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path / "t.tsv", path / "sample_t.tsv"),
            ["word"],
        )
        for i in order:
            writer.write_public((f"w{i}",), [f"w{i}", "sgjp"], sampled=False)
    lines = (path / "sample_t.tsv").read_text(encoding="utf-8").splitlines()
    return writer.sample_rows, {line.split("\t")[0] for line in lines[1:]}
