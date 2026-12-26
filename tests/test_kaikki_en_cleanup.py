"""Tests of the Stage 00b cleanup of ``kaikki_enwiktionary``."""

import json
from contextlib import ExitStack
from typing import TYPE_CHECKING, Any, cast

import pytest

from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_LINK_COLUMNS,
    ETYMOLOGY_LINKS_KEY,
    EtymologyLinkMerger,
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
    paradigm_summary,
)
from polmorfex.pipeline.singleton_lists.registry import TABLE_SPLITS
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
from polmorfex.pipeline.source_words.table_writers.table_files import (
    TableFiles,
)
from tests.test_helpers import (
    load_yaml_mapping,
    write_raw_jsonl,
)
from tests.test_helpers import singleton_lists_write_manifest as write_manifest

if TYPE_CHECKING:
    from pathlib import Path

_SOURCE = "kaikki_enwiktionary"


def _row(**cells: object) -> dict[str, str]:
    """Build a processed row from plain values."""
    columns = {
        "word": "word",
        "forms": "forms.form",
        "arg1": "head_templates.args.1",
        "args2": "head_templates.args.2",
        "lemma": "senses.form_of.word",
        "tags": "senses.tags",
        "names": "etymology_templates.name",
        "template_arg": "etymology_templates.args.2",
    }
    return {
        columns[key]: json.dumps(value, ensure_ascii=False)
        for key, value in cells.items()
    }


def _node(**changes: Any) -> EtymologyNode:  # noqa: ANN401
    """Return a complete ``ety`` node with ``changes``."""
    fields: dict[str, Any] = {
        "template_index": 0,
        "template_name": "ety",
        "arg_index": 3,
        "node_id": 1,
        "parent_node_id": None,
        "relation": "inh",
        "lang": "sla-pro",
        "term": "*zima",
        "sense_id": "",
        "alt": "",
        "gloss": "",
        "uncertain": False,
    }
    return EtymologyNode(**fields | changes)


@pytest.mark.parametrize(
    ("row", "nodes", "reason"),
    [
        (
            _row(forms=["klęczę", "-(e)m klęczał"]),
            (),
            "malformed_conjugation",
        ),
        (_row(args2="nf"), (), "malformed_head_arg"),
        (_row(args2="feściej<l:dialectal>"), (), "malformed_head_arg"),
        (_row(args2="noun form"), (), "form_without_lemma"),
        (
            _row(arg1="m-in", tags=["inanimate"]),
            (),
            "inconsistent_head_tags",
        ),
        (_row(), (_node(relation=""),), "incomplete_etymology"),
        (_row(), (_node(term=""),), "incomplete_etymology"),
        (_row(), (_node(term="-"),), "incomplete_etymology"),
        (_row(), (_node(term="a//b"),), "incomplete_etymology"),
        (_row(), (_node(term="a, b"),), "incomplete_etymology"),
        (_row(), (_node(uncertain=True),), "incomplete_etymology"),
        (
            _row(names=["bor"], template_arg=["Q42"]),
            (),
            "incomplete_etymology",
        ),
        (
            _row(names=["bor"], template_arg=["a//b"]),
            (),
            "incomplete_etymology",
        ),
        (
            _row(word="najmilszy", lemma="miły", tags=["comparative"]),
            (),
            "inconsistent_degree",
        ),
        (
            _row(word="milszy", lemma="miły", tags=["superlative"]),
            (),
            "inconsistent_degree",
        ),
        (_row(word="k*rwa"), (), "censored_spelling"),
        (_row(tags=["no-gloss"]), (), "empty_gloss"),
        (_row(tags=["animate", "inanimate"]), (), "contradictory_gender"),
        (_row(args2="noun form", lemma="kot"), (), ""),
        (_row(arg1="m-in", tags=["inanimate", "masculine"]), (), ""),
        (_row(names=["ety"], template_arg=[":inh"]), (_node(),), ""),
        (_row(word="nadłuższy", tags=["superlative"]), (), ""),
        (_row(word="nalepiej", tags=["superlative"]), (), ""),
        (_row(word="nejdaleczniejszy", tags=["superlative"]), (), ""),
        (
            _row(word="najemszy", lemma="najemny", tags=["comparative"]),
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
    tables = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))[
        "tables"
    ]["kaikki_enwiktionary"]
    deferred = out / "deferred" / "kaikki_enwiktionary" / "etymology_links.tsv"
    assert deferred.read_text("utf-8").splitlines()[1] == (
        '1\t0\t"monter"\t\t\tlink_without_language\tanchor'
    )
    (record,) = RawSource(out, "kaikki_enwiktionary", tables).records(
        "records"
    )
    assert json.loads(record.cells["etymology_links"]) == links[1:]


def _paradigm_row(word: str, *extra: list[str]) -> dict[str, str]:
    """Build a cleaned declinable row with the regular paradigm."""
    rule = paradigm_summary()
    forms = [word.removesuffix("y") + ending for ending in rule["endings"]]
    tags = list(rule["tags"])
    for form_tags in extra:
        forms.append("inna")
        tags.append(form_tags)
    cells = {
        "word": word,
        "pos": "verb",
        "forms.form": forms,
        "forms.tags": tags,
        "senses.tags": ["form-of", "participle"],
    }
    return {
        key: json.dumps(value, ensure_ascii=False)
        for key, value in cells.items()
    }


def test_paradigm_match() -> None:
    """Regular forms and marked alternatives can be dropped."""
    assert paradigm_mismatch(_paradigm_row("pity")) == ()
    assert paradigm_mismatch(_paradigm_row("pity", ["alternative"])) == ()


@pytest.mark.parametrize(
    ("row", "columns"),
    [
        (_paradigm_row("pity") | {"word": '"bity"'}, ("forms.form",)),
        (_paradigm_row("pity") | {"pos": '"adj"'}, ("pos",)),
        (_paradigm_row("pity", ["dated"]), ("forms.tags",)),
    ],
)
def test_paradigm_mismatch(
    row: dict[str, str], columns: tuple[str, ...]
) -> None:
    """A row which could not be restored names its columns."""
    assert paradigm_mismatch(row) == columns


def _record(word: str, **fields: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return one raw Kaikki EN record with defaults."""
    tags = fields.pop("tags")
    form_of = fields.pop("form_of", None)
    pos = fields.pop("pos", "noun")
    sense: dict[str, Any] = {
        "tags": tags,
        "id": f"en-{word.replace(' ', '_')}-pl-{pos}-AbCdEf11",
        "categories": [{"name": "Polish nouns"}],
    }
    if form_of:
        sense["form_of"] = [{"word": form_of}]
    base: dict[str, Any] = {
        "word": word,
        "pos": pos,
        "senses": [sense],
        "dataset": "kaikki_enwiktionary",
    }
    return base | fields


@pytest.mark.usefixtures("unlisted")
def test_compact_records_round_trip(tmp_path: Path) -> None:
    """Every column dropped from ``records.tsv`` is restored."""
    head = {"name": "pl-noun", "args": {"1": "m-anml"}}
    ety = {"name": "ety", "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*x"}}
    records = [
        _record(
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
        _record(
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
        _record(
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
        _record(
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
    tables = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))[
        "tables"
    ]["kaikki_enwiktionary"]
    raw = RawSource(out, "kaikki_enwiktionary", tables)
    restored = {
        json.loads(r.cells["word"]): r.cells
        for part in ("records", "inflected_forms")
        for r in raw.records(part)
    }
    assert len(restored) == len(records)
    for original in records:
        cells = restored[original["word"]]
        for column in columns[2:]:
            got = json.loads(cells.get(column) or "null")
            assert got == original.get(column), (original["word"], column)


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
            for split in TABLE_SPLITS[_SOURCE]
            if split.matches(row)
        ),
        "records",
    )
    assert matched == table


_TREE = "Etymology tree\nLatin radiusbor.\nPolish radio\n"


@pytest.mark.parametrize(
    ("display", "text", "reason"),
    [
        ("radius", _TREE + "From German Radio.", "etymology_tree_link"),
        ("Radio", _TREE + "From German Radio.", ""),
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
    write_manifest(tmp_path / "sources", _SOURCE)
    record = {
        "word": "radio",
        "pos": "noun",
        "etymology_links": [["radio", "radio#Latin"], ["x", "x#Latin"]],
        "etymology_text": _TREE + "From x.",
        "dataset": _SOURCE,
    }
    write_raw_jsonl(
        tmp_path / "raw",
        _SOURCE,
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
            sources=(_SOURCE,),
        )
    )
    tables = [*out.rglob("*.tsv"), out / "SUMMARY.yaml"]
    assert (out / "deferred" / _SOURCE / "records.tsv") in tables
    for path in tables:
        assert "etymology_text" not in path.read_text("utf-8"), path


def _declined(arg1: str, gender: list[str], word: str = "") -> dict[str, Any]:
    """Return a noun whose repeated forms follow ``arg1``."""
    forms = [
        ("nominative singular", "kra"),
        ("genitive singular", "kry"),
        ("dative singular", "krze"),
        ("accusative singular", "kra"),
        ("locative singular", "krze"),
        ("nominative plural", "kry"),
        ("genitive plural", "kier"),
        ("accusative plural", "kier" if arg1 == "m-pr" else "kry"),
        ("vocative plural", "kry"),
    ]
    word = word or f"kra {arg1}"
    repeated = {"nominative singular"}
    if arg1 in {"m-in", "n"}:
        repeated.add("accusative singular")
    return _record(
        word,
        tags=gender,
        head_templates=[{"name": "pl-noun", "args": {"1": arg1}}],
        forms=[
            {
                "form": word if tags in repeated else f,
                "source": "declension",
                "tags": sorted(tags.split()),
            }
            for tags, f in forms
        ],
    )


@pytest.mark.usefixtures("unlisted")
def test_derived_values_round_trip(tmp_path: Path) -> None:
    """Template names are left out and restored."""
    records = [
        _declined("f", ["feminine"]),
        _declined("m-in", ["inanimate", "masculine"]),
        _declined("m-pr", ["masculine", "person"]),
        _declined("n", ["neuter"]),
        # Its accusative breaks the rule, its template the ``pos`` one.
        _declined("m-in", ["inanimate", "masculine"], "kra x")
        | {"head_templates": [{"name": "pl-prop", "args": {"1": "m-in"}}]},
    ]
    records[-1]["forms"][3]["form"] = "kre"
    columns = ["word", "pos", "head_templates", "forms", "senses"]
    write_manifest(tmp_path / "sources", _SOURCE)
    write_raw_jsonl(
        tmp_path / "raw",
        _SOURCE,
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
            sources=(_SOURCE,),
        )
    )
    stored = (out / _SOURCE / "records.tsv").read_text("utf-8").splitlines()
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
        path = out / _SOURCE / f"{name}.tsv"
        assert path.read_text("utf-8").splitlines() == rows
    tables = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))[
        "tables"
    ][_SOURCE]
    restored = list(RawSource(out, _SOURCE, tables).records("records"))
    for original, record in zip(records, restored, strict=True):
        for column in ("head_templates", "forms"):
            assert json.loads(record.cells[column]) == original[column]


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
    path = tmp_path / "etymology_links.tsv"
    header = "\t".join(ETYMOLOGY_LINK_COLUMNS)
    path.write_text(f"{header}\n" + "\t".join(values) + "\n", "utf-8")
    merger = EtymologyLinkMerger(
        tmp_path / "records.tsv",
        {
            "path": "records.tsv",
            ETYMOLOGY_LINKS_KEY: {"path": "etymology_links.tsv"},
        },
    )
    restored: dict[str, str] = {}
    merger.merge_into(1, restored)
    assert json.loads(restored["etymology_links"]) == [link]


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
        (_node(), 1, ""),
        (_node(), 2, "multiple_nodes"),
        (_node(term="*lato"), 1, "repeated_term"),
        (_node(template_name="etymon"), 1, "template_not_ety"),
        (_node(parent_node_id=1), 1, "nested_node"),
        (_node(lang=""), 1, "node_without_language"),
        # The older reasons come first.
        (_node(lang=""), 2, "multiple_nodes"),
    ],
)
def test_node_reason(node: EtymologyNode, count: int, reason: str) -> None:
    """A node stays if it is alone, rare, top and of ``ety``."""
    assert node_reason(node, count, {"*lato"})[0] == reason


def _listed(word: str, sense: str, **fields: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return a record with its own sense hash ``sense``."""
    record = _record(word, tags=fields.pop("tags", ["rare"]), **fields)
    pos = record["pos"]
    record["senses"][0]["id"] = f"en-{word}-pl-{pos}-{sense}"
    return record


def _form_record(
    word: str, sense: str, form_of: str, *alternatives: list[str]
) -> dict[str, Any]:
    """Return a record of an inflected form with its variants."""
    fields: dict[str, Any] = {"tags": ["form-of"], "form_of": form_of}
    if alternatives:
        fields["forms"] = [
            {"form": f"{word}{index}", "tags": tags}
            for index, tags in enumerate(alternatives)
        ]
    return _listed(word, sense, **fields)


def _adjective_record(word: str, sense: str) -> dict[str, Any]:
    """Return a participle which declines itself."""
    rule = paradigm_summary()
    return _listed(
        word,
        sense,
        pos="verb",
        form_of="pić",
        tags=["form-of"],
        inflection_templates=[{"name": "pl-adecl", "args": {}}],
        forms=[
            {"form": word.removesuffix("y") + ending, "tags": tags}
            for ending, tags in zip(rule["endings"], rule["tags"], strict=True)
        ],
    )


def _export_listed(
    tmp_path: Path, records: list[dict[str, Any]]
) -> tuple[Path, dict[str, Any]]:
    """Run Stage 00b on ``records``; return its directory and tables."""
    write_manifest(tmp_path / "sources", _SOURCE)
    keys = {key: None for record in records for key in record}
    keys.pop("dataset")
    write_raw_jsonl(
        tmp_path / "raw",
        _SOURCE,
        "en.jsonl.gz",
        records,
        json_columns=list(keys),
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(_SOURCE,),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    return out, summary["tables"][_SOURCE]


def _rows(path: Path) -> list[dict[str, str]]:
    """Return the rows of a TSV table."""
    header, *lines = path.read_text("utf-8").splitlines()
    names = header.split("\t")
    return [dict(zip(names, line.split("\t"), strict=True)) for line in lines]


def _words(path: Path) -> list[tuple[str, str]]:
    """Return ``(word, reason)`` of the deferred records."""
    return [
        (json.loads(row["word"]), row["defer_reason"]) for row in _rows(path)
    ]


def test_listed_records_are_deferred(tmp_path: Path) -> None:
    """Lemmas with forms and repeated words or senses move aside."""
    adjectives = [
        _adjective_record("bity", "Hash0001"),
        _adjective_record("myty", "Hash0001"),
        _adjective_record("szyty", "Hash0002"),
    ]
    records = [
        _listed("dom", "Hash0003", forms=[{"form": "domu", "tags": ["x"]}]),
        _listed(
            "ów",
            "Hash0004",
            form_of="on",
            etymology_templates=[{"name": "dbt", "args": {"1": "pl"}}],
        ),
        _listed("rok", "Hash0005"),
        _listed("rok", "Hash0006", pos="verb"),
        # Already deferred rows do not count: this word stays.
        _listed("las", "Hash0007"),
        _listed("las", "Hash0008", tags=["no-gloss"]),
        # A form of the same word is another table.
        _listed("kot", "Hash0009"),
        _form_record("kot", "Hash0010", "kota"),
        _form_record("psa", "Hash0011", "pies"),
        _form_record("psa", "Hash0012", "pies"),
        _form_record("kosa", "Hash0013", "kos"),
        _form_record("kosu", "Hash0013", "kos"),
        *adjectives,
        _listed("rak", "Hash0014"),
        _listed("lin", "Hash0014"),
        # The hash repeats only in a deferred record: these stay.
        _listed("sum", "Hash0003"),
        _listed("wrona", "Hash0004"),
        _listed("lis", "Hash0005"),
    ]
    out, _ = _export_listed(tmp_path, records)
    active = out / _SOURCE
    assert _words(out / "deferred" / _SOURCE / "records.tsv") == [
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
        rows = _rows(active / f"{name}.tsv")
        assert [json.loads(row["word"]) for row in rows] == words
    # No table is left of the forms of the deferred lemmas.
    assert not (active / "forms_tags_schemas.tsv").exists()


def test_listed_elements_are_deferred(tmp_path: Path) -> None:
    """Variants, templates, nodes and links leave their records."""
    variants = [
        _form_record("kota", "Hash0001", "kot", ["alternative"]),
        _form_record(
            "psa", "Hash0002", "pies", ["alternative"], ["alternative"]
        ),
        _form_record("kosa", "Hash0003", "kos", ["alternative", "rare"]),
    ]
    for word, sense, extra in (
        ("bity", "Hash0011", [["alternative"]]),
        ("myty", "Hash0012", [["alternative"], ["alternative"]]),
        ("szyty", "Hash0013", [["alternative", "rare"]]),
    ):
        record = _adjective_record(word, sense)
        record["forms"] += [
            {"form": f"{word}{index}", "tags": tags}
            for index, tags in enumerate(extra)
        ]
        variants.append(record)
    tree = {"name": "ety", "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*a"}}
    lemmas = [
        _listed(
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
        _listed(
            "byk",
            "Hash0005",
            etymology_templates=[
                {
                    "name": "etymon",
                    "args": {"1": "pl", "2": ":inh", "3": "sla-pro:*d"},
                }
            ],
        ),
        _listed(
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
        _listed(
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
        _listed(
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
        _listed(
            "dzik",
            "Hash0017",
            etymology_templates=[
                {"name": "dbt", "args": {"1": "pl", "2": "dz"}}
            ],
        ),
        # A node without a language.
        _listed(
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
        record = _form_record(word, sense, word[:-1])
        record["senses"][0]["categories"] = [{"name": name} for name in names]
        variants.append(record)
    lemmas.append(
        _listed(
            "bóbr",
            "Hash0021",
            etymology_templates=[{"name": "dbt", "args": {"1": "pl"}}],
        )
    )
    out, tables = _export_listed(tmp_path, [*variants, *lemmas])
    deferred = out / "deferred" / _SOURCE
    assert [
        (row["inflected_row"], row["defer_reason"])
        for row in _rows(deferred / "inflected_forms_alternatives.tsv")
    ] == [
        ("2", "multiple_alternatives"),
        ("2", "multiple_alternatives"),
        ("3", "alternative_with_other_tags"),
    ]
    assert [
        (row["record_row"], row["defer_reason"], row["defer_columns"])
        for row in _rows(deferred / "declinable_forms_alternatives.tsv")
    ] == [
        ("2", "multiple_alternatives", "record_row"),
        ("2", "multiple_alternatives", "record_row"),
        ("3", "alternative_with_other_tags", "tags"),
    ]
    split = tables["en.jsonl.gz"]["declinable_forms"]
    summary = split["deferred_elements"]["alternatives"]
    assert summary["columns"][0] == "record_row"
    kept = _rows(out / _SOURCE / "declinable_forms_alternatives.tsv")
    assert [(row["record_row"], list(row)) for row in kept] == [
        ("1", ["record_row", "form"])
    ]
    assert [
        (row["template_index"], row["defer_reason"])
        for row in _rows(deferred / "etymology_templates.tsv")
    ] == [
        ("1", "template_of_other_language"),
        ("2", "template_with_third_arg"),
        ("0", "multiple_templates"),
        ("1", "multiple_templates"),
        ("0", "template_with_second_arg"),
    ]
    assert [
        (row["record_row"], row["defer_reason"])
        for row in _rows(deferred / "etymology_nodes.tsv")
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
        for row in _rows(deferred / "etymology_links.tsv")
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
        row["display"] for row in _rows(out / _SOURCE / "etymology_links.tsv")
    ] == ['"volley"', '"dd"']
    # The template of a deferred node is not written either.
    assert [
        row["record_row"]
        for row in _rows(out / _SOURCE / "etymology_templates.tsv")
    ] == ["13"]
    raw = RawSource(out, _SOURCE, tables)
    cells = {
        json.loads(r.cells["word"]): r.cells for r in raw.records("records")
    }
    # Deferred templates add and lose nothing.
    assert json.loads(cells["wół"]["etymology_templates"]) == [tree]
    assert json.loads(cells["bóbr"]["etymology_templates"]) == [
        {"name": "dbt", "args": {"1": "pl"}}
    ]
    assert not cells["byk"].get("etymology_templates")
    assert not cells["osa"].get("etymology_templates")
    # No template is made of a node which is gone.
    assert not cells["lis"].get("etymology_templates")
    assert [
        (row["inflected_row"], row["category"], row["defer_reason"])
        for row in _rows(deferred / "inflected_forms_categories.tsv")
    ] == [
        ("4", '"A"', "multiple_categories"),
        ("4", '"B"', "multiple_categories"),
    ]
    assert [
        row["inflected_row"]
        for row in _rows(out / _SOURCE / "inflected_forms_categories.tsv")
    ] == ["1", "2", "3", "5"]
    forms = [r.cells.get("forms", "") for r in raw.records("inflected_forms")]
    assert [bool(cell) for cell in forms] == [True, False, False, False, False]


def test_dropped_columns_are_restored(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """The left out columns come back; another cell stops the writer."""
    records = [
        _form_record("kota", "Hash0001", "kot", ["alternative"]),
        _listed(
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
        _listed(
            "bóbr",
            "Hash0005",
            etymology_templates=[{"name": "dbt", "args": {"1": "pl"}}],
        )
    )
    adjective = _adjective_record("bity", "Hash0002")
    adjective["forms"].append({"form": "bit", "tags": ["alternative"]})
    records.append(adjective)

    def read(directory: Path) -> tuple[Path, list[dict[str, str]]]:
        out, tables = _export_listed(directory, records)
        raw = RawSource(out, _SOURCE, tables)
        return out, [
            dict(record.cells)
            for table in ("records", "inflected_forms", "declinable_forms")
            for record in raw.records(table)
        ]

    out, shortened = read(tmp_path / "listed")
    header = (out / _SOURCE / "records.tsv").read_text("utf-8")
    assert "forms.form" not in header.splitlines()[0].split("\t")
    templates = out / _SOURCE / "etymology_templates.tsv"
    assert templates.read_text("utf-8").splitlines()[0].split("\t") == [
        "record_row",
        "name",
    ]
    variants = out / _SOURCE / "declinable_forms_alternatives.tsv"
    assert "tags" not in variants.read_text("utf-8").splitlines()[0]
    request.getfixturevalue("unlisted")
    full = read(tmp_path / "full")[1]
    # The deferred template is the only difference.
    full[0]["etymology_templates"] = shortened[0]["etymology_templates"]
    assert full == shortened
    with ExitStack() as stack:
        writer = TableTsvWriter.open(
            stack, tmp_path / "t.tsv", ["a", "b"], {"a": "x"}
        )
        with pytest.raises(ValueError, match="leaves out 'a'"):
            writer.write_public(("y", "b"), None, sampled=False)
        files = TableFiles(
            tmp_path, _SOURCE, public=True, layout=cast("Any", None)
        )
        files.write_row(writer, ("x", "b"), (True, "b"))
    # The sample row keeps its source after the column leaves.
    sample = (tmp_path / "sample_t.tsv").read_text("utf-8")
    assert sample.splitlines() == ["b\tsources", f"b\t{_SOURCE}"]
