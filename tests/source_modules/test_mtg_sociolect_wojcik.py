"""Tests of the mtg_sociolect_wojcik source package."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_helpers import write_manifest

if TYPE_CHECKING:
    from pathlib import Path

from typing import TYPE_CHECKING

from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_mtg_thesis_skips_front_matter_etymons_and_pronunciation(
    tmp_path: Path,
) -> None:
    """Only the dictionary itself is text."""
    entries = read(
        "mtg_sociolect_wojcik",
        tmp_path,
        "Praca licencjacka\n"
        "art (wym. /\u0251\u02d0t/art) \u2018ilustracja\u2019\n"
        "<ang. art\n\u2018sztuka\u2019>\n",
    )
    assert [entry.form for entry in entries] == ["art", "ilustracja"]


def test_mtg_dictionary_keeps_entries_but_not_raw_lines(
    tmp_path: Path,
) -> None:
    """Only the parsed entries of the MTG text are exported."""
    sources = tmp_path / "sources"
    mtg = sources / "texts" / "mtg_sociolect_wojcik"
    write_manifest(mtg, ["slownik.txt"], "git")
    (mtg / "slownik.txt").write_text(
        "acid \u2018kwas\u2019 ma ten sens. flash \u2018b\u2019 tez.\n",
        encoding="utf-8",
    )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"mtg_sociolect_wojcik"}),
        )
    )
    directory = result.summary_path.parent / "mtg_sociolect_wojcik"
    names = {path.name for path in directory.iterdir()}
    assert "lines.jsonl" not in names
    assert "dictionary_entries.jsonl" in names
