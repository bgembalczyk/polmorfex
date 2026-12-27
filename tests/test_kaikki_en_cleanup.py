"""Tests of the Stage 00b cleanup of ``kaikki_enwiktionary``."""

import json
from contextlib import ExitStack
from typing import TYPE_CHECKING, Any, cast

import pytest

from polmorfex.pipeline.etymology_cleanup import (
    EtymologyNode,
    extract_etymology_links,
)
from polmorfex.pipeline.kaikki_deferral import (
    alternative_reason,
    node_reason,
    template_reason,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    kaikki_en_deferral_hit,
    link_reasons,
    paradigm_mismatch,
)
from polmorfex.pipeline.singleton_lists.registry import TABLE_SPLITS
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
from polmorfex.pipeline.source_words.table_writers.table_files import (
    TableFiles,
)
from tests.helpers import (
    KAikki_EN_SOURCE,
    KAikki_EN_TREE,
    kaikki_en_adjective_record,
    kaikki_en_declined,
    kaikki_en_export_listed,
    kaikki_en_form_record,
    kaikki_en_listed,
    kaikki_en_node,
    kaikki_en_paradigm_row,
    kaikki_en_record,
    kaikki_en_row,
    kaikki_en_rows,
    kaikki_en_words,
    write_raw_jsonl,
)
from tests.helpers import singleton_lists_write_manifest as write_manifest

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("row", "nodes", "reason"),
    [
        (
            kaikki_en_row(forms=["klęczę", "-(e)m klęczał"]),
            (),
            "malformed_conjugation",
        ),
        (kaikki_en_row(args2="nf"), (), "malformed_head_arg"),
        (
            kaikki_en_row(args2="feściej<l:dialectal>"),
            (),
            "malformed_head_arg",
        ),
        (kaikki_en_row(args2="noun form"), (), "form_without_lemma"),
        (
            kaikki_en_row(arg1="m-in", tags=["inanimate"]),
            (),
            "inconsistent_head_tags",
        ),
        (
            kaikki_en_row(),
            (kaikki_en_node(relation=""),),
            "incomplete_etymology",
        ),
        (kaikki_en_row(), (kaikki_en_node(term=""),), "incomplete_etymology"),
        (kaikki_en_row(), (kaikki_en_node(term="-"),), "incomplete_etymology"),
        (
            kaikki_en_row(),
            (kaikki_en_node(term="a//b"),),
            "incomplete_etymology",
        ),
        (
            kaikki_en_row(),
            (kaikki_en_node(term="a, b"),),
            "incomplete_etymology",
        ),
        (
            kaikki_en_row(),
            (kaikki_en_node(uncertain=True),),
            "incomplete_etymology",
        ),
        (
            kaikki_en_row(names=["bor"], template_arg=["Q42"]),
            (),
            "incomplete_etymology",
        ),
        (
            kaikki_en_row(names=["bor"], template_arg=["a//b"]),
            (),
            "incomplete_etymology",
        ),
        (
            kaikki_en_row(
                word="najmilszy", lemma="miły", tags=["comparative"]
            ),
            (),
            "inconsistent_degree",
        ),
        (
            kaikki_en_row(word="milszy", lemma="miły", tags=["superlative"]),
            (),
            "inconsistent_degree",
        ),
        (kaikki_en_row(word="k*rwa"), (), "censored_spelling"),
        (kaikki_en_row(tags=["no-gloss"]), (), "empty_gloss"),
        (
            kaikki_en_row(tags=["animate", "inanimate"]),
            (),
            "contradictory_gender",
        ),
        (kaikki_en_row(args2="noun form", lemma="kot"), (), ""),
        (kaikki_en_row(arg1="m-in", tags=["inanimate", "masculine"]), (), ""),
        (
            kaikki_en_row(names=["ety"], template_arg=[":inh"]),
            (kaikki_en_node(),),
            "",
        ),
        (kaikki_en_row(word="nadłuższy", tags=["superlative"]), (), ""),
        (kaikki_en_row(word="nalepiej", tags=["superlative"]), (), ""),
        (kaikki_en_row(word="nejdaleczniejszy", tags=["superlative"]), (), ""),
        (
            kaikki_en_row(
                word="najemszy", lemma="najemny", tags=["comparative"]
            ),
            (),
            "",
        ),
    ],
)
def test_kaikki_en_deferral_hit(
    row: dict[str, str], nodes: tuple[EtymologyNode, ...], reason: str
) -> None:
    """Each broken pattern has its reason; valid rows stay."""
    assert kaikki_en_deferral_hit(row, nodes)[0] == reason


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        (["monter", "monter"], True),
        (["monter", "monter#English"], False),
        (["*-os", "Reconstruction:Proto-Indo-European/-os"], False),
    ],
)
def test_link_without_language(link: list[str], *, expected: bool) -> None:
    """Only a bare page outside ``Reconstruction:`` has no language."""
    (row,) = extract_etymology_links(json.dumps([link]))
    assert row.without_language is expected


def test_link_without_language_round_trip(tmp_path: Path) -> None:
    """The bare link is deferred; its record and other links stay."""
    write_manifest(tmp_path / "sources", "kaikki_enwiktionary")
    links = [["monter", "monter"], ["radio", "radio#Polish"]]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        [
            {
                "word": "radiomonter",
                "pos": "noun",
                "etymology_links": links,
                "etymology_text": "From monter and radio.",
                "dataset": "kaikki_enwiktionary",
            }
        ],
        json_columns=["word", "pos", "etymology_links", "etymology_text"],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    deferred = out / "deferred" / "kaikki_enwiktionary" / "etymology_links.tsv"
    assert deferred.read_text("utf-8").splitlines()[1] == (
        '1\t0\t"monter"\t\t\tlink_without_language\tanchor'
    )


def test_paradigm_match() -> None:
    """Regular forms and marked alternatives can be dropped."""
    assert paradigm_mismatch(kaikki_en_paradigm_row("pity")) == ()
    assert (
        paradigm_mismatch(kaikki_en_paradigm_row("pity", ["alternative"]))
        == ()
    )


@pytest.mark.parametrize(
    ("row", "columns"),
    [
        (kaikki_en_paradigm_row("pity") | {"word": '"bity"'}, ("forms.form",)),
        (kaikki_en_paradigm_row("pity") | {"pos": '"adj"'}, ("pos",)),
        (kaikki_en_paradigm_row("pity", ["dated"]), ("forms.tags",)),
    ],
)
def test_paradigm_mismatch(
    row: dict[str, str], columns: tuple[str, ...]
) -> None:
    """A row which could not be restored names its columns."""
    assert paradigm_mismatch(row) == columns


@pytest.mark.usefixtures("unlisted")
def test_compact_records_round_trip(tmp_path: Path) -> None:
    """Every column dropped from ``records.tsv`` is restored."""
    head = {"name": "pl-noun", "args": {"1": "m-anml"}}
    ety = {"name": "ety", "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*x"}}
    records = [
        kaikki_en_record(
            "kot",
            tags=["animal-not-person", "masculine"],
            head_templates=[head],
            inflection_templates=[{"name": "pl-decl-noun-m-anml", "args": {}}],
            forms=[
                {
                    "form": "kot",
                    "source": "declension",
                    "tags": ["nominative", "singular"],
                }
            ],
            etymology_templates=[
                ety,
                {"name": "bor", "args": {"1": "pl", "2": "de", "3": "K"}},
                {"name": "cog", "args": {}},
            ],
        ),
        kaikki_en_record(
            "bym",
            pos="conj",
            tags=["morpheme"],
            head_templates=[
                {"name": "head", "args": {"1": "pl", "2": "odd form"}}
            ],
            form_of="by",
            # All-null ``args`` differ from missing ``args``.
            etymology_templates=[{"name": "dbt", "args": {}}],
        ),
        kaikki_en_record(
            "plask",
            tags=["inanimate", "masculine"],
            head_templates=[{"name": "pl-noun", "args": {"1": "m-in"}}],
            inflection_templates=[
                {"name": "pl-decl-noun-masc-inani", "args": {}}
            ],
            forms=[
                {
                    "form": "plask",
                    "source": "declension",
                    "tags": ["nominative"],
                }
            ],
        ),
        kaikki_en_record(
            "policyj",
            tags=["form-of", "genitive"],
            head_templates=[
                {"name": "head", "args": {"1": "pl", "2": "noun form"}}
            ],
            form_of="policja",
            forms=[{"form": "policji", "tags": ["alternative"]}],
        ),
    ]
    columns = [
        "word",
        "pos",
        "head_templates",
        "inflection_templates",
        "etymology_templates",
        "forms",
        "senses",
    ]
    write_manifest(tmp_path / "sources", "kaikki_enwiktionary")
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        records,
        json_columns=columns,
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=("kaikki_enwiktionary",),
        )
    )
    directory = out / "kaikki_enwiktionary"
    header = (directory / "records.tsv").read_text("utf-8").splitlines()[0]
    assert not any(
        name in header
        for name in (
            "etymology_templates",
            "head_templates.args.2",
            "inflection_templates",
        )
    )
    for name in (
        "etymology_templates",
        "records_head_args2_exceptions",
        "records_inflection_template_exceptions",
        "inflected_forms_alternatives",
    ):
        assert (directory / f"{name}.tsv").is_file()


@pytest.mark.parametrize(
    ("head", "table"),
    [("head", "inflected_forms"), ("pl-adv", "records")],
)
def test_helper_templates_do_not_keep_a_form(head: str, table: str) -> None:
    """A form with only helper templates is an inflected form."""
    row = {
        "word": '"dram"',
        "head_templates.name": json.dumps(head),
        "senses.form_of.word": '["drama"]',
        "etymology_templates.name": '["nonlemma"]',
    }
    matched = next(
        (
            split.table_name
            for split in TABLE_SPLITS[KAikki_EN_SOURCE]
            if split.matches(row)
        ),
        "records",
    )
    assert matched == table


@pytest.mark.parametrize(
    ("display", "text", "reason"),
    [
        (
            "radius",
            KAikki_EN_TREE + "From German Radio.",
            "etymology_tree_link",
        ),
        ("Radio", KAikki_EN_TREE + "From German Radio.", ""),
        (
            "radio",
            "From x. Compare English (radio), radio.",
            "comparison_link",
        ),
        ("radio", "Compare radio. From radio.", ""),
        ("radio", "Compare code, ultimately from radio.", ""),
        ("mazurzenie", "Due to mazurzenie.", "glossary_link"),
    ],
)
def test_link_reasons(display: str, text: str, reason: str) -> None:
    """A tree, comparison or glossary link is not an origin."""
    row = {"word": '"radio"', "etymology_text": json.dumps(text)}
    glossary = frozenset({("radio", "mazurzenie")})
    assert link_reasons(row, [display], glossary) == [reason]


@pytest.mark.parametrize(
    "text",
    ["Etymology tree\nPolish radio", "From nothing.", ""],
)
def test_link_reasons_unexpected_text(text: str) -> None:
    """A broken tree or a link outside the text stops the export."""
    row = {"word": '"radio"', "etymology_text": json.dumps(text)}
    with pytest.raises(ValueError, match="'radio'"):
        link_reasons(row, ["German"], frozenset())


def test_etymology_text_is_not_stored(tmp_path: Path) -> None:
    """``etymology_text`` reaches the rules but no table."""
    write_manifest(tmp_path / "sources", KAikki_EN_SOURCE)
    record = {
        "word": "radio",
        "pos": "noun",
        "etymology_links": [["radio", "radio#Latin"], ["x", "x#Latin"]],
        "etymology_text": KAikki_EN_TREE + "From x.",
        "dataset": KAikki_EN_SOURCE,
    }
    write_raw_jsonl(
        tmp_path / "raw",
        KAikki_EN_SOURCE,
        "en.jsonl.gz",
        [record, record | {"word": "k*rwa"}],
        json_columns=["word", "pos", "etymology_links", "etymology_text"],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(KAikki_EN_SOURCE,),
        )
    )
    tables = [*out.rglob("*.tsv"), out / "SUMMARY.yaml"]
    assert (out / "deferred" / KAikki_EN_SOURCE / "records.tsv") in tables
    for path in tables:
        assert "etymology_text" not in path.read_text("utf-8"), path


@pytest.mark.usefixtures("unlisted")
def test_derived_values_round_trip(tmp_path: Path) -> None:
    """Template names are left out and restored."""
    records = [
        kaikki_en_declined("f", ["feminine"]),
        kaikki_en_declined("m-in", ["inanimate", "masculine"]),
        kaikki_en_declined("m-pr", ["masculine", "person"]),
        kaikki_en_declined("n", ["neuter"]),
        # Its accusative breaks the rule, its template the ``pos`` one.
        kaikki_en_declined("m-in", ["inanimate", "masculine"], "kra x")
        | {"head_templates": [{"name": "pl-prop", "args": {"1": "m-in"}}]},
    ]
    records[-1]["forms"][3]["form"] = "kre"
    columns = ["word", "pos", "head_templates", "forms", "senses"]
    write_manifest(tmp_path / "sources", KAikki_EN_SOURCE)
    write_raw_jsonl(
        tmp_path / "raw",
        KAikki_EN_SOURCE,
        "en.jsonl.gz",
        records,
        json_columns=columns,
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(KAikki_EN_SOURCE,),
        )
    )
    stored = (
        (out / KAikki_EN_SOURCE / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    header = stored[0].split("\t")
    assert "head_templates.name" not in header
    first = dict(zip(header, stored[1].split("\t"), strict=True))
    assert json.loads(first["forms.form"]) == [
        form["form"] for form in records[0]["forms"]
    ]
    for name, rows in (
        (
            "records_head_name_exceptions",
            ["record_row\thead_templates.name", '5\t"pl-prop"'],
        ),
    ):
        path = out / KAikki_EN_SOURCE / f"{name}.tsv"
        assert path.read_text("utf-8").splitlines() == rows


@pytest.mark.parametrize(
    ("link", "cells"),
    [
        (
            ["ψεύδω", "ψεύδω#Ancient_Greek"],
            ('"ψεύδω"', "", '"Ancient Greek"', ""),
        ),
        (
            ["actio", "actio#Latin:_action_noun"],
            ('"actio"', "", '"Latin"', '"action noun"'),
        ),
        (
            ["*-os", "Reconstruction:Proto-Indo-European/-os"],
            ('"*-os"', "", '"Proto-Indo-European"', ""),
        ),
        (
            ["*zima", "Reconstruction:Proto-Slavic/zìma#Proto-Slavic:_cold"],
            (
                '"*zima"',
                '"Reconstruction:Proto-Slavic/zìma"',
                '"Proto-Slavic"',
                '"cold"',
            ),
        ),
    ],
)
def test_link_cells_round_trip(
    tmp_path: Path, link: list[str], cells: tuple[str, ...]
) -> None:
    """``lang`` and ``sense`` replace the anchor without any loss."""
    (row,) = extract_etymology_links(json.dumps([link]))
    values = row.to_cells(1)
    assert values[2:] == cells


def test_link_anchor_which_cannot_be_split() -> None:
    """An anchor which would not survive the split is refused."""
    (row,) = extract_etymology_links('[["a","a#Old Polish"]]')
    with pytest.raises(ValueError, match="not splittable"):
        row.to_cells(1)


@pytest.mark.parametrize(
    ("tags", "reason"),
    [
        (['["alternative"]'], ""),
        (['["alternative"]', '["alternative"]'], "multiple_alternatives"),
        (['["alternative","rare"]'], "alternative_with_other_tags"),
    ],
)
def test_alternative_reason(tags: list[str], reason: str) -> None:
    """Only one plain alternative of a form stays."""
    cells = [('"x"', cell) for cell in tags]
    assert alternative_reason(cells, "inflected_row")[0] == reason


@pytest.mark.parametrize(
    ("language", "third", "reason"),
    [
        ('"pl"', "null", ""),
        ('"pl"', "", ""),
        ('"ru"', "null", "template_of_other_language"),
        ("", "", "template_of_other_language"),
        ('"pl"', '"kot"', "template_with_third_arg"),
    ],
)
def test_template_reason(language: str, third: str, reason: str) -> None:
    """A Polish template without a third argument stays."""
    cells = ("0", '"af"', language, "null", third)
    assert template_reason(cells)[0] == reason


@pytest.mark.parametrize(
    ("node", "count", "reason"),
    [
        (kaikki_en_node(), 1, ""),
        (kaikki_en_node(), 2, "multiple_nodes"),
        (kaikki_en_node(term="*lato"), 1, "repeated_term"),
        (kaikki_en_node(template_name="etymon"), 1, "template_not_ety"),
        (kaikki_en_node(parent_node_id=1), 1, "nested_node"),
        (kaikki_en_node(lang=""), 1, "node_without_language"),
        # The older reasons come first.
        (kaikki_en_node(lang=""), 2, "multiple_nodes"),
    ],
)
def test_node_reason(node: EtymologyNode, count: int, reason: str) -> None:
    """A node stays if it is alone, rare, top and of ``ety``."""
    assert node_reason(node, count, {"*lato"})[0] == reason


def test_listed_records_are_deferred(tmp_path: Path) -> None:
    """Lemmas with forms and repeated words or senses move aside."""
    adjectives = [
        kaikki_en_adjective_record("bity", "Hash0001"),
        kaikki_en_adjective_record("myty", "Hash0001"),
        kaikki_en_adjective_record("szyty", "Hash0002"),
    ]
    records = [
        kaikki_en_listed(
            "dom", "Hash0003", forms=[{"form": "domu", "tags": ["x"]}]
        ),
        kaikki_en_listed(
            "ów",
            "Hash0004",
            form_of="on",
            etymology_templates=[{"name": "dbt", "args": {"1": "pl"}}],
        ),
        kaikki_en_listed("rok", "Hash0005"),
        kaikki_en_listed("rok", "Hash0006", pos="verb"),
        # Already deferred rows do not count: this word stays.
        kaikki_en_listed("las", "Hash0007"),
        kaikki_en_listed("las", "Hash0008", tags=["no-gloss"]),
        # A form of the same word is another table.
        kaikki_en_listed("kot", "Hash0009"),
        kaikki_en_form_record("kot", "Hash0010", "kota"),
        kaikki_en_form_record("psa", "Hash0011", "pies"),
        kaikki_en_form_record("psa", "Hash0012", "pies"),
        kaikki_en_form_record("kosa", "Hash0013", "kos"),
        kaikki_en_form_record("kosu", "Hash0013", "kos"),
        *adjectives,
        kaikki_en_listed("rak", "Hash0014"),
        kaikki_en_listed("lin", "Hash0014"),
        # The hash repeats only in a deferred record: these stay.
        kaikki_en_listed("sum", "Hash0003"),
        kaikki_en_listed("wrona", "Hash0004"),
        kaikki_en_listed("lis", "Hash0005"),
    ]
    out, _ = kaikki_en_export_listed(tmp_path, records)
    active = out / KAikki_EN_SOURCE
    assert kaikki_en_words(
        out / "deferred" / KAikki_EN_SOURCE / "records.tsv"
    ) == [
        ("dom", "lemma_with_forms"),
        ("ów", "lemma_with_form_of"),
        ("rok", "repeated_word"),
        ("rok", "repeated_word"),
        ("las", "empty_gloss"),
        ("psa", "repeated_word"),
        ("psa", "repeated_word"),
        ("kosa", "repeated_sense_hash"),
        ("kosu", "repeated_sense_hash"),
        ("bity", "repeated_sense_hash"),
        ("myty", "repeated_sense_hash"),
        ("rak", "repeated_sense_hash"),
        ("lin", "repeated_sense_hash"),
    ]
    for name, words in (
        ("records", ["las", "kot", "sum", "wrona", "lis"]),
        ("inflected_forms", ["kot"]),
        ("declinable_forms", ["szyty"]),
    ):
        rows = kaikki_en_rows(active / f"{name}.tsv")
        assert [json.loads(row["word"]) for row in rows] == words
    # No table is left of the forms of the deferred lemmas.
    assert not (active / "forms_tags_schemas.tsv").exists()


def test_listed_elements_are_deferred(tmp_path: Path) -> None:
    """Variants, templates, nodes and links leave their records."""
    variants = [
        kaikki_en_form_record("kota", "Hash0001", "kot", ["alternative"]),
        kaikki_en_form_record(
            "psa", "Hash0002", "pies", ["alternative"], ["alternative"]
        ),
        kaikki_en_form_record(
            "kosa", "Hash0003", "kos", ["alternative", "rare"]
        ),
    ]
    for word, sense, extra in (
        ("bity", "Hash0011", [["alternative"]]),
        ("myty", "Hash0012", [["alternative"], ["alternative"]]),
        ("szyty", "Hash0013", [["alternative", "rare"]]),
    ):
        record = kaikki_en_adjective_record(word, sense)
        record["forms"] += [
            {"form": f"{word}{index}", "tags": tags}
            for index, tags in enumerate(extra)
        ]
        variants.append(record)
    tree = {"name": "ety", "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*a"}}
    lemmas = [
        kaikki_en_listed(
            "wół",
            "Hash0004",
            etymology_templates=[
                tree,
                {"name": "cog", "args": {"1": "ru", "2": "вол"}},
                {"name": "af", "args": {"1": "pl", "2": "a", "3": "b"}},
            ],
            etymology_links=[
                ["volley", "volley#English"],
                ["gol", "goal#English"],
                ["mecz", "mecz#English:_match"],
            ],
            etymology_text="From English volley, gol and mecz.",
        ),
        kaikki_en_listed(
            "byk",
            "Hash0005",
            etymology_templates=[
                {
                    "name": "etymon",
                    "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*d"},
                }
            ],
        ),
        kaikki_en_listed(
            "osa",
            "Hash0006",
            etymology_templates=[
                {
                    "name": "ety",
                    "args": {
                        "1": "pl",
                        "2": ":inh",
                        "3": "sla-pro:*b<ety:inh<gem-pro:*c>>",
                    },
                }
            ],
        ),
    ]
    # Two records with the same term.
    lemmas += [
        kaikki_en_listed(
            word,
            sense,
            etymology_templates=[
                {
                    "name": "ety",
                    "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*e"},
                }
            ],
        )
        for word, sense in (("jak", "Hash0007"), ("tur", "Hash0008"))
    ]
    lemmas += [
        kaikki_en_listed(
            word,
            sense,
            etymology_templates=[
                {"name": name, "args": {"1": "pl", "2": "x"}} for name in names
            ],
            etymology_links=[[d, f"{d}#English"] for d in displays],
            etymology_text=f"From English {', '.join(displays)}.",
        )
        for word, sense, names, displays in (
            ("sęp", "Hash0009", ("dbt", "bor"), ("aa", "bb")),
            # ``aa`` repeats a link which is deferred itself.
            ("żuk", "Hash0010", (), ("aa",)),
            ("ryś", "Hash0014", (), ("cc",)),
            ("łoś", "Hash0015", (), ("cc",)),
            ("kret", "Hash0016", (), ("dd",)),
        )
    ]
    lemmas += [
        kaikki_en_listed(
            "dzik",
            "Hash0017",
            etymology_templates=[
                {"name": "dbt", "args": {"1": "pl", "2": "dz"}}
            ],
        ),
        # A node without a language.
        kaikki_en_listed(
            "lis",
            "Hash0018",
            etymology_templates=[
                {"name": "ety", "args": {"1": "pl", "2": ":inh", "3": "*f"}}
            ],
        ),
    ]
    for word, sense, names in (
        ("domu", "Hash0019", ("A", "B")),
        ("sadu", "Hash0020", ("C",)),
    ):
        record = kaikki_en_form_record(word, sense, word[:-1])
        record["senses"][0]["categories"] = [{"name": name} for name in names]
        variants.append(record)
    lemmas.append(
        kaikki_en_listed(
            "bóbr",
            "Hash0021",
            etymology_templates=[{"name": "dbt", "args": {"1": "pl"}}],
        )
    )
    out, tables = kaikki_en_export_listed(tmp_path, [*variants, *lemmas])
    deferred = out / "deferred" / KAikki_EN_SOURCE
    assert [
        (row["inflected_row"], row["defer_reason"])
        for row in kaikki_en_rows(
            deferred / "inflected_forms_alternatives.tsv"
        )
    ] == [
        ("2", "multiple_alternatives"),
        ("2", "multiple_alternatives"),
        ("3", "alternative_with_other_tags"),
    ]
    assert [
        (row["record_row"], row["defer_reason"], row["defer_columns"])
        for row in kaikki_en_rows(
            deferred / "declinable_forms_alternatives.tsv"
        )
    ] == [
        ("2", "multiple_alternatives", "record_row"),
        ("2", "multiple_alternatives", "record_row"),
        ("3", "alternative_with_other_tags", "tags"),
    ]
    split = tables["en.jsonl.gz"]["declinable_forms"]
    summary = split["deferred_elements"]["alternatives"]
    assert summary["columns"][0] == "record_row"
    kept = kaikki_en_rows(
        out / KAikki_EN_SOURCE / "declinable_forms_alternatives.tsv"
    )
    assert [(row["record_row"], list(row)) for row in kept] == [
        ("1", ["record_row", "form"])
    ]
    assert [
        (row["template_index"], row["defer_reason"])
        for row in kaikki_en_rows(deferred / "etymology_templates.tsv")
    ] == [
        ("1", "template_of_other_language"),
        ("2", "template_with_third_arg"),
        ("0", "multiple_templates"),
        ("1", "multiple_templates"),
        ("0", "template_with_second_arg"),
    ]
    assert [
        (row["record_row"], row["defer_reason"])
        for row in kaikki_en_rows(deferred / "etymology_nodes.tsv")
    ] == [
        ("2", "template_not_ety"),
        ("3", "multiple_nodes"),
        ("3", "multiple_nodes"),
        ("4", "repeated_term"),
        ("5", "repeated_term"),
        ("12", "node_without_language"),
    ]
    assert [
        (row["defer_reason"], row["defer_columns"])
        for row in kaikki_en_rows(deferred / "etymology_links.tsv")
    ] == [
        ("link_with_target_page", "target_page"),
        ("link_with_sense", "anchor"),
        ("multiple_links", "record_row"),
        ("multiple_links", "record_row"),
        ("repeated_display", "display"),
        ("repeated_display", "display"),
        ("repeated_display", "display"),
    ]
    assert [
        row["display"]
        for row in kaikki_en_rows(
            out / KAikki_EN_SOURCE / "etymology_links.tsv"
        )
    ] == ['"volley"', '"dd"']
    # The template of a deferred node is not written either.
    assert [
        row["record_row"]
        for row in kaikki_en_rows(
            out / KAikki_EN_SOURCE / "etymology_templates.tsv"
        )
    ] == ["13"]
    assert [
        (row["inflected_row"], row["category"], row["defer_reason"])
        for row in kaikki_en_rows(deferred / "inflected_forms_categories.tsv")
    ] == [
        ("4", '"A"', "multiple_categories"),
        ("4", '"B"', "multiple_categories"),
    ]
    assert [
        row["inflected_row"]
        for row in kaikki_en_rows(
            out / KAikki_EN_SOURCE / "inflected_forms_categories.tsv"
        )
    ] == ["1", "2", "3", "5"]


def test_dropped_columns_are_restored(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """The left out columns come back; another cell stops the writer."""
    records = [
        kaikki_en_form_record("kota", "Hash0001", "kot", ["alternative"]),
        kaikki_en_listed(
            "wół",
            "Hash0004",
            etymology_templates=[
                {
                    "name": "ety",
                    "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*a"},
                },
                # Deferred; its third argument makes the column.
                {"name": "af", "args": {"1": "pl", "2": "a", "3": "b"}},
            ],
            etymology_links=[["volley", "volley#English"]],
            etymology_text="From English volley.",
        ),
    ]
    records.append(
        kaikki_en_listed(
            "bóbr",
            "Hash0005",
            etymology_templates=[{"name": "dbt", "args": {"1": "pl"}}],
        )
    )
    adjective = kaikki_en_adjective_record("bity", "Hash0002")
    adjective["forms"].append({"form": "bit", "tags": ["alternative"]})
    records.append(adjective)

    out, _ = kaikki_en_export_listed(tmp_path / "listed", records)
    header = (out / KAikki_EN_SOURCE / "records.tsv").read_text("utf-8")
    assert "forms.form" not in header.splitlines()[0].split("\t")
    templates = out / KAikki_EN_SOURCE / "etymology_templates.tsv"
    assert templates.read_text("utf-8").splitlines()[0].split("\t") == [
        "record_row",
        "name",
    ]
    variants = out / KAikki_EN_SOURCE / "declinable_forms_alternatives.tsv"
    assert "tags" not in variants.read_text("utf-8").splitlines()[0]
    with ExitStack() as stack:
        writer = TableTsvWriter.open(
            stack, tmp_path / "t.tsv", ["a", "b"], {"a": "x"}
        )
        with pytest.raises(ValueError, match="leaves out 'a'"):
            writer.write_public(("y", "b"), None, sampled=False)
        files = TableFiles(
            tmp_path, KAikki_EN_SOURCE, public=True, layout=cast("Any", None)
        )
        files.write_row(writer, ("x", "b"), (True, "b"))
    # The sample row keeps its source after the column leaves.
    sample = (tmp_path / "sample_t.tsv").read_text("utf-8")
    assert sample.splitlines() == ["b\tsources", f"b\t{KAikki_EN_SOURCE}"]
