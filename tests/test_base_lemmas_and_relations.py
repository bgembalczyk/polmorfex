"""Tests for Stage 01 (base lemmas) and Stage 02 (unique words)."""

import gzip
import json
import zipfile
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.base_lemmas import (
    BaseLemmasOptions,
    collect_base_lemmas,
)
from polmorfex.pipeline.relation_partition import (
    DerivMeta,
    is_abbreviation_only,
    partition_word_relations,
)
from polmorfex.pipeline.word_relations import (
    WordRelationsOptions,
    build_word_relations,
)
from polmorfex.pipeline.words import WordsOptions, collect_words
from polmorfex.readers import InflectionMeta
from tests.test_helpers import parse_tab_annotated, stage_fixture

if TYPE_CHECKING:
    from pathlib import Path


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
        '{"annot_name": "fixture", "segmentation": '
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
        "bicie\tbić\tger:sg:nom:n:imperf:aff\t\t\n"
        "badany\tbadać\tppas:sg:nom:m1:imperf:aff\t\t\n"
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
    for split, tokens, lemmas in (
        (
            "train",
            ["Dom", ",", "123", "słowa", "10-tą", "μm", "(c)maćka"],
            ["dom", ",", "123", "słowo", "10", "dom", "(c)maciek"],
        ),
        ("dev", ["chciałabym", "że", "że"], ["chcieć", "+ż", "że"]),
        ("test", ["tylkoforma"], ["tylkolemat"]),
    ):
        (
            downloads_dir / "lexical" / "nkjp1m" / f"nkjp1m_{split}.jsonl"
        ).write_text(
            json.dumps({"tokens": tokens, "lemmas": lemmas}) + "\n",
            encoding="utf-8",
        )

    (downloads_dir / "lexical" / "korba").mkdir(parents=True)
    with zipfile.ZipFile(
        downloads_dir / "lexical" / "korba" / "korba_xml.zip", "w"
    ) as archive:
        archive.writestr(
            "TEI/TEI_korba1/Doc1/ann_morphosyntax.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<teiCorpus xmlns="http://www.tei-c.org/ns/1.0">'
            "<TEI><text><body><p><s>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>słowa</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>słowo</string></f>'
            '<f name="ctag"><symbol value="subst"/></f>'
            '<f name="msd"><symbol xml:id="m1" value="pl:nom:n:ncol"/></f>'
            "</fs></f>"
            '<f name="disamb"><fs type="tool_report">'
            '<f name="choice" fVal="#m1"/>'
            "</fs></f>"
            "</fs></seg>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>bydź</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>być</string></f>'
            '<f name="ctag"><symbol value="inf"/></f>'
            '<f name="msd"><symbol xml:id="m2" value="imperf"/></f>'
            "</fs></f>"
            '<f name="disamb"><fs type="tool_report">'
            '<f name="choice" fVal="#m2"/>'
            "</fs></f>"
            "</fs></seg>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>pominięte</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>pominąć</string></f>'
            '<f name="ctag"><symbol value="ppas"/></f>'
            '<f name="msd"><symbol xml:id="m3" value="sg:nom:n"/></f>'
            "</fs></f>"
            "</fs></seg>"
            "</s></p></body></text></TEI></teiCorpus>",
        )
        archive.writestr(
            "TEI/TEI_korba2/Doc2/ann_morphosyntax.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<teiCorpus xmlns="http://www.tei-c.org/ns/1.0">'
            "<TEI><text><body><p><s>"
            '<seg><fs type="morph">'
            '<f name="orth"><string>azali</string></f>'
            '<f name="interps"><fs type="lex">'
            '<f name="base"><string>azali</string></f>'
            '<f name="ctag"><symbol value="part"/></f>'
            '<f name="msd"><symbol xml:id="m4" value=""/></f>'
            "</fs></f>"
            '<f name="disamb"><fs type="tool_report">'
            '<f name="choice" fVal="#m4"/>'
            "</fs></f>"
            "</fs></seg>"
            "</s></p></body></text></TEI></teiCorpus>",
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
        ("korba", ["korba_xml.zip"], "external"),
    ):
        directory = sources_dir / "lexical" / source_id
        write_manifest(directory, names, storage)

    return sources_dir, downloads_dir


def write_manifest(directory: Path, names: list[str], storage: str) -> None:
    """Write a ``SOURCE.yaml`` that declares ``names``."""
    directory.mkdir(parents=True, exist_ok=True)
    files = [
        {
            "path": name,
            "storage": storage,
            "url": f"https://example.test/{name}",
            "sha256": "0" * 64,
        }
        for name in names
    ]
    manifest = {
        "id": directory.name,
        "name": directory.name,
        "license": {
            "spdx": "CC-BY-NC-SA-3.0"
            if directory.name == "polish_wfn"
            else "CC-BY-4.0"
        },
        "files": files,
    }
    (directory / "SOURCE.yaml").write_text(
        dump_yaml(manifest), encoding="utf-8"
    )


def test_stage03a_collects_only_base_lemmas_of_the_word_list(
    tmp_path: Path,
) -> None:
    """Stage 01 collects only base lemmas and matches across workers."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    results = []
    for name, workers in (("seq", 1), ("par", 4)):
        words = collect_words(
            WordsOptions(
                parsed_sources_dir=stage_fixture(
                    sources_dir, downloads_dir, tmp_path
                ),
                sources_dir=sources_dir,
                downloads_dir=downloads_dir,
                output_dir=tmp_path / f"words_{name}",
                sample_modulus=10,
                workers=workers,
            )
        )
        lemmas = collect_base_lemmas(
            BaseLemmasOptions(
                words_dir=tmp_path / f"words_{name}",
                sources_dir=sources_dir,
                output_dir=tmp_path / f"out_{name}",
                sample_modulus=10,
            )
        )
        results.append((words, lemmas))
    (words_seq, res_seq), (words_par, res_par) = results

    for seq, par in (
        (words_seq.data_path, words_par.data_path),
        (words_seq.sample_path, words_par.sample_path),
        (res_seq.data_path, res_par.data_path),
        (res_seq.sample_path, res_par.sample_path),
    ):
        assert seq.read_bytes() == par.read_bytes()

    lines = res_seq.data_path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == [
        "lemma",
        "in_morphynet",
        "in_metamorphosis",
        "in_sgjp",
        "in_polimorf",
        "in_nkjp1m",
        "in_korba",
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
        "tylkoforma",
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
    expected_non_latin = {"*kъrčь", "слово", "σκοπέω", "μm"}
    expected_punct = {"*kъrčь", "-anka", "#tag", "(c)maciek", "(c)maćka"}
    expected_sym = {"+że", "+ż"}
    all_expected = (
        expected_cyr | expected_non_latin | expected_punct | expected_sym
    )
    assert words_seq.total_removed == len(all_expected)
    for rule_name, expected in (
        ("contains_cyrillic", expected_cyr),
        ("contains_non_latin_letter", expected_non_latin),
        ("starts_with_punctuation", expected_punct),
        ("starts_with_symbol", expected_sym),
    ):
        removed_lines = (
            (tmp_path / "words_seq" / "removed" / f"{rule_name}.tsv")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        assert {line.split("\t")[0] for line in removed_lines[1:]} == expected

    # Base lemmas MUST be lowercase with merged source flags.
    assert rows["słowo"][1:] == ["1", "1", "1", "1", "1", "1", "6"]
    assert rows["słownik"][1:] == ["1", "0", "1", "0", "0", "0", "2"]
    assert rows["chcieć"][1:] == ["0", "1", "0", "0", "1", "0", "2"]
    assert rows["dom"][1:] == ["1", "0", "1", "0", "1", "0", "3"]
    assert rows["domek"][1:] == ["1", "0", "0", "0", "0", "0", "1"]
    assert rows["ekstra"][1:] == ["0", "0", "0", "1", "0", "0", "1"]
    assert rows["tylkolemat"][1:] == ["0", "0", "0", "0", "1", "0", "1"]
    assert rows["azali"][1:] == ["0", "0", "0", "0", "0", "1", "1"]
    assert "pominąć" not in rows

    # Sample uses stable 2-column format (lemma, sources).
    sample_lines = res_seq.sample_path.read_text(encoding="utf-8").splitlines()
    assert sample_lines[0] == "lemma\tsources"
    sample_rows = dict(line.split("\t") for line in sample_lines[1:])
    assert sample_rows.keys() == rows.keys()

    summary = load_yaml(res_seq.summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "03a_base_lemmas"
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


def read_single_table(path: Path) -> dict[str, list[str]]:
    """Read a table keyed by its first column."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        cols[0]: cols[1:] for cols in (line.split("\t") for line in lines[1:])
    }


def read_pair_table(path: Path) -> dict[tuple[str, str], list[str]]:
    """Read a table keyed by its first two columns."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        (cols[0], cols[1]): cols[2:]
        for cols in (line.split("\t") for line in lines[1:])
    }


def assert_deferred_rows(
    morph_rows: dict[tuple[str, str], list[str]],
    pos_rows: dict[tuple[str, str], list[str]],
    deriv_rows: dict[tuple[str, str], list[str]],
    ambig_rows: dict[tuple[str, str], list[str]],
) -> None:
    """Assert the rows of the deferred and ambiguous tables."""
    assert ("dołeczek", "dołek") not in deriv_rows
    assert ("bednarski", "bednarz") not in deriv_rows
    assert ambig_rows[("bicie", "bić")] == [
        "cie",
        "suffix",
        "V",
        "N",
        "sgjp",
        "morphynet",
    ]
    assert ambig_rows[("badany", "badać")] == [
        "any",
        "suffix",
        "V",
        "N",
        "sgjp",
        "morphynet",
    ]
    assert morph_rows[("dołeczek", "dołek")] == [
        "derivations",
        "eczek,ek",
        "suffix",
        "N",
        "N",
        "",
        "morphynet",
    ]
    assert pos_rows[("bednarski", "bednarz")] == [
        "derivations",
        "ski",
        "suffix",
        "N",
        "J,N",
        "",
        "morphynet",
    ]


def assert_stage02_summary(
    summary_path: Path,
    counts: dict[str, int],
) -> None:
    """Assert the counts in the Stage 02 summary."""
    summary = load_yaml(summary_path.read_text(encoding="utf-8"))
    assert summary["stage"] == "02_word_relations"
    assert summary["upstream_stage"]["stage"] == "01_words"
    assert summary["tables"]["inflections"]["rows"] == counts["infl"]
    assert (
        summary["tables"]["proper_name_inflections"]["rows"]
        == counts["proper_active"]
    )
    assert summary["tables"]["identity_forms"]["rows"] == counts["ident"]
    assert (
        summary["tables"]["identity_forms"]["isolated_without_other_relations"]
        == 1
    )
    assert summary["tables"]["identity_forms"]["also_in_relations"] == 1
    assert summary["tables"]["derivations"]["rows"] == counts["deriv"]
    assert summary["tables"]["ambiguous"]["rows"] == counts["ambig"]
    deferred_rules = summary["deferred"]["rules"]
    assert deferred_rules[0]["deferred_count"] == counts["proper"]
    assert deferred_rules[1]["deferred_count"] == counts["archaic"]
    assert deferred_rules[2]["deferred_count"] == counts["dialect"]
    assert deferred_rules[3]["deferred_count"] == counts["rare"]
    assert deferred_rules[4]["deferred_count"] == counts["polimorf"]
    linguistic_rules = summary["linguistic"]["rules"]
    assert linguistic_rules[0]["rows"] == counts["morph"]
    assert linguistic_rules[1]["rows"] == counts["pos"]
    assert linguistic_rules[2]["rows"] == counts["multi"]
    assert linguistic_rules[2]["unique_words"] == counts["multi_words"]


def test_stage02_splits_inflections_derivations_and_ambiguous(
    tmp_path: Path,
) -> None:
    """Stage 02 splits pairs into disjoint relation tables."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stage01_dir = tmp_path / "stage01"
    collect_words(
        WordsOptions(
            parsed_sources_dir=stage_fixture(
                sources_dir, downloads_dir, tmp_path
            ),
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=stage01_dir,
            workers=1,
        )
    )

    res_seq = build_word_relations(
        WordRelationsOptions(
            parsed_sources_dir=stage_fixture(
                sources_dir, downloads_dir, tmp_path
            ),
            words_dir=stage01_dir,
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out_seq",
            inflection_sample_modulus=5,
            identity_sample_modulus=1,
            multi_lemma_sample_modulus=1,
            derivation_sample_modulus=2,
            ambiguous_sample_modulus=1,
            workers=1,
        )
    )
    res_par = build_word_relations(
        WordRelationsOptions(
            parsed_sources_dir=stage_fixture(
                sources_dir, downloads_dir, tmp_path
            ),
            words_dir=stage01_dir,
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            output_dir=tmp_path / "out_par",
            inflection_sample_modulus=5,
            identity_sample_modulus=1,
            multi_lemma_sample_modulus=1,
            derivation_sample_modulus=2,
            ambiguous_sample_modulus=1,
            workers=4,
        )
    )

    assert res_seq.inflections.sha256 == res_par.inflections.sha256
    assert (
        res_seq.proper_name_inflections.sha256
        == res_par.proper_name_inflections.sha256
    )
    assert res_seq.identity_forms.sha256 == res_par.identity_forms.sha256
    assert res_seq.derivations.sha256 == res_par.derivations.sha256
    assert res_seq.ambiguous.sha256 == res_par.ambiguous.sha256
    assert (
        res_seq.deferred_proper_names.sha256
        == res_par.deferred_proper_names.sha256
    )
    assert (
        res_seq.linguistic_multi_lemma.sha256
        == res_par.linguistic_multi_lemma.sha256
    )

    infl_rows = read_pair_table(res_seq.inflections.path)
    ident_rows = read_single_table(res_seq.identity_forms.path)
    proper_rows = read_pair_table(res_seq.deferred_proper_names.path)
    multi_rows = read_pair_table(res_seq.linguistic_multi_lemma.path)
    deriv_rows = read_pair_table(res_seq.derivations.path)
    ambig_rows = read_pair_table(res_seq.ambiguous.path)
    morph_rows = read_pair_table(res_seq.linguistic_morphemes.path)
    pos_rows = read_pair_table(res_seq.linguistic_pos.path)

    # Tables are disjoint; inflections are 1-to-1 and word != lemma.
    assert set(infl_rows).isdisjoint(deriv_rows)
    assert set(infl_rows).isdisjoint(ambig_rows)
    assert set(infl_rows).isdisjoint(multi_rows)
    assert set(deriv_rows).isdisjoint(ambig_rows)
    assert all(word != lemma for word, lemma in infl_rows)
    assert len({word for word, _ in infl_rows}) == len(infl_rows)

    # Unambiguous inflections, identity forms, and deferred multi-lemma.
    assert infl_rows[("słowa", "słowo")] == [
        "0",
        "1",
        "1",
        "1",
        "1",
        "4",
        "1",
        "subst:pl:nom:n:ncol",
    ]
    assert infl_rows[("słownika", "słownik")] == [
        "0",
        "1",
        "0",
        "0",
        "0",
        "1",
        "0",
        "subst:sg:gen:m3",
    ]
    archaic_rows = read_pair_table(res_seq.deferred_archaic.path)
    assert set(archaic_rows) == {("bydź", "być"), ("azali", "azali")}
    assert ("bydź", "być") not in infl_rows
    assert "azali" not in ident_rows
    for multi_pair in (
        ("mamy", "mama"),
        ("mamy", "mieć"),
        ("chciałabym", "chcieć"),
        ("chciałabym", "by"),
        ("chciałabym", "być"),
    ):
        assert multi_pair in multi_rows
        assert multi_pair not in infl_rows
    for absent in (
        ("że", "że"),
        ("dom", "dom"),
        ("że", "+ż"),
        ("μm", "dom"),
        ("10-tą", "10"),
    ):
        assert absent not in infl_rows
    assert ident_rows == {
        "dom": ["0", "1", "0", "1", "0", "2", "N", "1", "subst:sg:nom:m3"],
        "że": ["0", "0", "0", "1", "0", "1", "", "1", "-"],
    }

    # Pure derivations and ambiguous pairs.
    assert deriv_rows[("słownik", "słowo")] == [
        "nik",
        "suffix",
        "N",
        "N",
        "morphynet",
    ]
    assert deriv_rows[("domek", "dom")] == [
        "ek",
        "suffix",
        "N",
        "N",
        "morphynet,polish_wfn",
    ]
    assert ambig_rows[("pisanie", "pisać")] == [
        "nie",
        "suffix",
        "V",
        "N",
        "sgjp",
        "morphynet",
    ]

    # Conflicting-morpheme and conflicting-POS pairs go to linguistic/.
    assert_deferred_rows(morph_rows, pos_rows, deriv_rows, ambig_rows)
    assert res_seq.linguistic_morphemes.rows == len(morph_rows)
    assert res_seq.linguistic_pos.rows == len(pos_rows)

    assert in_canary_sample("Słowa", 10) == in_canary_sample("słowa", 10)
    assert res_seq.removed_by_rule["contains_non_latin_letter"] == 1
    assert res_seq.removed_by_rule["lemma_not_in_stage01"] >= 1

    assert_stage02_summary(
        res_seq.summary_path,
        {
            "infl": len(infl_rows),
            "proper_active": res_seq.proper_name_inflections.rows,
            "ident": len(ident_rows),
            "deriv": len(deriv_rows),
            "ambig": len(ambig_rows),
            "morph": len(morph_rows),
            "pos": len(pos_rows),
            "proper": len(proper_rows),
            "archaic": res_seq.deferred_archaic.rows,
            "dialect": res_seq.deferred_dialect.rows,
            "rare": res_seq.deferred_rare.rows,
            "polimorf": res_seq.deferred_polimorf_conflicts.rows,
            "multi": len(multi_rows),
            "multi_words": len({word for word, _ in multi_rows}),
        },
    )


def snapshot(directory: Path) -> dict[str, bytes]:
    """Map every file under ``directory`` to its bytes."""
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def test_interrupted_build_keeps_previous_generation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed rerun leaves the previous complete output untouched."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")

    def run_both() -> None:
        collect_words(
            WordsOptions(
                parsed_sources_dir=stage_fixture(
                    sources_dir, downloads_dir, tmp_path
                ),
                sources_dir=sources_dir,
                downloads_dir=downloads_dir,
                output_dir=tmp_path / "s1",
                workers=1,
            )
        )
        build_word_relations(
            WordRelationsOptions(
                parsed_sources_dir=stage_fixture(
                    sources_dir, downloads_dir, tmp_path
                ),
                words_dir=tmp_path / "s1",
                sources_dir=sources_dir,
                downloads_dir=downloads_dir,
                output_dir=tmp_path / "s2",
                workers=1,
            )
        )

    def interrupt(*_: object) -> None:
        raise KeyboardInterrupt

    run_both()
    previous = snapshot(tmp_path / "s2")
    with monkeypatch.context() as patch:
        patch.setattr(
            "polmorfex.pipeline.relation_tables.functions.write_ambiguous_table",
            interrupt,
        )
        with pytest.raises(KeyboardInterrupt):
            run_both()
    assert snapshot(tmp_path / "s2") == previous
    assert not list(tmp_path.glob(".polmorfex-*"))

    previous = snapshot(tmp_path / "s1")
    monkeypatch.setattr(
        "polmorfex.pipeline.words.functions.write_table", interrupt
    )
    with pytest.raises(KeyboardInterrupt):
        run_both()
    assert snapshot(tmp_path / "s1") == previous
    assert not list(tmp_path.glob(".polmorfex-*"))


def test_partition_relations_cautiously_resolves_morpheme_conflicts() -> None:
    """Resolve safe morpheme conflicts and keep multi-clean ties."""
    raw_deriv = {
        ("bacówka", "baca"): (
            1,
            {
                DerivMeta("owy", "suffix", "N", "N"),
                DerivMeta("ówka", "suffix", "N", "N"),
            },
        ),
        ("odebrać", "brać"): (
            1,
            {
                DerivMeta("od", "prefix", "V", "V"),
                DerivMeta("ode", "prefix", "V", "V"),
            },
        ),
        ("drewniany", "drewno"): (
            1,
            {
                DerivMeta("any", "suffix", "N", "J"),
                DerivMeta("ny", "suffix", "N", "J"),
            },
        ),
        ("odesłać", "słać"): (
            1,
            {
                DerivMeta("od", "prefix", "V", "V"),
                DerivMeta("ode", "prefix", "U", "V"),
                DerivMeta("ode", "prefix", "V", "V"),
            },
        ),
        ("biernik", "bierny"): (
            1,
            {
                DerivMeta("ik", "suffix", "J", "N"),
                DerivMeta("nik", "suffix", "J", "N"),
            },
        ),
        ("bigamiczny", "bigamia"): (
            1,
            {
                DerivMeta("iczny", "suffix", "N", "J"),
                DerivMeta("ny", "suffix", "N", "J"),
            },
        ),
        ("przyznanie", "przyznać"): (
            1,
            {
                DerivMeta("anie", "suffix", "V", "N"),
                DerivMeta("enie", "suffix", "V", "N"),
            },
        ),
        ("stały", "stać"): (
            1,
            {
                DerivMeta("ały", "suffix", "V", "J"),
                DerivMeta("ły", "suffix", "V", "J"),
            },
        ),
        ("pudełko", "pudło"): (
            1,
            {
                DerivMeta("dełko", "suffix", "N", "N"),
                DerivMeta("ko", "suffix", "N", "N"),
            },
        ),
        ("teczka", "teka"): (
            1,
            {
                DerivMeta("eczka", "suffix", "N", "N"),
                DerivMeta("ka", "suffix", "N", "N"),
            },
        ),
        ("chomiczy", "chomik"): (
            1,
            {
                DerivMeta("czy", "suffix", "N", "J"),
                DerivMeta("y", "suffix", "N", "J"),
            },
        ),
        ("czyściciel", "czyścić"): (
            1,
            {
                DerivMeta("ciel", "suffix", "V", "N"),
                DerivMeta("el", "suffix", "V", "N"),
            },
        ),
        ("mycie", "myć"): (
            1,
            {
                DerivMeta("cie", "suffix", "U", "N"),
                DerivMeta("ie", "suffix", "U", "N"),
            },
        ),
    }

    part = partition_word_relations({}, raw_deriv)

    assert part.derivations[("bacówka", "baca")][1] == {
        DerivMeta("ówka", "suffix", "N", "N")
    }
    assert part.derivations[("odebrać", "brać")][1] == {
        DerivMeta("ode", "prefix", "V", "V")
    }
    assert part.derivations[("drewniany", "drewno")][1] == {
        DerivMeta("any", "suffix", "N", "J")
    }
    assert part.derivations[("czyściciel", "czyścić")][1] == {
        DerivMeta("ciel", "suffix", "V", "N")
    }
    assert part.derivations[("biernik", "bierny")][1] == {
        DerivMeta("ik", "suffix", "J", "N")
    }
    assert part.derivations[("bigamiczny", "bigamia")][1] == {
        DerivMeta("iczny", "suffix", "N", "J")
    }
    assert part.derivations[("przyznanie", "przyznać")][1] == {
        DerivMeta("anie", "suffix", "V", "N")
    }
    assert part.derivations[("odesłać", "słać")][1] == {
        DerivMeta("ode", "prefix", "V", "V")
    }
    assert part.deferred_pos == []
    assert sorted(row.pair for row in part.deferred_morph) == [
        ("chomiczy", "chomik"),
        ("mycie", "myć"),
        ("pudełko", "pudło"),
        ("stały", "stać"),
        ("teczka", "teka"),
    ]


def test_partition_relations_defers_proper_names_and_drops_conflicts() -> None:
    """Defer proper names and drop NKJP/PoliMorf multi-lemma noise."""
    sgjp = int(SourceFlag.SGJP)
    polimorf = int(SourceFlag.POLIMORF)
    nkjp = int(SourceFlag.NKJP1M)
    common = int(InflectionMeta.HAS_NON_BREV | InflectionMeta.HAS_COMMON)
    proper = int(InflectionMeta.HAS_NON_BREV | InflectionMeta.HAS_PROPER)

    clean_infl = {
        ("ablewskich", "ablewska"): sgjp | polimorf,
        ("ablewskich", "ablewski"): sgjp | polimorf,
        ("krakowa", "kraków"): sgjp | polimorf,
        ("kota", "kot"): sgjp | polimorf,
        ("kota", "kot_nazwisko"): sgjp,
        ("acha", "achać"): sgjp | polimorf,
        ("acha", "aha"): nkjp,
        ("acetylowi", "acetyl"): sgjp | polimorf,
        ("acetylowi", "acetylowy"): polimorf,
        ("mamy", "mama"): sgjp | polimorf,
        ("mamy", "mieć"): sgjp | polimorf,
    }
    infl_meta = {
        ("ablewskich", "ablewska"): proper,
        ("ablewskich", "ablewski"): proper,
        ("krakowa", "kraków"): proper,
        ("kota", "kot"): common,
        ("kota", "kot_nazwisko"): proper,
        ("acha", "achać"): common,
        ("acha", "aha"): int(InflectionMeta.HAS_NON_BREV),
        ("acetylowi", "acetyl"): common,
        ("acetylowi", "acetylowy"): common,
        ("mamy", "mama"): common,
        ("mamy", "mieć"): common,
    }

    part = partition_word_relations(clean_infl, {}, infl_meta)

    assert set(part.proper_name_inflections) == {("krakowa", "kraków")}
    assert set(part.deferred_proper_name_infl) == {
        ("ablewskich", "ablewska"),
        ("ablewskich", "ablewski"),
        ("kota", "kot_nazwisko"),
    }
    assert set(part.removed_nkjp_conflicts) == {("acha", "aha")}
    assert set(part.deferred_polimorf_conflicts) == {
        ("acetylowi", "acetylowy")
    }
    assert set(part.inflections) == {
        ("kota", "kot"),
        ("acha", "achać"),
        ("acetylowi", "acetyl"),
    }
    assert set(part.deferred_multi_lemma_infl) == {
        ("mamy", "mama"),
        ("mamy", "mieć"),
    }
    assert is_abbreviation_only(int(InflectionMeta.HAS_BREV))
    assert not is_abbreviation_only(
        int(InflectionMeta.HAS_BREV | InflectionMeta.HAS_NON_BREV)
    )


def test_partition_relations_resolves_participle_gerund_chains() -> None:
    """Resolve verified verb -> participle/gerund -> form chains."""
    sgjp = int(SourceFlag.SGJP)
    base_pg = int(
        InflectionMeta.HAS_NON_BREV
        | InflectionMeta.HAS_COMMON
        | InflectionMeta.HAS_PARTICIPLE_GERUND
        | InflectionMeta.HAS_BASE_PARTICIPLE_GERUND
    )
    pg_only = int(
        InflectionMeta.HAS_NON_BREV
        | InflectionMeta.HAS_COMMON
        | InflectionMeta.HAS_PARTICIPLE_GERUND
    )
    nominal = int(
        InflectionMeta.HAS_NON_BREV
        | InflectionMeta.HAS_COMMON
        | InflectionMeta.HAS_NON_PARTICIPLE_GERUND
        | InflectionMeta.HAS_NOMINAL_MODIFIER
    )

    clean_infl = {
        # Valid 2-step chain: absorbować -> absorbujący -> absorbująca
        ("absorbujący", "absorbować"): sgjp,
        ("absorbująca", "absorbować"): sgjp,
        ("absorbująca", "absorbujący"): sgjp,
        # Valid 3->1 chain via inflections + ambiguous
        ("dudnienie", "dudnieć"): sgjp,
        ("dudnienie", "dudnić"): sgjp,
        ("dudnienia", "dudnienie"): sgjp,
        ("dudnienia", "dudnieć"): sgjp,
        ("dudnienia", "dudnić"): sgjp,
        # Oblique gerund homograph (bania -> bać is NOT base nom.sg)
        ("bania", "bać"): sgjp,
        ("baniach", "bania"): sgjp,
        ("baniach", "bać"): sgjp,
        # True homograph without intermediate link (czekan != czekać)
        ("czekana", "czekan"): sgjp,
        ("czekana", "czekać"): sgjp,
        # 3-lemma with two non-shortcut lemmas remains deferred
        ("ankietowany", "ankietować"): sgjp,
        ("ankietowane", "ankietowana"): sgjp,
        ("ankietowane", "ankietowany"): sgjp,
        ("ankietowane", "ankietować"): sgjp,
        # Deferred intermediate link must NOT be used
        ("badany", "badać"): sgjp,
        ("badana", "badany"): sgjp,
        ("badana", "badać"): sgjp,
    }
    raw_deriv = {
        ("dudnienie", "dudnić"): (
            int(SourceFlag.MORPHYNET),
            {DerivMeta("enie", "suffix", "V", "N")},
        ),
        ("badany", "badać"): (
            int(SourceFlag.MORPHYNET),
            {
                DerivMeta("any", "suffix", "V", "J"),
                DerivMeta("any", "suffix", "V", "N"),
            },
        ),
    }
    infl_meta = {
        ("absorbujący", "absorbować"): base_pg,
        ("absorbująca", "absorbować"): pg_only,
        ("absorbująca", "absorbujący"): nominal,
        ("dudnienie", "dudnieć"): base_pg,
        ("dudnienie", "dudnić"): base_pg,
        ("dudnienia", "dudnienie"): nominal,
        ("dudnienia", "dudnieć"): pg_only,
        ("dudnienia", "dudnić"): pg_only,
        ("bania", "bać"): pg_only,
        ("baniach", "bania"): nominal,
        ("baniach", "bać"): pg_only,
        ("czekana", "czekan"): nominal,
        ("czekana", "czekać"): pg_only,
        ("ankietowany", "ankietować"): base_pg,
        ("ankietowane", "ankietowana"): nominal,
        ("ankietowane", "ankietowany"): nominal,
        ("ankietowane", "ankietować"): pg_only,
        ("badany", "badać"): base_pg,
        ("badana", "badany"): nominal,
        ("badana", "badać"): pg_only,
    }

    part = partition_word_relations(clean_infl, raw_deriv, infl_meta)

    assert ("absorbująca", "absorbujący") in part.inflections
    assert ("dudnienia", "dudnienie") in part.inflections
    assert set(part.removed_participle_gerund_shortcuts) == {
        ("absorbująca", "absorbować"),
        ("dudnienia", "dudnieć"),
        ("dudnienia", "dudnić"),
    }
    assert set(part.deferred_multi_lemma_infl) == {
        ("baniach", "bania"),
        ("baniach", "bać"),
        ("czekana", "czekan"),
        ("czekana", "czekać"),
        ("ankietowane", "ankietowana"),
        ("ankietowane", "ankietowany"),
        ("ankietowane", "ankietować"),
        ("badana", "badany"),
        ("badana", "badać"),
    }


def test_parse_tab_annotated_distinguishes_base_participle_gerund() -> None:
    """Only nominative singular ger/pact/ppas tags set base PG flag."""
    rows = list(
        parse_tab_annotated(
            [
                "pisanie\tpisać\tger:sg:nom.acc:n:imperf:aff\t\t",
                "bania\tbać\tger:sg:gen:n:imperf:aff\t\t",
                "absorbujący\tabsorbować\tpact:sg:nom:m1.m2:imperf:aff\t\t",
                "jęta\tjąć\tppas:sg:nom.voc:f:perf:aff\t\t",
            ]
        )
    )
    by_form = {form: meta for form, _, meta in rows}
    assert by_form["pisanie"] & InflectionMeta.HAS_BASE_PARTICIPLE_GERUND
    assert not (by_form["bania"] & InflectionMeta.HAS_BASE_PARTICIPLE_GERUND)
    assert by_form["absorbujący"] & InflectionMeta.HAS_BASE_PARTICIPLE_GERUND
    assert not (by_form["jęta"] & InflectionMeta.HAS_BASE_PARTICIPLE_GERUND)


def test_partition_relations_resolves_pos_conflicts_from_data() -> None:
    """Resolve U-unknown POS and narrow conflicts via SGJP POS."""
    rows = list(
        parse_tab_annotated(
            [
                "bednarski\tbednarski\tadj:sg:nom:m1:pos\t\t",
                "bednarskiego\tbednarski\tsubst:sg:gen:m1\tnazwisko\t",
                "pobić\tpobić\tinf:perf\t\t",
                "krewny\tkrewny\tadj:sg:nom:m1:pos\t\t",
                "krewny\tkrewny\tsubst:sg:nom:m1\t\t",
                "wiadomo\twiadomo\tpred\t\t",
            ]
        )
    )
    infl_meta: dict[tuple[str, str], int] = {}
    for form, lemmas, meta in rows:
        pair = (form, lemmas[0])
        infl_meta[pair] = infl_meta.get(pair, 0) | meta

    raw_deriv = {
        ("dociec", "ciec"): (
            1,
            {
                DerivMeta("do", "prefix", "U", "V"),
                DerivMeta("do", "prefix", "V", "V"),
            },
        ),
        ("bednarski", "bednarz"): (
            1,
            {
                DerivMeta("ski", "suffix", "N", "J"),
                DerivMeta("ski", "suffix", "N", "N"),
            },
        ),
        ("pobić", "bić"): (
            1,
            {
                DerivMeta("po", "prefix", "V", "N"),
                DerivMeta("po", "prefix", "V", "V"),
            },
        ),
        ("krewny", "krew"): (
            1,
            {
                DerivMeta("ny", "suffix", "N", "J"),
                DerivMeta("ny", "suffix", "N", "N"),
            },
        ),
        ("wiadomo", "wiadomy"): (
            1,
            {
                DerivMeta("o", "suffix", "J", "R"),
                DerivMeta("o", "suffix", "J", "V"),
            },
        ),
    }

    part = partition_word_relations({}, raw_deriv, infl_meta)

    assert part.derivations[("dociec", "ciec")][1] == {
        DerivMeta("do", "prefix", "V", "V")
    }
    assert part.derivations[("bednarski", "bednarz")][1] == {
        DerivMeta("ski", "suffix", "N", "J")
    }
    assert part.derivations[("pobić", "bić")][1] == {
        DerivMeta("po", "prefix", "V", "V")
    }
    assert sorted(row.pair for row in part.deferred_pos) == [
        ("krewny", "krew"),
        ("wiadomo", "wiadomy"),
    ]


def test_partition_relations_defers_qualified_conflicts_and_pacta() -> None:
    """Defer qualified conflicts to buckets and resolve pacta chains."""
    sgjp = int(SourceFlag.SGJP)
    rows = list(
        parse_tab_annotated(
            [
                "absurdach\tabsurd\tsubst:pl:loc:m3\t\t",
                "absurdach\tabsurdum\tsubst:pl:loc:n\t\tdaw.",
                "bozi\tbozia\tsubst:sg:gen:f\t\t",
                "bozi\tbozio\tsubst:sg:gen:m1\t\tindyw.",
                "addendach\taddenda\tsubst:pl:loc:n\t\t",
                "addendach\taddend\tsubst:pl:loc:m3\t\trzad.,term.",
                "samotny_dawny\tdawny_lemat\tsubst:sg:nom:m3\t\tdaw.",
                "oba_dawne\tlemat1\tsubst:pl:nom:m3\t\tdaw.",
                "oba_dawne\tlemat2\tsubst:pl:nom:m3\t\tprzest.",
                "absorbujący\tabsorbować\tpact:sg:nom:m1:imperf:aff\t\t",
                "absorbująco\tabsorbować\tpacta:imperf:aff\t\t",
                "absorbująco\tabsorbujący\tadja\t\t",
                "buczenie\tbuczeć\tger:sg:nom:n:imperf:aff\t\t",
                "buczenie\tbuczyć\tger:sg:nom:n:imperf:aff\t\tdaw.",
                "buczenia\tbuczenie\tsubst:sg:gen:n\t\t",
                "buczenia\tbuczeć\tger:sg:gen:n:imperf:aff\t\t",
                "buczenia\tbuczyć\tger:sg:gen:n:imperf:aff\t\tdaw.",
            ]
        )
    )
    clean_infl: dict[tuple[str, str], int] = {}
    infl_meta: dict[tuple[str, str], int] = {}
    for form, lemmas, meta in rows:
        pair = (form, lemmas[0])
        clean_infl[pair] = sgjp
        infl_meta[pair] = infl_meta.get(pair, 0) | meta

    part = partition_word_relations(clean_infl, {}, infl_meta)

    assert set(part.deferred_archaic_infl) == {
        ("absurdach", "absurdum"),
        ("buczenie", "buczyć"),
        ("buczenia", "buczyć"),
    }
    assert set(part.deferred_dialect_infl) == {("bozi", "bozio")}
    assert set(part.deferred_rare_infl) == {("addendach", "addend")}
    assert ("absurdach", "absurd") in part.inflections
    assert ("bozi", "bozia") in part.inflections
    assert ("addendach", "addenda") in part.inflections
    # Unambiguous archaic pair stays in inflections.tsv (no conflict).
    assert ("samotny_dawny", "dawny_lemat") in part.inflections
    # All-archaic multi-lemma word stays in deferred_multi_lemma_infl.
    assert set(part.deferred_multi_lemma_infl) == {
        ("oba_dawne", "lemat1"),
        ("oba_dawne", "lemat2"),
    }
    # pacta+adja and cascaded buczenie->buczenia chains resolve cleanly.
    assert ("absorbująco", "absorbujący") in part.inflections
    assert ("buczenie", "buczeć") in part.inflections
    assert ("buczenia", "buczenie") in part.inflections
    assert set(part.removed_participle_gerund_shortcuts) == {
        ("absorbująco", "absorbować"),
        ("buczenia", "buczeć"),
    }


def test_partition_relations_defers_all_korba_only_pairs() -> None:
    """Defer every KORBA-only pair as archaic before partitioning."""
    sgjp = int(SourceFlag.SGJP)
    polimorf = int(SourceFlag.POLIMORF)
    nkjp = int(SourceFlag.NKJP1M)
    korba = int(SourceFlag.KORBA)
    morphynet = int(SourceFlag.MORPHYNET)
    clean_infl = {
        ("bydź", "być"): korba,
        ("azali", "azali"): korba,
        ("domu", "dom"): sgjp | korba,
        ("domek", "dom"): korba,
        ("sporny", "lemat_sgjp"): sgjp,
        ("sporny", "lemat_polimorf"): polimorf | korba,
        ("sporny", "lemat_nkjp"): nkjp | korba,
    }
    raw_deriv = {
        ("domek", "dom"): (morphynet, {DerivMeta("ek", "suffix", "N", "N")}),
    }

    part = partition_word_relations(clean_infl, raw_deriv)

    assert part.inflections == {
        ("domu", "dom"): sgjp | korba,
        ("sporny", "lemat_sgjp"): sgjp,
    }
    assert part.identity_forms == {}
    assert ("domek", "dom") in part.derivations
    assert not part.ambiguous
    assert part.deferred_polimorf_conflicts == {
        ("sporny", "lemat_polimorf"): polimorf | korba,
    }
    assert part.removed_nkjp_conflicts == {
        ("sporny", "lemat_nkjp"): nkjp | korba,
    }
    assert part.deferred_archaic_infl == {
        ("bydź", "być"): korba,
        ("azali", "azali"): korba,
        ("domek", "dom"): korba,
    }
