"""Helpers for creating fixture sources (REF-397)."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

import gzip
import json
import zipfile
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.runner import PipelineOptions
from polmorfex.pipeline.source_words import functions
from polmorfex.source_modules.obserwatorium_uw.cleanup import (
    cleaner as uw_cleaner,
)
from tests.helpers.constants import NODES
from tests.helpers.manifests import write_manifest


def options(tmp_path: Path) -> PipelineOptions:
    """Create a tiny, two-source managed pipeline."""
    sources_dir, downloads = create_fixture_sources(tmp_path / "data")
    return PipelineOptions(
        sources_dir=sources_dir,
        downloads_dir=downloads,
        stages_dir=tmp_path / "stages",
        workers=1,
        source_ids=frozenset({"morphynet", "sgjp"}),
        to_stage="00c",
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


def create_fixture_sources(root: Path) -> tuple[Path, Path]:
    """Create the fixture sources and downloads directories."""
    sources_dir = root / "sources"
    downloads_dir = root / "downloads"

    (sources_dir / "lexical" / "morphynet").mkdir(parents=True)
    (
        sources_dir / "lexical" / "morphynet" / "pol.derivational.v1.tsv"
    ).write_text(
        "słowo\tsłownik\tN\tN\tnik\tsuffix\n"
        "Dom\tDomek\tN\tN\tek\tsuffix\n"
        "pisać\tpisanie\tV\tN\tnie\tsuffix\n"
        "bić\tbicie\tV\tN\tcie\tsuffix\n"
        "bić\tbicie\tV\tN\tie\tsuffix\n"
        "dołek\tdołeczek\tN\tN\teczek\tsuffix\n"
        "dołek\tdołeczek\tN\tN\tek\tsuffix\n"
        "badać\tbadany\tV\tU\tany\tsuffix\n"
        "badać\tbadany\tV\tN\tany\tsuffix\n"
        "bednarz\tbednarski\tN\tJ\tski\tsuffix\n"
        "bednarz\tbednarski\tN\tN\tski\tsuffix\n"
        "*kъrčь\t-anka\tN\tN\tka\tsuffix\n"
        "слово\t#tag\tN\tN\tg\tsuffix\n"
        "σκοπέω\t+że\tV\tN\tże\tsuffix\n",
        encoding="utf-8",
    )

    (sources_dir / "lexical" / "unisegments_metamorphosis").mkdir(parents=True)
    (
        sources_dir
        / "lexical"
        / "unisegments_metamorphosis"
        / "pol-Metamorphosis.useg"
    ).write_text(
        "chciałabym\tchcieć|by|być\tVERB|AUX|AUX\tchci + a\t{}\n"
        "słowem\tsłowo\tNOUN\tsłow + em\t"
        '{"UD_feats": "", "annot_name": "fixture", "segmentation": '
        '[{"span": [0, 1, 2, 3]}, {"span": [4, 5]}]}\n',
        encoding="utf-8",
    )

    (downloads_dir / "lexical" / "sgjp").mkdir(parents=True)
    (downloads_dir / "lexical" / "sgjp" / "sgjp-20261115.tab").write_text(
        "#!DICT-ID test\n"
        "#<COPYRIGHT>\n"
        "Copyright notice line\n"
        "#</COPYRIGHT>\n"
        "słowa\tsłowo:s1\tsubst:pl:nom:n:ncol\t\t\n"
        "słownika\tsłownik\tsubst:sg:gen:m3\t\t\n"
        "pisanie\tpisać\tger:sg:nom:n:imperf:aff\t\t\n"
        "niepisanie\tpisać\tger:sg:nom:n:imperf:neg\t\t\n"
        "bicie\tbić\tger:sg:nom:n:imperf:aff\t\t\n"
        "niebicie\tbić\tger:sg:nom:n:imperf:neg\t\t\n"
        "badany\tbadać\tppas:sg:nom:m1:imperf:aff\t\t\n"
        "niebadany\tbadać\tppas:sg:nom:m1:imperf:neg\t\t\n"
        "mamy\tmama\tsubst:pl:nom:f\t\t\n"
        "mamy\tmieć\tfin:pl:pri:imperf\t\t\n"
        "Dom\tdom\tsubst:sg:nom:m3\t\t\n",
        encoding="utf-8",
    )

    (downloads_dir / "lexical" / "polimorf").mkdir(parents=True)
    with gzip.open(
        downloads_dir / "lexical" / "polimorf" / "polimorf-20261115.tab.gz",
        "wt",
        encoding="utf-8",
    ) as gz:
        gz.write(
            "#<COPYRIGHT>\nNotice\n#</COPYRIGHT>\n"
            "słowa\tsłowo\tsubst:pl:nom:n:ncol\t\t\n"
            "ekstry\tekstra\tadj\t\t\n"
        )

    (downloads_dir / "lexical" / "nkjp1m").mkdir(parents=True)
    for split, tokens, lemmas, tags in (
        (
            "train",
            ["Dom", ",", "123", "słowa", "10-tą", "μm", "(c)maćka"],
            ["dom", ",", "123", "słowo", "10", "dom", "(c)maciek"],
            [
                "subst:sg:nom:m3",
                "interp",
                "dig",
                "subst:pl:nom:n:ncol",
                "adj:sg:acc:f:pos",
                "sym",
                "subst:sg:gen:m1",
            ],
        ),
        (
            "dev",
            ["chciałabym", "że", "że"],
            ["chcieć", "+ż", "że"],
            ["praet:sg:f:imperf", "part", "comp"],
        ),
        ("test", ["tylkoforma"], ["tylkolemat"], ["subst:sg:nom:f"]),
    ):
        (
            downloads_dir / "lexical" / "nkjp1m" / f"nkjp1m_{split}.jsonl"
        ).write_text(
            json.dumps({"tokens": tokens, "lemmas": lemmas, "tags": tags})
            + "\n",
            encoding="utf-8",
        )

    (downloads_dir / "lexical" / "polish_wfn").mkdir(parents=True)
    with zipfile.ZipFile(
        downloads_dir / "lexical" / "polish_wfn" / "polish-wfn-0.5.zip", "w"
    ) as archive:
        archive.writestr(
            "polish-wfn-0.5/polish-wfn.tsv",
            "0\tdom\tdom\t\t\n1\tdomek\tdomek\t\t0\n2\tmama\tmama\t\t0\n",
        )

    (sources_dir / "lexical" / "wiktionary_prefixes").mkdir(parents=True)
    (
        sources_dir / "lexical" / "wiktionary_prefixes" / "prefixes.tsv"
    ).write_text("prefix\tsources\texamples\narcy\ten\t-\n", encoding="utf-8")

    (sources_dir / "lexical" / "wiktionary_suffixes").mkdir(parents=True)
    (
        sources_dir / "lexical" / "wiktionary_suffixes" / "suffixes.tsv"
    ).write_text(
        "suffix\tsources\tkind\texamples\nyszcze\ten\tsuffix\t-\n",
        encoding="utf-8",
    )

    for source_id, names, storage in (
        ("wiktionary_suffixes", ["suffixes.tsv"], "git"),
        ("wiktionary_prefixes", ["prefixes.tsv"], "git"),
        ("polish_wfn", ["polish-wfn-0.5.zip"], "external"),
        ("morphynet", ["pol.derivational.v1.tsv"], "git"),
        ("unisegments_metamorphosis", ["pol-Metamorphosis.useg"], "git"),
        ("sgjp", ["sgjp-20261115.tab.gz"], "external"),
        ("polimorf", ["polimorf-20261115.tab.gz"], "external"),
        (
            "nkjp1m",
            [f"nkjp1m_{s}.jsonl.gz" for s in ("train", "dev", "test")],
            "external",
        ),
    ):
        directory = sources_dir / "lexical" / source_id
        write_manifest(directory, names, storage)

    return sources_dir, downloads_dir


@pytest.fixture
def unlisted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Export rows without the listed conditions.

    The tests of the writing mechanisms use rows which the user's lists
    would move aside.
    """
    monkeypatch.setattr(functions, "KAIKKI_LISTED_SOURCES", ())
    monkeypatch.setattr(uw_cleaner, "uw_listed", lambda _rows: None)
    monkeypatch.setattr(functions, "LISTED_CONDITIONS", {})
