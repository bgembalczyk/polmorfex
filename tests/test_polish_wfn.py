"""Tests for the opt-in Polish WFN links."""

import zipfile
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.derivational_segmentation import (
    DerivationalSegmentationOptions,
    segment_derivations,
)
from polmorfex.pipeline.polish_wfn import merge_polish_wfn
from polmorfex.pipeline.relation_partition import DerivMeta

if TYPE_CHECKING:
    from pathlib import Path

# (word, parent node) in node order; the node id is the list index.
NODES = (
    ("dom", ""),
    ("Domek", "0"),
    ("podomek", "1"),
    ("niedomek", "1"),
    ("domisko", "0"),
    ("dam", "0"),
    ("domik", "0"),
    ("arcydom", "0"),
    ("perdom", "0"),
    ("domyszcze", "0"),
    ("domasa", "0"),
)


def sources(root: Path) -> None:
    """Create the fixture sources under ``root``."""
    root /= "lexical"
    suffixes = root / "wiktionary_suffixes"
    suffixes.mkdir(parents=True)
    (suffixes / "SOURCE.yaml").write_text(
        "id: wiktionary_suffixes\nname: Suffixes\nfiles:\n"
        f"  - path: suffixes.tsv\n    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )
    (suffixes / "suffixes.tsv").write_text(
        "suffix\tsources\tkind\nyszcze\ten\tsuffix\nasa\ten\tsuffix_form\n",
        encoding="utf-8",
    )
    prefixes = root / "wiktionary_prefixes"
    prefixes.mkdir(parents=True)
    (prefixes / "SOURCE.yaml").write_text(
        "id: wiktionary_prefixes\nname: Prefixes\nfiles:\n"
        f"  - path: prefixes.tsv\n    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )
    (prefixes / "prefixes.tsv").write_text(
        "prefix\tsources\narcy\ten,pl\nper\tpl\n", encoding="utf-8"
    )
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
        for node, (word, parent) in enumerate(NODES)
    )
    with zipfile.ZipFile(source / "wfn.zip", "w") as archive:
        archive.writestr("polish-wfn-0.5/polish-wfn.tsv", rows)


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

    deferred = merge_polish_wfn(derivations, tmp_path, tmp_path, allowed)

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
