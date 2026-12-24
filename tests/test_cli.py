"""Tests for command-line argument validation, aliases, and errors."""

import subprocess
import sys
from typing import TYPE_CHECKING, get_args

import pytest

from polmorfex.cli import main
from polmorfex.cli.commands import (
    cmd_base_lemmas,
    cmd_detect_compounds,
    cmd_morph_inventory,
    cmd_parse_sources,
    cmd_raw_sources,
    cmd_run,
    cmd_segment_derivations,
    cmd_segment_inflections,
    cmd_source_words,
    cmd_word_relations,
    cmd_words,
)
from polmorfex.cli.options import (
    DetectCompoundsArgs,
    StageName,
    WordRelationsArgs,
    WordsArgs,
)
from polmorfex.pipeline.constants import STAGES

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

from tests.test_helpers import USAGE_ERROR, parse_cli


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
    """Bad numeric options fail while parsing, not deep in a step."""
    with pytest.raises(SystemExit) as exit_info:
        main(argv)

    assert exit_info.value.code == USAGE_ERROR
    assert "Must be >= 1" in capsys.readouterr().err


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
    """A non-numeric ``--workers`` names the option and the value."""
    with pytest.raises(SystemExit) as exit_info:
        main(["words", "--workers", "abc"])

    assert exit_info.value.code == USAGE_ERROR
    err = capsys.readouterr().err
    assert "--workers" in err
    assert "abc" in err


def test_config_and_all_sources_exclude_each_other(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The two ways to choose sources cannot be combined."""
    with pytest.raises(SystemExit) as exit_info:
        main(["run", "--config", "pipeline.yaml", "--all-sources"])

    assert exit_info.value.code == USAGE_ERROR
    assert "Mutually exclusive" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("names", "handler"),
    [
        (["raw-sources", "stage00a"], cmd_raw_sources),
        (["source-words", "stage00b"], cmd_source_words),
        (
            [
                "normalize-sources",
                "stage00c",
                "parse-sources",
                "stage00",
                "stage0",
            ],
            cmd_parse_sources,
        ),
        (["words", "stage01"], cmd_words),
        (["word-relations", "stage02"], cmd_word_relations),
        (["base-lemmas", "stage03a"], cmd_base_lemmas),
        (["segment-derivations", "stage03b"], cmd_segment_derivations),
        (["detect-compounds", "stage03c"], cmd_detect_compounds),
        (["segment-inflections", "stage03d"], cmd_segment_inflections),
        (["morph-inventory", "stage04"], cmd_morph_inventory),
        (["run"], cmd_run),
    ],
)
def test_every_command_name_and_alias_reaches_its_handler(
    names: list[str], handler: Callable[..., None]
) -> None:
    """Domain commands and their legacy ``stage*`` aliases agree."""
    for name in names:
        assert parse_cli([name])[0] is handler


def test_legacy_option_aliases_set_the_same_option() -> None:
    """Option spellings by stage number keep working."""
    _, parsed = parse_cli(["stage02", "--stage00c-dir", "custom"])
    options = parsed["args"]
    assert isinstance(options, WordRelationsArgs)
    assert str(options.parsed_sources_dir) == "custom"

    _, parsed = parse_cli(["stage03c", "--stage03b-dir", "custom_dir"])
    options = parsed["args"]
    assert isinstance(options, DetectCompoundsArgs)
    assert str(options.derivations_seg_dir) == "custom_dir"


def test_options_left_out_take_the_default_paths() -> None:
    """A command without options runs on the default directories."""
    _, parsed = parse_cli(["stage01"])
    assert parsed == {}
    assert str(WordsArgs().parsed_sources_dir) == (
        "data/stages/00c_normalized_sources"
    )


def test_stage_names_follow_the_pipeline_stages() -> None:
    """``--from-stage`` accepts every stage and the two groups."""
    assert get_args(StageName.__value__) == (*STAGES, "00", "03")


def test_package_is_runnable() -> None:
    """``python -m polmorfex`` works."""
    subprocess.run(
        [sys.executable, "-m", "polmorfex", "--help"],
        check=True,
        capture_output=True,
    )
