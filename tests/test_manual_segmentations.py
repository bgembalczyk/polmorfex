"""Tests for the manual morph boundaries carried by Stage 04."""

import csv
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from polmorfex.core.paths import MORPH_INVENTORY_DIRNAME
from polmorfex.core.source_flags import (
    Capability,
    SourceFlag,
    sources_with,
    spec_of,
)
from polmorfex.pipeline.manual_segmentations import (
    EVAL,
    EVAL_MODULUS,
    MANUAL_SEGMENTATIONS_FILENAME,
    TRAIN,
    Annotation,
    lemma_families,
    parse_annotation,
    split_of,
    write_manual_segmentations,
)
from polmorfex.pipeline.manual_segmentations.functions import (
    format_spans,
    intervals,
)
from polmorfex.pipeline.runner import (
    DEPENDENCIES,
    STAGES,
    PipelineOptions,
    run_pipeline,
)
from tests.test_base_lemmas_and_relations import create_fixture_sources

SOURCE = "unisegments_metamorphosis"
TOLERANCE = 100


def native_row(
    form: str,
    lemma: str,
    text: str,
    payload: object,
    number: int = 1,
) -> tuple[str, ...]:
    """Build a native Stage 00b row of the manual source."""
    body = payload if isinstance(payload, str) else json.dumps(payload)
    return (str(number), form, lemma, "NOUN", text, body)


def spans(*groups: list[int]) -> dict[str, object]:
    """Build the annotation payload of the given index groups."""
    return {
        "annot_name": "tester",
        "segmentation": [{"span": group} for group in groups],
    }


def test_spans_become_segments_and_unicode_intervals() -> None:
    """Segments, their intervals and the annotator are kept."""
    item = parse_annotation(
        SOURCE,
        native_row(
            "hermionę",
            "Hermiona",
            "hermion + ę",
            spans([0, 1, 2, 3, 4, 5, 6], [7]),
        ),
    )
    assert item.reason == ""
    assert item.segments == ("hermion", "ę")
    assert item.spans == (((0, 7),), ((7, 8),))
    assert item.lemmas == ("hermiona",)
    assert item.annotator == "tester"
    assert item.annotation == "manual"
    assert format_spans(item.spans) == "0:7+7:8"


def test_a_segment_may_be_split_into_intervals_and_carry_a_label() -> None:
    """Non-contiguous segments keep every interval, and their labels."""
    payload = {
        "segmentation": [
            {"span": [0, 1, 3], "type": "root"},
            {"span": [2], "type": "infix"},
        ]
    }
    item = parse_annotation(
        SOURCE, native_row("kork", "kork", "kok + r", payload)
    )
    assert item.segments == ("kok", "r")
    assert item.spans == (((0, 2), (3, 4)), ((2, 3),))
    assert item.labels == ("root", "infix")
    assert intervals([5, 1, 2, 3]) == ((1, 4), (5, 6))


@pytest.mark.parametrize(
    ("payload", "text", "reason"),
    [
        ("not json", "ab + c", "invalid_annotation_json"),
        ("[]", "ab + c", "invalid_annotation_json"),
        ("{}", "ab + c", "no_spans"),
        (spans([0, 1], [1, 2]), "ab + c", "spans_not_a_partition"),
        (spans([0, 1]), "ab + c", "spans_not_a_partition"),
        (spans([0, 1], [2]), "a + bc", "text_differs_from_spans"),
    ],
)
def test_unusable_annotations_say_why(
    payload: object, text: str, reason: str
) -> None:
    """Every annotation that is set aside names its reason."""
    item = parse_annotation(SOURCE, native_row("abc", "abc", text, payload))
    assert item.reason == reason
    assert item.segments == ()


def test_lemma_families_stay_on_one_side_of_the_split() -> None:
    """Forms that share a lemma are never split across the sets."""
    groups = [
        ("chcieć", "by", "być"),
        ("być",),
        ("pisać",),
        ("by",),
        ("dom",),
    ]
    families = lemma_families(groups)
    assert families["chcieć"] == families["by"] == families["być"] == "by"
    assert families["pisać"] == "pisać"
    sides = {lemma: split_of(family) for lemma, family in families.items()}
    assert sides["chcieć"] == sides["by"] == sides["być"]
    assert {split_of(f"lemma{i}") for i in range(50)} == {EVAL, TRAIN}
    held_out = sum(split_of(f"lemma{i}") == EVAL for i in range(1000))
    assert abs(held_out - 1000 / EVAL_MODULUS) < TOLERANCE


def annotation(
    word: str,
    lemma: str,
    segments: tuple[str, ...],
    number: int = 1,
    reason: str = "",
) -> Annotation:
    """Build an ``Annotation`` of the fixture source."""
    start = 0
    found = []
    for morph in segments:
        found.append(((start, start + len(morph)),))
        start += len(morph)
    return Annotation(
        SOURCE,
        number,
        word,
        (lemma,),
        "NOUN",
        "manual",
        "tester",
        "-",
        segments,
        tuple(found),
        (),
        reason,
    )


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read a TSV table as rows keyed by column name."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def test_the_table_compares_manual_and_heuristic_segmentations(
    tmp_path: Path,
) -> None:
    """Each annotation ends as agreeing, differing or deferred."""
    items = [
        annotation("słowem", "słowo", ("słow", "em")),
        annotation("domów", "dom", ("dom", "ów")),
        annotation("kotu", "kot", ("kot", "u")),
        annotation("zły", "zły", (), reason="no_spans"),
        annotation("mamy", "mama", ("mam", "y"), number=1),
        annotation("mamy", "mama", ("ma", "my"), number=2),
    ]
    heuristic = {
        "słowem": [("słow+em", "03d_inflection", True)],
        "domów": [("dom+ów", "03d_inflection", True)],
        "kotu": [("ko+tu", "03d_inflection", True)],
        "mamy": [("mam+y", "03d_inflection", True)],
    }
    flag = int(SourceFlag.UNISEGMENTS_METAMORPHOSIS)
    table, coverage = write_manual_segmentations(
        tmp_path, items, heuristic, flag
    )
    rows = {
        (row["word"], row["segments"]): row
        for row in read_rows(tmp_path / MANUAL_SEGMENTATIONS_FILENAME)
    }
    assert rows["słowem", "słow+em"]["status"] == "agrees"
    assert rows["kotu", "kot+u"]["status"] == "differs"
    assert rows["kotu", "kot+u"]["heuristic"] == "ko+tu@03d_inflection"
    assert rows["zły", "-"]["status"] == "deferred"
    assert rows["zły", "-"]["reason"] == "no_spans"
    assert rows["mamy", "ma+my"]["alternatives"] == "mam+y"
    assert rows["mamy", "mam+y"]["alternatives"] == "ma+my"
    assert rows["mamy", "ma+my"]["status"] == "differs"
    assert table["rows"] == len(items)
    report: dict[str, Any] = dict(coverage)
    source = report["sources"][SOURCE]
    assert source["annotations"] == len(items)
    assert source["carried"] == len(items) - 1
    assert source["deferred_reasons"] == {"no_spans": 1}
    assert report["leakage"]["lemmas_in_both_splits"] == 0


def test_closed_sources_are_kept_out_of_the_sample(tmp_path: Path) -> None:
    """Rows of a source that may not be shown stay in the full table."""
    items = [annotation("słowem", "słowo", ("słow", "em"))]
    write_manual_segmentations(tmp_path, items, {}, 0)
    sample = tmp_path / "sample_manual_segmentations.tsv"
    assert len(read_rows(tmp_path / MANUAL_SEGMENTATIONS_FILENAME)) == 1
    assert read_rows(sample) == []


def test_pipeline_carries_the_manual_segmentation_to_the_result(
    tmp_path: Path,
) -> None:
    """A known manual split reaches Stage 04, next to its heuristic."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
        )
    )
    directory = stages / MORPH_INVENTORY_DIRNAME
    rows = {
        row["word"]: row
        for row in read_rows(directory / MANUAL_SEGMENTATIONS_FILENAME)
    }
    assert rows["słowem"]["segments"] == "słow+em"
    assert rows["słowem"]["spans"] == "0:4+4:6"
    assert rows["słowem"]["status"] == "agrees"
    assert rows["słowem"]["annotator"] == "fixture"
    assert rows["chciałabym"]["status"] == "deferred"
    assert rows["chciałabym"]["reason"] == "no_spans"
    summary = yaml.safe_load(
        (directory / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    coverage = summary["manual_segmentations"]
    assert coverage["requested"] is True
    source = coverage["sources"][SOURCE]
    assert source["annotations"] == len(rows)
    assert source["deferred_reasons"] == {"no_spans": 1}
    assert "manual_segmentations" in summary["tables"]
    assert coverage["leakage"]["lemmas_in_both_splits"] == 0


def test_registry_annotation_matches_the_source_manifest() -> None:
    """The registry says ``manual`` as the source manifest does."""
    manifest = yaml.safe_load(
        Path(
            "data/sources/lexical/unisegments_metamorphosis/SOURCE.yaml"
        ).read_text(encoding="utf-8")
    )
    kinds = {
        item["annotation"]
        for item in manifest["files"]
        if "annotation" in item
    }
    assert kinds == {spec_of(SOURCE).annotation} == {"manual"}
    assert Capability.BOUNDARIES in spec_of(SOURCE).capabilities
    assert sources_with(Capability.BOUNDARIES) == {SOURCE}


def test_stage_04_depends_on_the_native_tables_of_stage_00b() -> None:
    """A change of the manual tables makes Stage 04 stale."""
    assert 1 in DEPENDENCIES[STAGES.index("04")]
