"""Tests of the polish_wfn source package."""

import zipfile
from typing import TYPE_CHECKING

from polmorfex.pipeline.polish_wfn.constants import WFN_MEMBER
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_helpers import read_jsonl, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from polmorfex.source_modules.polish_wfn.reader import PolishWfnReader
from tests.test_helpers import assert_staged

if TYPE_CHECKING:
    from pathlib import Path


def test_wfn_links_a_word_to_its_parent(tmp_path: Path) -> None:
    """The fifth column names the node a word derives from."""
    path = tmp_path / "wfn.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "polish-wfn-0.5/polish-wfn.tsv",
            "1\tsłowo\tsłowo\t\t\n2\tsłownik\tsłownik\t\t1\n",
        )
    assert assert_staged(PolishWfnReader((path,)), tmp_path) == [
        Entry("słowo"),
        Entry("słownik", links=(("słownik", "słowo", "derivation"),)),
    ]


def test_polish_wfn_exports_only_the_network(tmp_path: Path) -> None:
    """The README and sub-licenses in the archive are not exported."""
    sources = tmp_path / "sources"
    wfn = sources / "lexical" / "polish_wfn"
    write_manifest(wfn, ["wfn.zip"], "git")
    with zipfile.ZipFile(wfn / "wfn.zip", "w") as archive:
        archive.writestr(WFN_MEMBER, "1\tkot\tn\t\t\n2\tkotek\tn\t\t1\n")
        archive.writestr("polish-wfn-0.5/README", "DATA RESOURCE\n")
        archive.writestr("polish-wfn-0.5/sub-licenses/x-license", "Licence\n")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    directory = result.summary_path.parent / "polish_wfn"
    assert not (directory / "archive_text.jsonl").exists()
    words = [row["word"] for row in read_jsonl(directory / "records.jsonl")]
    assert words == ["kot", "kotek"]
