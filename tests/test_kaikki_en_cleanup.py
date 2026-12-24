"""Tests of the Stage 00b cleanup of ``kaikki_enwiktionary``."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.etymology_cleanup import (
    EtymologyNode,
    extract_etymology_links,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    kaikki_en_deferral_hit,
    paradigm_mismatch,
    paradigm_summary,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource
from tests.test_helpers import (
    load_yaml_mapping,
    write_raw_jsonl,
)
from tests.test_helpers import singleton_lists_write_manifest as write_manifest

if TYPE_CHECKING:
    from pathlib import Path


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
                "dataset": "kaikki_enwiktionary",
            }
        ],
        json_columns=["word", "pos", "etymology_links"],
    )
    out = tmp_path / "00b"
    export_source_words(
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
