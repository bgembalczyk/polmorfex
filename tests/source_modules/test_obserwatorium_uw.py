"""Tests of the obserwatorium_uw source package."""

import json
from collections import Counter, defaultdict
from typing import TYPE_CHECKING

import pyarrow.parquet as pq
import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    join_cells,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.parsed_parquet import write_parquet
from polmorfex.pipeline.relations.functions import (
    entry_relations,
    record_batch_relations,
)
from polmorfex.pipeline.words.functions import record_batch
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import Analysis, Feature
from polmorfex.source_modules.obserwatorium_uw.adapter import uw
from polmorfex.source_modules.obserwatorium_uw.fetcher import (
    BOLD_RE,
    CLASS_ATTR_RE,
    DIV_TOKEN_RE,
    STRONG_RE,
    parse_uw_entry_page,
)
from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries
from tests.test_helpers import read, uw_cells

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.types import Counts, Detail, Facts, Key


def test_uw_takes_the_origin_from_tags(tmp_path: Path) -> None:
    """Single-word entries retain their origin in the word list view."""
    entries = read(
        "obserwatorium_uw",
        tmp_path,
        '{"headword": "preper", "tags": [{"label": "Pochodzenie angielskie"}'
        ', {"label": "Derywat prosty"}]}\n'
        '{"headword": "nowy rok, nowy ja", "tags": []}\n',
    )
    assert entries == [
        Entry("preper", "preper", qualifiers="neol.", origin="en")
    ]


def test_html_token_regexes_keep_positional_reads() -> None:
    """Token regexes keep positional reads after naming groups."""
    tokens = list(DIV_TOKEN_RE.finditer('<div class="x">a</DIV>'))
    assert [match.group(1) for match in tokens] == ["", "/"]
    assert [match.group(2) for match in tokens] == [' class="x"', ""]
    assert DIV_TOKEN_RE.sub(r"\1div\2", '<div id="z">') == 'div id="z"'
    class_match = CLASS_ATTR_RE.search('CLASS = "foo bar"')
    assert class_match is not None
    assert class_match.group(1) == "foo bar"
    assert CLASS_ATTR_RE.sub(r"'\1'", 'class="x"') == "'x'"


def test_bold_and_strong_regexes_keep_positional_reads() -> None:
    """Bold/strong regexes keep positional reads after naming groups."""
    bold = BOLD_RE.search("<b>text</b>")
    assert bold is not None
    assert bold.group(1) == "text"
    strong = STRONG_RE.search("<STRONG>text</STRONG>")
    assert strong is not None
    assert strong.group(1) == "text"
    assert BOLD_RE.sub(r"\1", "<b>text</b>") == "text"
    assert STRONG_RE.sub(r"[\1]", "<strong>a</strong>") == "[a]"


def test_uw_links_cross_references_and_variants(tmp_path: Path) -> None:
    """Fields of the entry and of its senses name other words."""
    entries = read(
        "obserwatorium_uw",
        tmp_path,
        '{"headword": "netoholizm", "tags": [{"label": "Jednostka ciągła"}],'
        ' "fields": [{"label": "Odsyłacze", "text":'
        ' "por. netoholik, netoholiczka (w zn. 1)"}], "senses": [{"fields":'
        ' [{"label": "Warianty", "text": "net-oholizm, Net Oholizm"}]}]}\n',
    )
    assert entries == [
        Entry(
            "netoholizm",
            "netoholizm",
            qualifiers="neol.",
            links=(
                ("netoholizm", "netoholik", "see_also"),
                ("netoholizm", "netoholiczka", "see_also"),
                ("netoholizm", "net-oholizm", "variant"),
            ),
        )
    ]


def test_uw_phrase_entries() -> None:
    """Phrase headwords retain lexical information without word keys."""
    phrases = ("hip hopolo", "weganizować się", "elektroniczna taca")
    rows = [
        {"word": phrase, "tags": "[]", "senses": "[]"} for phrase in phrases
    ]
    entries = [entry for row in rows for entry in uw(row)]
    assert len(entries) == len(phrases)
    for entry, phrase in zip(entries, phrases, strict=True):
        assert entry.form == entry.lemma == ""
        assert entry.analyses == (Analysis(form=phrase),)
        assert not entry.senses
        assert not list(entry_relations(entry))


def test_uw_phrase_rich_fields(tmp_path: Path) -> None:
    """Derivational notes and sense links survive normalization."""
    (entry,) = uw(
        {
            "word": "weganizować się",
            "tags": json.dumps([{"label": "Derywat prosty"}]),
            "fields": json.dumps(
                [
                    {
                        "label": "Informacja słowotwórcza",
                        "text": "od weganizm",
                    },
                    {
                        "label": "Informacja o pochodzeniu jednostki",
                        "text": "polski",
                    },
                ]
            ),
            "senses": json.dumps(
                [
                    {
                        "fields": [
                            {
                                "label": "Definicja",
                                "text": "przechodzić na weganizm",
                            },
                            {"label": "Odsyłacze", "text": "weganizm"},
                            {"label": "Warianty", "text": "weganizować"},
                        ]
                    }
                ]
            ),
        }
    )
    assert entry.fields == (Feature("Informacja słowotwórcza", "od weganizm"),)
    assert entry.labels == ("Derywat prosty",)
    etymology = entry.etymology
    assert etymology is not None
    assert etymology.text == "polski"
    assert entry.senses[0].glosses == ("przechodzić na weganizm",)
    assert [(r.word, r.other, r.relation) for r in entry.relations] == [
        ("weganizować się", "weganizm", "see_also"),
        ("weganizować się", "weganizować", "variant"),
    ]
    assert not list(entry_relations(entry))
    # Exercise the Arrow projections used by Stages 01 and 02.
    path = tmp_path / "entries.parquet"
    origin = {
        "source_file": "records.tsv",
        "source_table": "records",
        "source_row": "1",
        "source_field": "headword",
    }
    written = write_parquet(path, "obserwatorium_uw", [(entry, origin)])
    assert written.rows == 1
    facts: Facts = defaultdict(set)
    counts: Counts = Counter()
    keys: set[Key] = set()
    details: set[Detail] = set()
    for batch in pq.ParquetFile(path).iter_batches():
        record_batch(batch, "obserwatorium_uw", facts, counts)
        record_batch_relations(batch, keys, details)
    assert not facts
    assert not counts
    assert not keys


def test_observatory_fields_get_columns_by_label() -> None:
    """The text and html of each label are columns of their own."""
    lift = LIFTS["obserwatorium_uw"]
    fields = (
        '[{"label":"Wymowa","text":"t","html":"<p>t</p>"},'
        '{"label":"Hasło opublikowane","text":"d","html":"<p>d</p>"}]'
    )
    cells = uw_cells(fields)
    row = lift.split_cells(cells)
    # The texts of some labels are accepted, but not kept.
    assert "fields.Wymowa.text" not in row
    assert row["fields.Wymowa.html"] == '"<p>t</p>"'
    assert "fields.Hasło opublikowane.text" not in row
    assert "fields.Hasło opublikowane.html" not in row
    assert row["fields.Odsyłacze.text"] == ""
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["fields", "headword", "senses", "tags", "dataset"]
    back = json.loads(join_cells(row, names, summary)["fields"])
    # The order of the labels is the one of the columns.
    assert back == [{"label": "Wymowa", "html": "<p>t</p>"}]
    empty = lift.split_cells(uw_cells(""))
    assert join_cells(empty, names, summary)["fields"] == ""


def test_observatory_fields_that_cannot_come_back_are_refused() -> None:
    """A repeated or unknown label, or an unknown key, is refused."""
    lift = LIFTS["obserwatorium_uw"]
    for fields in (
        '[{"label":"Wymowa","text":"a"},{"label":"Wymowa","text":"b"}]',
        '[{"label":"Nieznana","text":"a"}]',
        '[{"label":"Wymowa","text":"a","extra":1}]',
        '[{"label":"Wymowa"}]',
        '[{"label":"Wymowa","text":null}]',
        "[]",
    ):
        with pytest.raises(ValueError, match="outside the columns"):
            lift.split_cells(uw_cells(fields))


def test_parse_uw_entry_page_matches_lifted_tables_schema() -> None:
    """UW parser emits only keys accepted by ``lifted_tables``."""
    page_html = (
        '<div class="entry">'
        '  <div class="entry-row"><div class="title">Hasło</div>'
        '    <div class="value"><b></b>'
        '      <div class="tags">'
        '        <img class="tag-icon" title="Jednostka ciągła"/>'
        "      </div></div></div>"
        '  <div class="definitions">'
        '    <div class="definition">'
        '      <div class="entry-row"><div class="title">Definicja</div>'
        '        <div class="value"><strong>dziaders</strong> to osoba.'
        '          <div class="tags">'
        '            <img class="tag-icon" title="Zanotowane w WSJP"/>'
        "          </div></div></div>"
        "    </div>"
        "  </div>"
        '  <div class="entry-row"><div class="title">Hasło zgłoszone</div>'
        '    <div class="value">1 czerwca 2021</div></div>'
        '  <div class="entry-row">'
        '    <div class="title">Informacja graficzna w Google</div>'
        '    <div class="value"><a href="https://google.pl">G</a></div>'
        "  </div>"
        "</div>"
    )
    record = parse_uw_entry_page(
        42,
        "https://obserwatoriumjezykowe.uw.edu.pl/hasla/dziaders/",
        page_html,
    )
    assert record is not None
    assert record["headword"] == "dziaders"
    assert record["headword_source"] == "definition_strong"
    assert record["tags"] == [{"label": "Jednostka ciągła"}]
    assert record["fields"] == [
        {"label": "Hasło zgłoszone", "text": "1 czerwca 2021"}
    ]
    assert record["senses"] == [
        {
            "fields": [
                {
                    "label": "Definicja",
                    "text": "dziaders to osoba.",
                    "html": "<strong>dziaders</strong> to osoba.",
                }
            ],
            "tags": [{"label": "Zanotowane w WSJP"}],
        }
    ]
    raw_cells = {
        key: (
            json.dumps(val, ensure_ascii=False)
            if isinstance(val, (list, dict))
            else str(val)
        )
        for key, val in record.items()
    }
    lifted = LIFTS["obserwatorium_uw"].split_cells(raw_cells)
    assert lifted["headword"] == "dziaders"
    entries = list(uw_entries(record))
    assert len(entries) == 1
    assert entries[0].form == "dziaders"
