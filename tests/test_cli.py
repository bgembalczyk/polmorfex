"""Tests for command-line argument validation and error reporting."""

import pytest

from polmorfex import main

_USAGE_ERROR = 2


@pytest.mark.parametrize(
    "argv",
    [
        ["stage01", "--workers", "-3"],
        ["stage01", "--workers", "0"],
        ["graphs", "--top-paradigms", "-1"],
        ["graphs", "--expand-multilevel", "-1"],
        ["graphs", "--serve-only", "--port", "99999"],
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
