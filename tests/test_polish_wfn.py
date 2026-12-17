"""Tests for the opt-in Polish WFN links."""

import zipfile
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.polish_wfn import merge_polish_wfn
from polmorfex.pipeline.relation_partition import DerivMeta

if TYPE_CHECKING:
    from pathlib import Path

# (word, parent node) in node order; the node id is the list index.
_NODES = (
    ("dom", ""),
    ("Domek", "0"),
    ("podomek", "1"),
    ("niedomek", "1"),
    ("domisko", "0"),
    ("dam", "0"),
    ("domik", "0"),
)


def _sources(root: Path) -> None:
    source = root / "polish_wfn"
    source.mkdir(parents=True)
    (source / "SOURCE.yaml").write_text(
        "id: polish_wfn\nname: WFN\nfiles:\n  - path: wfn.zip\n"
        "    storage: external\n    url: https://example.test/wfn.zip\n"
        f"    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )
    rows = "".join(
        f"{node}\t{word}\t{word}\t\t{parent}\n"
        for node, (word, parent) in enumerate(_NODES)
    )
    with zipfile.ZipFile(source / "wfn.zip", "w") as archive:
        archive.writestr("polish-wfn-0.5/polish-wfn.tsv", rows)


def test_only_known_affixes_are_added(tmp_path: Path) -> None:
    """MorphyNet wins; other links are deferred with a reason."""
    _sources(tmp_path)
    morphynet = SourceFlag.MORPHYNET
    ek = DerivMeta("ek", "suffix", "N", "N")
    po = DerivMeta("po", "prefix", "N", "N")
    ik = DerivMeta("ik", "suffix", "N", "N")
    derivations = {
        ("domek", "dom"): (int(morphynet), {ek}),
        ("pokot", "kot"): (int(morphynet), {po}),
        ("domik", "do"): (int(morphynet), {ik}),
    }
    allowed = frozenset(word.lower() for word, _ in _NODES)

    deferred = merge_polish_wfn(derivations, tmp_path, tmp_path, allowed)

    wfn = SourceFlag.POLISH_WFN
    assert derivations["domek", "dom"] == (morphynet | wfn, {ek})
    assert derivations["podomek", "domek"] == (
        wfn,
        {DerivMeta("po", "prefix", "U", "U")},
    )
    assert dict(deferred) == {
        ("dam", "dom"): "no_concatenation",
        ("domik", "dom"): "morphynet_priority",
        ("domisko", "dom"): "unknown_affix",
        ("niedomek", "domek"): "negation",
    }
