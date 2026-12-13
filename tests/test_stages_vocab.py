"""Tests for Stage 01 (base lemmas) and Stage 02 (unique words)."""

import gzip
import json
from typing import TYPE_CHECKING

import yaml

from polmorfex.stages.common import in_canary_sample
from polmorfex.stages.stage01_base_lemmas import build_stage01
from polmorfex.stages.stage02_unique_words import (
    Stage02Options,
    build_stage02,
)

if TYPE_CHECKING:
    from pathlib import Path


def _create_fixture_sources(root: Path) -> tuple[Path, Path]:
    sources_dir = root / "sources"
    downloads_dir = root / "downloads"

    (sources_dir / "morphynet").mkdir(parents=True)
    (sources_dir / "morphynet" / "pol.derivational.v1.tsv").write_text(
        "słowo\tsłownik\tN\tN\tnik\tsuffix\n"
        "Dom\tDomek\tN\tN\tek\tsuffix\n"
        "*kъrčь\t-anka\tN\tN\tka\tsuffix\n"
        "слово\t#tag\tN\tN\tg\tsuffix\n"
        "σκοπέω\t+że\tV\tN\tże\tsuffix\n",
        encoding="utf-8",
    )

    (sources_dir / "unisegments_metamorphosis").mkdir(parents=True)
    (
        sources_dir / "unisegments_metamorphosis" / "pol-Metamorphosis.useg"
    ).write_text(
        "chciałabym\tchcieć|by|być\tVERB|AUX|AUX\tchci + a\t{}\n"
        "słowem\tsłowo\tNOUN\tsłow + em\t{}\n",
        encoding="utf-8",
    )

    (downloads_dir / "sgjp").mkdir(parents=True)
    (downloads_dir / "sgjp" / "sgjp-20261115.tab").write_text(
        "#!DICT-ID test\n"
        "#<COPYRIGHT>\n"
        "Copyright notice line\n"
        "#</COPYRIGHT>\n"
        "słowa\tsłowo:s1\tsubst:pl:nom:n:ncol\t\t\n"
        "słownika\tsłownik\tsubst:sg:gen:m3\t\t\n"
        "mamy\tmama\tsubst:pl:nom:f\t\t\n"
        "mamy\tmieć\tfin:pl:pri:imperf\t\t\n"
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
            "ekstry\tekstra\tadj\t\t\n"
        )

    (downloads_dir / "nkjp1m").mkdir(parents=True)
    for split, tokens, lemmas in (
        (
            "train",
            ["Dom", ",", "123", "słowa", "10-tą", "μm", "(c)maćka"],
            ["dom", ",", "123", "słowo", "10", "dom", "(c)maciek"],
        ),
        ("dev", ["chciałabym", "że", "że"], ["chcieć", "+ż", "że"]),
        ("test", ["tylko_forma"], ["tylko_lemat"]),
    ):
        (downloads_dir / "nkjp1m" / f"nkjp1m_{split}.jsonl").write_text(
            json.dumps({"tokens": tokens, "lemmas": lemmas}) + "\n",
            encoding="utf-8",
        )

    return sources_dir, downloads_dir


def test_stage01_collects_only_base_lemmas_and_matches_parallel(
    tmp_path: Path,
) -> None:
    """Stage 01 collects only base lemmas and matches across workers."""
    sources_dir, downloads_dir = _create_fixture_sources(tmp_path / "data")
    res_seq = build_stage01(
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=tmp_path / "out_seq",
        sample_modulus=10,
        workers=1,
    )
    res_par = build_stage01(
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=tmp_path / "out_par",
        sample_modulus=10,
        workers=4,
    )

    assert res_seq.data_sha256 == res_par.data_sha256
    assert res_seq.sample_sha256 == res_par.sample_sha256

    lines = res_seq.data_path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == [
        "lemma",
        "in_morphynet",
        "in_metamorphosis",
        "in_sgjp",
        "in_polimorf",
        "in_nkjp1m",
        "source_count",
    ]
    rows = {line.split("\t")[0]: line.split("\t") for line in lines[1:]}

    # Inflected forms and filtered non-Polish entries must be absent.
    for excluded in (
        "słowa",
        "słowem",
        "chciałabym",
        "Dom",
        "Domek",
        "ekstry",
        "tylko_forma",
        ",",
        "123",
        "*kъrčь",
        "-anka",
        "слово",
        "#tag",
        "σκοπέω",
        "+że",
    ):
        assert excluded not in rows

    # Removed entries must be recorded per rule.
    expected_cyr = {"*kъrčь", "слово"}
    expected_non_latin = {"*kъrčь", "слово", "σκοπέω"}
    expected_punct = {"*kъrčь", "-anka", "#tag", "(c)maciek"}
    expected_sym = {"+że", "+ż"}
    all_expected = (
        expected_cyr | expected_non_latin | expected_punct | expected_sym
    )
    assert res_seq.total_removed == len(all_expected)
    assert res_seq.removed_by_rule == {
        "contains_cyrillic": len(expected_cyr),
        "contains_non_latin_letter": len(expected_non_latin),
        "starts_with_punctuation": len(expected_punct),
        "starts_with_symbol": len(expected_sym),
    }
    for rule_name, expected in (
        ("contains_cyrillic", expected_cyr),
        ("contains_non_latin_letter", expected_non_latin),
        ("starts_with_punctuation", expected_punct),
        ("starts_with_symbol", expected_sym),
    ):
        removed_lines = (
            (tmp_path / "out_seq" / "removed" / f"{rule_name}.tsv")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        assert {line.split("\t")[0] for line in removed_lines[1:]} == expected

    # Base lemmas MUST be lowercase with merged source flags.
    assert rows["słowo"][1:] == ["1", "1", "1", "1", "1", "5"]
    assert rows["słownik"][1:] == ["1", "0", "1", "0", "0", "2"]
    assert rows["chcieć"][1:] == ["0", "1", "0", "0", "1", "2"]
    assert rows["dom"][1:] == ["1", "0", "1", "0", "1", "3"]
    assert rows["domek"][1:] == ["1", "0", "0", "0", "0", "1"]
    assert rows["ekstra"][1:] == ["0", "0", "0", "1", "0", "1"]
    assert rows["tylko_lemat"][1:] == ["0", "0", "0", "0", "1", "1"]
    assert res_seq.case_variants_merged == 1

    # Sample uses stable 2-column format (lemma, sources).
    sample_lines = res_seq.sample_path.read_text(encoding="utf-8").splitlines()
    assert sample_lines[0] == "lemma\tsources"
    sample_rows = dict(line.split("\t") for line in sample_lines[1:])
    for lemma in rows:
        if in_canary_sample(lemma, 10):
            assert lemma in sample_rows
        else:
            assert lemma not in sample_rows

    summary = yaml.safe_load(res_seq.summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "01_base_lemmas"
    assert summary["stats"]["total_unique"] == len(rows)


def test_canary_sample_is_case_and_context_invariant() -> None:
    """Canary membership depends only on lowercased word and modulus."""
    modulus = 100
    assert in_canary_sample("Polska", modulus) == in_canary_sample(
        "polska",
        modulus,
    )
    assert in_canary_sample("ABBA", modulus) == in_canary_sample(
        "abba",
        modulus,
    )


def test_stage02_derives_from_stage01_and_applies_same_filters(
    tmp_path: Path,
) -> None:
    """Stage 02 builds on Stage 01 lemmas and enforces same filters."""
    sources_dir, downloads_dir = _create_fixture_sources(tmp_path / "data")
    stage01_dir = tmp_path / "stage01"
    build_stage01(
        sources_dir=sources_dir,
        downloads_dir=downloads_dir,
        output_dir=stage01_dir,
        sample_modulus=10,
        workers=1,
    )

    res_seq = build_stage02(
        Stage02Options(
            stage01_dir=stage01_dir,
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out_seq",
            sample_modulus=10,
        ),
        workers=1,
    )
    res_par = build_stage02(
        Stage02Options(
            stage01_dir=stage01_dir,
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out_par",
            sample_modulus=10,
        ),
        workers=4,
    )

    assert res_seq.data_sha256 == res_par.data_sha256
    assert res_seq.sample_sha256 == res_par.sample_sha256

    lines = res_seq.data_path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == [
        "word",
        "lemmas",
        "deriv_parents",
        "in_morphynet",
        "in_metamorphosis",
        "in_sgjp",
        "in_polimorf",
        "in_nkjp1m",
        "source_count",
    ]
    rows = {line.split("\t")[0]: line.split("\t") for line in lines[1:]}

    assert rows["słowo"][1:] == ["słowo", "", "1", "1", "1", "1", "1", "5"]
    assert rows["słowa"][1:] == ["słowo", "", "0", "0", "1", "1", "1", "3"]
    assert rows["słownik"][1:] == [
        "słownik",
        "słowo",
        "1",
        "0",
        "1",
        "0",
        "0",
        "2",
    ]
    assert rows["słownika"][1:] == [
        "słownik",
        "słowo",
        "0",
        "0",
        "1",
        "0",
        "0",
        "1",
    ]
    assert rows["mamy"][1:3] == ["mama,mieć", ""]
    assert rows["chciałabym"][1:] == [
        "by,być,chcieć",
        "",
        "0",
        "1",
        "0",
        "0",
        "1",
        "2",
    ]
    assert "Dom" not in rows
    assert rows["dom"][1:] == ["dom", "", "1", "0", "1", "0", "1", "3"]
    assert rows["domek"][1:3] == ["domek", "dom"]
    assert rows["tylko_forma"][1:3] == ["tylko_lemat", ""]
    assert rows["tylko_lemat"][1:3] == ["tylko_lemat", ""]
    # "że" appeared under both rejected "+ż" and accepted "że".
    assert rows["że"][1:3] == ["że", ""]

    # Every word in Stage 02 has at least one base lemma.
    assert all(cols[1] for cols in rows.values())

    sample_lines = res_seq.sample_path.read_text(encoding="utf-8").splitlines()
    assert sample_lines[0] == "word\tlemmas\tderiv_parents\tsources"

    # Filtered forms and orphan forms (lemma outside Stage 01) vanish.
    for excluded in ("*kъrčь", "-anka", "μm", "10-tą", "(c)maćka", "+ż"):
        assert excluded not in rows

    assert res_seq.removed_by_rule["contains_non_latin_letter"] == 1
    assert res_seq.removed_by_rule["lemma_not_in_stage01"] == len(
        {"10-tą", "(c)maćka"}
    )

    summary = yaml.safe_load(res_seq.summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "02_unique_words"
    assert summary["upstream_stage"]["stage"] == "01_base_lemmas"
    assert summary["stats"]["total_unique"] == len(rows)
    assert summary["stats"]["words_with_lemmas"] == len(rows)
    expected_multi_lemma = {"mamy", "chciałabym"}
    expected_with_deriv = {"słownik", "słownika", "domek"}
    assert summary["stats"]["words_with_multiple_lemmas"] >= len(
        expected_multi_lemma
    )
    assert summary["stats"]["words_with_deriv_parents"] >= len(
        expected_with_deriv
    )
