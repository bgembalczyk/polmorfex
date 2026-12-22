"""Tests that samples never show facts of a closed source."""

from pathlib import Path

from polmorfex.core.source_flags import (
    Capability,
    public_source_ids,
    sources_with,
)
from tests.test_helpers import (
    CANARY_CUT,
    CANARY_WORD,
    heuristic_of,
    run_with_closed_link,
)

# Open word, with a cut that only the closed Polish WFN supports.


def test_the_fixture_reaches_stage_04_with_the_closed_cut(
    tmp_path: Path,
) -> None:
    """The full table has the cut, so the sample test is meaningful."""
    stages = run_with_closed_link(tmp_path)
    full = (stages / "04_morphs" / "word_morphs.tsv").read_text("utf-8")
    assert any(
        line.startswith(f"{CANARY_WORD}\t") and CANARY_CUT in line
        for line in full.splitlines()
    )


def test_samples_do_not_show_a_cut_only_a_closed_source_knows(
    tmp_path: Path,
) -> None:
    """No sample file of any stage carries the closed-source fact."""
    stages = run_with_closed_link(tmp_path)
    leaks = [
        f"{path.relative_to(stages)}: {line}"
        for path in sorted(stages.rglob("sample_*"))
        if path.is_file()
        for line in path.read_text("utf-8").splitlines()
        if CANARY_CUT in line or (CANARY_WORD in line and "polish_wfn" in line)
    ]
    assert not leaks, leaks


def test_the_manual_sample_does_not_show_a_closed_heuristic(
    tmp_path: Path,
) -> None:
    """An open manual cut may not quote a closed analysis."""
    directory = run_with_closed_link(tmp_path, manual=True) / "04_morphs"
    full = heuristic_of(directory / "manual_segmentations.tsv")
    sample = heuristic_of(directory / "sample_manual_segmentations.tsv")
    assert CANARY_CUT in full
    assert sample == "-"


def test_every_inflection_source_is_open() -> None:
    """Tags and frequencies come only from sources that may be shown.

    Stage 04 shows them per row, so a closed inflection source would
    need its own projection first.
    """
    closed = sources_with(Capability.INFLECTIONS) - public_source_ids(
        Path("data/sources")
    )
    assert not closed
