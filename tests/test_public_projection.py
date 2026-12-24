"""Tests that samples never show facts of a closed source."""

from typing import TYPE_CHECKING

from tests.test_helpers import (
    CANARY_CUT,
    CANARY_WORD,
    run_with_closed_link,
)

if TYPE_CHECKING:
    from pathlib import Path

# Open word, with a cut that only the closed Polish WFN supports.


def test_samples_do_not_show_a_cut_only_a_closed_source_knows(
    tmp_path: Path,
) -> None:
    """No sample file of any stage carries the closed-source fact."""
    stages = run_with_closed_link(tmp_path)
    # The full tables have the cut, so the sample check is meaningful.
    assert any(
        CANARY_CUT in path.read_text("utf-8")
        for path in stages.rglob("*.tsv")
        if not path.name.startswith("sample_")
    )
    leaks = [
        f"{path.relative_to(stages)}: {line}"
        for path in sorted(stages.rglob("sample_*"))
        if path.is_file()
        for line in path.read_text("utf-8").splitlines()
        if CANARY_CUT in line or (CANARY_WORD in line and "polish_wfn" in line)
    ]
    assert not leaks, leaks
