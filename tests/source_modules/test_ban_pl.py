"""Tests of the ban_pl source package."""

import zipfile
from typing import TYPE_CHECKING

from tests.test_helpers import assert_staged, get_reader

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
