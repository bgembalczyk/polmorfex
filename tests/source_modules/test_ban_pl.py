"""Tests of the ban_pl source package."""

import zipfile
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import public_source_ids, select_sources
from tests.test_helpers import SOURCES_DIR, assert_staged, get_reader

if TYPE_CHECKING:
    from pathlib import Path


def test_ban_pl_reads_the_text_column(tmp_path: Path) -> None:
    """Labels and reasons are metadata."""
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("BAN-PL.csv", "id,Text,Class\n1,dwa s\u0142owa,1\n")
    (tmp_path / "password.txt").write_text("x\n", encoding="utf-8")
    reader = get_reader("ban_pl")
    assert [
        entry.form for entry in assert_staged(reader((path,)), tmp_path)
    ] == [
        "dwa",
        "s\u0142owa",
    ]


def test_ban_pl_requires_explicit_selection_and_disallows_samples() -> None:
    """The opt-in corpus keeps its posts out of public samples."""
    selected = select_sources(SOURCES_DIR, {"ban_pl"})
    assert [manifest.source_id for manifest in selected] == ["ban_pl"]
    assert "ban_pl" not in {
        manifest.source_id for manifest in select_sources(SOURCES_DIR)
    }
    assert "ban_pl" not in public_source_ids(SOURCES_DIR)
