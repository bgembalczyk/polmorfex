"""Tests that samples never show facts of a closed source."""

import zipfile
from pathlib import Path

from polmorfex.core.source_flags import (
    Capability,
    public_source_ids,
    sources_with,
)
from polmorfex.pipeline.runner import PipelineOptions, run_pipeline
from tests.test_base_lemmas_and_relations import create_fixture_sources

# Open word, with a cut that only the closed Polish WFN supports.
CANARY_WORD = "kotek"
CANARY_BASE = "kot"
CANARY_CUT = f"{CANARY_BASE}+ek"


def run_with_closed_link(root: Path, *, manual: bool = False) -> Path:
    """Run the pipeline on a word whose cut only WFN knows."""
    sources, downloads = create_fixture_sources(root / "data")
    sgjp = downloads / "lexical" / "sgjp" / "sgjp-20261115.tab"
    sgjp.write_text(
        sgjp.read_text(encoding="utf-8")
        + f"{CANARY_WORD}\t{CANARY_WORD}\tsubst:sg:nom:m2\t\t\n"
        + f"{CANARY_BASE}\t{CANARY_BASE}\tsubst:sg:nom:m2\t\t\n",
        encoding="utf-8",
    )
    wfn = downloads / "lexical" / "polish_wfn" / "polish-wfn-0.5.zip"
    with zipfile.ZipFile(wfn, "w") as archive:
        archive.writestr(
            "polish-wfn-0.5/polish-wfn.tsv",
            "0\tdom\tdom\t\t\n1\tdomek\tdomek\t\t0\n2\tmama\tmama\t\t0\n"
            f"3\t{CANARY_BASE}\t{CANARY_BASE}\t\t\n"
            f"4\t{CANARY_WORD}\t{CANARY_WORD}\t\t3\n",
        )
    useg = (
        sources
        / "lexical"
        / "unisegments_metamorphosis"
        / "pol-Metamorphosis.useg"
    )
    useg.write_text(
        useg.read_text(encoding="utf-8")
        + (
            ""
            if not manual
            else f"{CANARY_WORD}\t{CANARY_WORD}\tNOUN\tkot + ek\t"
            '{"annot_name": "x", "segmentation": '
            '[{"span": [0, 1, 2]}, {"span": [3, 4]}]}\n'
        ),
        encoding="utf-8",
    )
    stages = root / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
        )
    )
    return stages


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


def heuristic_of(path: Path) -> str:
    """Return the heuristic cell of the canary row of a manual table."""
    lines = path.read_text("utf-8").splitlines()
    header = lines[0].split("\t")
    (row,) = (
        dict(zip(header, line.split("\t"), strict=True))
        for line in lines[1:]
        if line.startswith(f"{CANARY_WORD}\t")
    )
    return row["heuristic"]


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
