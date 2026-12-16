"""Tests for command-line argument validation and error reporting."""

import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from polmorfex.cli import main

if TYPE_CHECKING:
    from pathlib import Path

_USAGE_ERROR = 2


@pytest.mark.parametrize(
    "argv",
    [
        ["stage01", "--workers", "-3"],
        ["stage01", "--workers", "0"],
    ],
)
def test_out_of_range_numbers_are_usage_errors(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bad numeric options fail in argparse, not deep in a stage."""
    with pytest.raises(SystemExit) as exit_info:
        main(argv)

    assert exit_info.value.code == _USAGE_ERROR
    assert "out of range" in capsys.readouterr().err


@pytest.mark.parametrize(
    "command",
    [
        ["stage02", "--stage01-dir"],
    ],
)
def test_missing_input_is_reported_without_traceback(
    command: list[str],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A stage with no input prints ``error: ...`` and exits 1."""
    argv = [*command, str(tmp_path / "nope"), "--output-dir", str(tmp_path)]

    with pytest.raises(SystemExit) as exit_info:
        main(argv)

    assert exit_info.value.code == 1
    assert capsys.readouterr().err.startswith("error: ")


def test_non_integer_option_has_readable_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Argparse must not print the internal type function."""
    with pytest.raises(SystemExit):
        main(["stage01", "--workers", "abc"])

    assert "invalid integer: 'abc'" in capsys.readouterr().err


def test_package_is_runnable() -> None:
    """``python -m polmorfex`` works."""
    subprocess.run(
        [sys.executable, "-m", "polmorfex", "--help"],
        check=True,
        capture_output=True,
    )
