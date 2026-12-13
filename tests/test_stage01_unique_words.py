"""Tests for Stage 01 unique-words dataset builder."""

import gzip
import json
from typing import TYPE_CHECKING

import yaml

from polmorfex.stages.stage01_unique_words import (
    Stage01Paths,
    build_stage01,
)

if TYPE_CHECKING:
    from pathlib import Path


def _create_fixture_sources(root: Path) -> Stage01Paths:
    sources_dir = root / "sources"
    downloads_dir = root / "downloads"
    output_dir = root / "out"

    (sources_dir / "morphynet").mkdir(parents=True)
    (sources_dir / "morphynet" / "pol.derivational.v1.tsv").write_text(
        "słowo\tsłownik\tN\tN\tnik\tsuffix\n",
        encoding="utf-8",
    )

    (sources_dir / "unisegments_metamorphosis").mkdir(parents=True)
    (
        sources_dir / "unisegments_metamorphosis" / "pol-Metamorphosis.useg"
    ).write_text(
        "chciałabym\tchcieć|by|być\tVERB|AUX|AUX\tchci + a\t{}\n",
        encoding="utf-8",
    )

    (downloads_dir / "sgjp").mkdir(parents=True)
    (downloads_dir / "sgjp" / "sgjp-20261115.tab").write_text(
        "#!DICT-ID test\n"
        "#<COPYRIGHT>\n"
        "Copyright notice line\n"
        "#</COPYRIGHT>\n"
        "słowa\tsłowo:s1\tsubst:pl:nom:n:ncol\t\t\n"
        "Dom\tdom\tsubst:sg:nom:m3\t\t\n",
        encoding="utf-8",
    )

    (downloads_dir / "polimorf").mkdir(parents=True)
    with gzip.open(
        downloads_dir / "polimorf" / "polimorf-20261115.tab.gz",
        "wt",
        encoding="utf-8",
    ) as gz:
        gz.write(
            "#<COPYRIGHT>\nNotice\n#</COPYRIGHT>\n"
            "słowa\tsłowo\tsubst:pl:nom:n:ncol\t\t\n"
            "ekstra\tekstra\tadj\t\t\n"
        )

    (downloads_dir / "nkjp1m").mkdir(parents=True)
    for split, tokens, lemmas in (
        ("train", ["Dom", ",", "123", "słowa"], ["dom", ",", "123", "słowo"]),
        ("dev", ["chciałabym"], ["chcieć"]),
        ("test", ["tylko_nkjp"], ["tylko_nkjp"]),
    ):
        (downloads_dir / "nkjp1m" / f"nkjp1m_{split}.jsonl").write_text(
            json.dumps({"tokens": tokens, "lemmas": lemmas}) + "\n",
            encoding="utf-8",
        )

    return Stage01Paths(
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=output_dir,
    )


def test_stage01_collects_unique_words_and_matches_parallel(
    tmp_path: Path,
) -> None:
    """Stage 01 merges all sources identically across worker counts."""
    paths_seq = _create_fixture_sources(tmp_path / "seq")
    res_seq = build_stage01(paths_seq, workers=1)

    paths_par = _create_fixture_sources(tmp_path / "par")
    res_par = build_stage01(paths_par, workers=4)

    assert res_seq.words_sha256 == res_par.words_sha256
    assert res_seq.total_unique_words == res_par.total_unique_words

    lines = res_seq.words_path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    assert header == [
        "word",
        "word_lower",
        "in_morphynet",
        "in_metamorphosis",
        "in_sgjp",
        "in_polimorf",
        "in_nkjp1m",
        "source_count",
    ]
    rows = {line.split("\t")[0]: line.split("\t") for line in lines[1:]}

    assert "," not in rows
    assert "123" not in rows
    assert "Copyright" not in rows
    assert rows["słowo"][2:] == ["1", "0", "1", "1", "1", "4"]
    assert rows["słownik"][2:] == ["1", "0", "0", "0", "0", "1"]
    assert rows["chciałabym"][2:] == ["0", "1", "0", "0", "1", "2"]
    assert rows["ekstra"][2:] == ["0", "0", "0", "1", "0", "1"]
    assert rows["tylko_nkjp"][2:] == ["0", "0", "0", "0", "1", "1"]
    assert "Dom" in rows
    assert "dom" in rows

    summary = yaml.safe_load(res_seq.summary_path.read_text(encoding="utf-8"))
    assert summary["stats"]["total_unique_words"] == len(rows)
    assert summary["stats"]["total_unique_lower"] == len(rows) - 1
