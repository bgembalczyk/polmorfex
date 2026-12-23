"""Tests for the opt-in Polish WFN links."""

from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.derivational_segmentation import (
    DerivationalSegmentationOptions,
    segment_derivations,
)
from polmorfex.pipeline.polish_wfn import MergeInputs, merge_polish_wfn
from polmorfex.pipeline.relation_partition import DerivMeta
from tests.test_helpers import NODES, sources

if TYPE_CHECKING:
    from pathlib import Path


def test_only_known_affixes_are_added(tmp_path: Path) -> None:
    """MorphyNet wins; other links are deferred with a reason."""
    sources(tmp_path)
    morphynet = SourceFlag.MORPHYNET
    ek = DerivMeta("ek", "suffix", "N", "N")
    po = DerivMeta("po", "prefix", "N", "N")
    ik = DerivMeta("ik", "suffix", "N", "N")
    derivations = {
        ("domek", "dom"): (int(morphynet), {ek}),
        ("pokot", "kot"): (int(morphynet), {po}),
        ("domik", "do"): (int(morphynet), {ik}),
    }
    allowed = frozenset(word.lower() for word, _ in NODES)

    deferred = merge_polish_wfn(
        MergeInputs(derivations, tmp_path, tmp_path, allowed)
    )

    wfn = SourceFlag.POLISH_WFN
    assert derivations["domek", "dom"] == (morphynet | wfn, {ek})
    assert derivations["podomek", "domek"] == (
        wfn,
        {DerivMeta("po", "prefix", "U", "U")},
    )
    assert derivations["arcydom", "dom"] == (
        wfn,
        {DerivMeta("arcy", "prefix", "U", "U")},
    )
    assert derivations["domyszcze", "dom"] == (
        wfn,
        {DerivMeta("yszcze", "suffix", "U", "U")},
    )
    assert dict(deferred) == {
        ("dam", "dom"): "no_concatenation",
        ("domasa", "dom"): "suffix_form_only",
        ("domik", "dom"): "morphynet_priority",
        ("domisko", "dom"): "unknown_affix",
        ("niedomek", "domek"): "negation",
        ("perdom", "dom"): "pl_only_short_affix",
    }


def test_wfn_only_base_is_not_reported_as_uncut(tmp_path: Path) -> None:
    """A WFN link says nothing about the structure of its base."""
    header = "word\tbase_lemma\tmorpheme\taffix_type\t"
    relations = tmp_path / "relations"
    relations.mkdir()
    (relations / "derivations.tsv").write_text(
        f"{header}sources\n"
        "pobudynek\tbudynek\tpo\tprefix\tpolish_wfn\n"
        "domek\tdom\tek\tsuffix\tmorphynet,polish_wfn\n",
        encoding="utf-8",
    )
    (relations / "ambiguous.tsv").write_text(
        f"{header}derivation_sources\n", encoding="utf-8"
    )

    segment_derivations(
        DerivationalSegmentationOptions(
            word_relations_dir=relations, output_dir=tmp_path / "03a"
        )
    )

    no_cut = (tmp_path / "03a" / "no_cut.tsv").read_text(encoding="utf-8")
    assert no_cut.splitlines() == [
        "word\tsources",
        "dom\tmorphynet,polish_wfn",
    ]
    deferred = tmp_path / "03a" / "deferred" / "wfn_only_bases.tsv"
    assert deferred.read_text(encoding="utf-8").splitlines() == [
        "word\tsources",
        "budynek\tpolish_wfn",
    ]
