"""Tests for command-line argument validation and errors."""

import subprocess
import sys
from typing import TYPE_CHECKING, get_args

import pytest

from polmorfex.cli import main
from polmorfex.cli.commands import cmd_run
from polmorfex.cli.options import StageName
from polmorfex.pipeline.constants import STAGES

if TYPE_CHECKING:
    from pathlib import Path

from tests.test_helpers import USAGE_ERROR, parse_cli


@pytest.mark.parametrize("workers", ["-3", "0"])
def test_out_of_range_numbers_are_usage_errors(
    workers: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bad numeric options fail while parsing, not deep in a step."""
    with pytest.raises(SystemExit) as exit_info:
        main(["run", "--workers", workers])

    assert exit_info.value.code == USAGE_ERROR
    assert "Must be >= 1" in capsys.readouterr().err


def test_missing_input_is_reported_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A run with no input prints ``error: ...`` and exits 1."""
    nope = str(tmp_path / "nope")

    with pytest.raises(SystemExit) as exit_info:
        main(["run", "--sources-dir", nope, "--stages-dir", str(tmp_path)])

    assert exit_info.value.code == 1
    assert capsys.readouterr().err.startswith("error: ")


def test_non_integer_option_has_readable_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A non-numeric ``--workers`` names the option and the value."""
    with pytest.raises(SystemExit) as exit_info:
        main(["run", "--workers", "abc"])

    assert exit_info.value.code == USAGE_ERROR
    err = capsys.readouterr().err
    assert "--workers" in err
    assert "abc" in err


def test_run_reaches_its_handler() -> None:
    """``run`` is the one command of the application."""
    assert parse_cli(["run"])[0] is cmd_run


def test_stage_names_follow_the_pipeline_stages() -> None:
    """``--from-stage`` accepts every stage and the group."""
    assert get_args(StageName.__value__) == (*STAGES, "00")


def test_package_is_runnable() -> None:
    """``python -m polmorfex`` works."""
    subprocess.run(
        [sys.executable, "-m", "polmorfex", "--help"],
        check=True,
        capture_output=True,
    )
