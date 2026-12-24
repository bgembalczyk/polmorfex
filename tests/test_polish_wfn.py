"""Tests for the opt-in Polish WFN links."""

from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SourceFlag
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
