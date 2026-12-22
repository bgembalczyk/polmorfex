"""Tests for command-line argument validation, aliases, and errors."""

import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from polmorfex.cli import build_parser, main

if TYPE_CHECKING:
    from pathlib import Path

from tests.test_helpers import USAGE_ERROR


@pytest.mark.parametrize(
    "argv",
    [
        ["words", "--workers", "-3"],
        ["words", "--workers", "0"],
        ["stage01", "--workers", "-3"],
        ["run", "--workers", "0"],
    ],
)
def test_out_of_range_numbers_are_usage_errors(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bad numeric options fail in argparse, not deep in a step."""
    with pytest.raises(SystemExit) as exit_info:
        main(argv)

    assert exit_info.value.code == USAGE_ERROR
    assert "out of range" in capsys.readouterr().err


@pytest.mark.parametrize(
    "command",
    [
        ["word-relations", "--words-dir"],
        ["stage02", "--stage01-dir"],
    ],
)
def test_missing_input_is_reported_without_traceback(
    command: list[str],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A step with no input prints ``error: ...`` and exits 1."""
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
        main(["words", "--workers", "abc"])

    assert "invalid integer: 'abc'" in capsys.readouterr().err


def test_domain_and_stage_aliases_parse() -> None:
    """Domain commands, legacy ``stage*`` aliases, and ``run`` parse."""
    parser = build_parser()
    assert parser.parse_args(["run", "--workers", "2"]).command == "run"
    assert parser.parse_args(["stage00a"]).command == "stage00a"
    assert parser.parse_args(["stage00b"]).command == "stage00b"
    assert parser.parse_args(["stage00c"]).command == "stage00c"
    assert str(parser.parse_args(["stage01"]).parsed_sources_dir) == (
        "data/stages/00c_normalized_sources"
    )
    assert (
        str(
            parser.parse_args(
                ["stage02", "--stage00c-dir", "custom"]
            ).parsed_sources_dir
        )
        == "custom"
    )
    assert parser.parse_args(["stage00"]).command == "stage00"
    assert parser.parse_args(["stage01"]).command == "stage01"
    assert parser.parse_args(["base-lemmas"]).command == "base-lemmas"
    args = parser.parse_args(["stage03c", "--stage03b-dir", "custom_dir"])
    assert str(args.derivations_seg_dir) == "custom_dir"


def test_package_is_runnable() -> None:
    """``python -m polmorfex`` works."""
    subprocess.run(
        [sys.executable, "-m", "polmorfex", "--help"],
        check=True,
        capture_output=True,
    )
