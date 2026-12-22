"""Tests for the tabular copy of Stage 00a in Stage 00b."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.pipeline.ccpl_table import (
    COLUMNS,
    build_token,
    split_record,
    split_token,
)
from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    join_cells,
    lift_of,
    lifted_columns,
    original_columns,
    splitter,
)
from polmorfex.pipeline.sense_id import (
    expand_row_values,
    split_id_columns_for,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import (
    RawSource,
    extract_words,
    read_raw_records,
)
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path

SENTENCE = "Kot, @Konto Foo-bar."


def write_raw(root: Path, rows: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of the 8tags source."""
    path = root / "8tags" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    (root / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "8tags": {
                        "train.jsonl": {
                            "records": {
                                "path": path.relative_to(root).as_posix(),
                                "columns": ["label", "sentence", "dataset"],
                                "json_columns": ["label", "sentence"],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )


def export(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Run Stage 00b over ``rows`` and return its output directory."""
    sources = tmp_path / "sources"
    write_manifest(sources / "texts" / "8tags", ["train.jsonl"], "git")
    raw = tmp_path / "raw"
    write_raw(raw, rows)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("8tags",),
        )
    )
    return result.summary_path.parent


def test_every_record_and_cell_is_kept(tmp_path: Path) -> None:
    """One row per record, with the cells exactly as 00a has them."""
    rows: list[dict[str, Any]] = [
        {"label": 4, "sentence": SENTENCE, "dataset": "8tags"},
        {"label": None, "sentence": "a\tb\n", "dataset": "8tags"},
        {"dataset": "8tags"},
    ]
    directory = export(tmp_path, rows)
    table = directory / "8tags" / "records.tsv"
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    assert header.split("\t") == ["label", "sentence", "dataset"]
    assert len(lines) == len(rows)
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    entry = summary["tables"]["8tags"]["train.jsonl"]["records"]
    assert entry["rows"] == len(rows)
    assert entry["columns"] == ["label", "sentence", "dataset"]
    assert entry["json_columns"] == ["label", "sentence"]
    # The same records come back from the table as from Stage 00a.
    raw_entry = {
        "columns": ["label", "sentence", "dataset"],
        "json_columns": ["label", "sentence"],
    }
    original = list(
        read_raw_records(
            tmp_path / "raw" / "8tags" / "records.jsonl",
            "train.jsonl",
            "records",
            raw_entry,
        )
    )
    copied = list(read_raw_records(table, "train.jsonl", "records", entry))
    assert copied == original
    assert [row.cells["label"] for row in copied] == ["4", "null", ""]
    assert (directory / "8tags" / "sample_records.tsv").is_file()


def test_words_are_found_from_the_copied_table(tmp_path: Path) -> None:
    """Stage 00c extracts the tokens of the text with their spans."""
    directory = export(
        tmp_path, [{"label": 4, "sentence": SENTENCE, "dataset": "8tags"}]
    )
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    table = extract_words(
        RawSource(directory, "8tags", summary["tables"]["8tags"]), scratch
    )
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    rows = [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]
    assert [row["word"] for row in rows] == [
        "Kot",
        ",",
        "@Konto",
        "Foo-bar",
        ".",
    ]
    assert all(
        row["label"] == "4" and row["source_row"] == "1" for row in rows
    )
    assert all(
        SENTENCE[int(row["start"]) : int(row["end"])] == row["word"]
        for row in rows
    )


def test_jsonl_records_preserve_null_and_missing_cells(tmp_path: Path) -> None:
    """Restore empty cells for missing keys and retain JSON nulls."""
    path = tmp_path / "records.jsonl"
    path.write_text(
        '{"word":null,"dataset":"kaikki_enwiktionary"}\n', encoding="utf-8"
    )
    row = next(
        read_raw_records(
            path,
            "dump.jsonl",
            "records",
            {
                "columns": ["word", "pos", "dataset"],
                "json_columns": ["word", "pos"],
            },
        )
    )
    assert row.cells == {
        "word": "null",
        "pos": "",
        "dataset": "kaikki_enwiktionary",
    }


def write_files(root: Path, files: dict[str, list[str]]) -> None:
    """Write a Stage 00a export of 8tags with several files."""
    tables = {}
    for name, columns in files.items():
        path = root / "8tags" / name / "records.jsonl"
        path.parent.mkdir(parents=True)
        row = {column: f"{name}-{column}" for column in columns}
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        tables[name] = {
            "records": {
                "path": path.relative_to(root).as_posix(),
                "columns": columns,
                "json_columns": [],
            }
        }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"8tags": tables}}), encoding="utf-8"
    )


def export_files(tmp_path: Path, files: dict[str, list[str]]) -> Path:
    """Run Stage 00b over several files of 8tags."""
    sources = tmp_path / "sources"
    write_manifest(sources / "texts" / "8tags", list(files), "git")
    write_files(tmp_path / "raw", files)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=tmp_path / "words",
        )
    )
    return result.summary_path.parent


def test_files_with_the_same_columns_share_one_table(tmp_path: Path) -> None:
    """Rows of both files go to one table, one file after the other."""
    columns = ["sentence", "dataset"]
    directory = export_files(
        tmp_path, {"a.jsonl": columns, "b.jsonl": columns}
    )
    assert sorted(path.name for path in (directory / "8tags").iterdir()) == [
        "records.tsv",
        "sample_records.tsv",
    ]
    header, *lines = (
        (directory / "8tags" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert header.split("\t") == columns
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    assert list(summary["tables"]["8tags"]) == ["8tags"]
    table = summary["tables"]["8tags"]["8tags"]["records"]
    assert table["rows"] == len(lines)
    assert table["columns"] == columns
    records = list(
        read_raw_records(directory / table["path"], "8tags", "records", table)
    )
    assert [(row.file, row.number) for row in records] == [
        ("8tags", 1),
        ("8tags", 2),
    ]


def test_files_with_different_columns_keep_their_own_tables(
    tmp_path: Path,
) -> None:
    """A table is shared only when the columns agree."""
    directory = export_files(
        tmp_path,
        {"a.jsonl": ["sentence", "dataset"], "b.jsonl": ["text", "dataset"]},
    )
    assert (directory / "8tags" / "a.jsonl" / "records.tsv").is_file()
    assert (directory / "8tags" / "b.jsonl" / "records.tsv").is_file()


def test_ccpl_sentence_is_spread_over_columns_by_tag() -> None:
    """Each tag under the sentence gets a column; ``ns`` gets places."""
    token = {"tag": "tok", "children": [{"tag": "orth", "text": "a"}]}
    record = {
        "tag": "sentence",
        "attributes": {"id": "sent1"},
        "text": "\n ",
        "tail": "\n",
        "children": [
            token,
            {"tag": "ns", "tail": "\n"},
            token,
            {"tag": "ns"},
            token,
        ],
    }
    row = split_record(
        {
            "member": "a/1.ann.xml",
            "layer": "ccl",
            "node_path": "0/0/0",
            "tag": "sentence",
            "id": "sent1",
            "record": json.dumps(record),
            "dataset": "ccpl",
        }
    )
    assert list(row) == list(COLUMNS)
    assert "id" not in row
    assert row["orth"] == '["a","a","a"]'
    assert row["lex.base"] == "[[],[],[]]"
    assert "ann.chan" not in row
    assert json.loads(row["ns"]) == [0, 1]
    assert not {"chunk", "parse_error", "raw_xml"} & row.keys()


FULL_TOKEN = {
    "tag": "tok",
    "text": "\n ",
    "tail": "\n",
    "children": [
        {"tag": "orth", "text": "Ala", "tail": "\n "},
        {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "tail": "\n",
            "children": [
                {"tag": "base", "text": "Ala"},
                {"tag": "ctag", "text": "subst:sg:nom:f"},
            ],
        },
        {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "children": [
                {"tag": "base", "text": "ala"},
                {"tag": "ctag", "text": "xxx"},
            ],
        },
        {"tag": "ann", "attributes": {"chan": "chan_one"}, "text": "1"},
        {
            "tag": "ann",
            "attributes": {"chan": "chan_two", "head": "1"},
            "text": "2",
            "tail": "\n",
        },
    ],
}


def test_ccpl_token_content_gets_columns_and_comes_back() -> None:
    """The form, analyses and names of a token are lists and values."""
    columns = split_token(FULL_TOKEN)
    assert columns == {
        "orth": "Ala",
        "lex.base": ["Ala", "ala"],
        "lex.ctag": ["subst:sg:nom:f", "xxx"],
        "segments.orth": [],
        "segments.lex.base": [],
        "segments.lex.ctag": [],
        "segments.ns": [],
    }
    cells = {name: json.dumps(value) for name, value in columns.items()}
    back = build_token(cells)
    # The ``ann`` elements and the white space are not kept.
    assert [c["tag"] for c in back["children"]] == ["orth", "lex", "lex"]
    assert split_token(back) == columns


@pytest.mark.parametrize(
    "children",
    [
        [{"tag": "lex", "attributes": {"disamb": "1"}, "children": []}],
        [{"tag": "orth", "text": "a"}, {"tag": "x"}],
        [
            {"tag": "orth", "text": "a"},
            {"tag": "ann", "attributes": {"chan": "c"}, "text": "0"},
            {
                "tag": "lex",
                "attributes": {"disamb": "1"},
                "children": [
                    {"tag": "base", "text": "a"},
                    {"tag": "ctag", "text": "b"},
                ],
            },
        ],
        [
            {"tag": "orth", "text": "a"},
            {
                "tag": "lex",
                "attributes": {"disamb": "0"},
                "children": [
                    {"tag": "base", "text": "a"},
                    {"tag": "ctag", "text": "b"},
                ],
            },
        ],
        [{"tag": "orth", "text": "a", "tail": "x"}],
    ],
)
def test_ccpl_token_content_that_would_be_lost_is_refused(
    children: list[dict[str, Any]],
) -> None:
    """Another order, tag, ``disamb`` or text is an error."""
    with pytest.raises(ValueError, match="outside the columns"):
        split_token({"tag": "tok", "children": children})


def test_ccpl_broken_document_without_tokens_has_no_cells() -> None:
    """A document that is not XML and has no ``tok`` is empty."""
    record = {"parse_error": "mismatched tag", "raw_xml": "<sentence>"}
    row = split_record(
        {
            "member": "a/1.ann.xml",
            "layer": "ccl",
            "node_path": "",
            "tag": "",
            "id": "",
            "record": json.dumps(record),
            "dataset": "ccpl",
        }
    )
    assert row["orth"] == row["lex.base"] == row["ns"] == ""


def test_ccpl_content_outside_the_columns_is_refused() -> None:
    """A tag without a column is an error, not a lost element."""
    record = {"tag": "sentence", "children": [{"tag": "unknown"}]}
    with pytest.raises(ValueError, match="outside the columns"):
        split_record(
            {
                "id": "",
                "record": json.dumps(record),
                "dataset": "ccpl",
            }
        )


def kaikki_cells() -> dict[str, str]:
    """Return the cells of a Stage 00a row of the English Wiktionary."""
    forms = [
        {"form": "kota", "tags": ["genitive"], "source": "declension"},
        {"form": "kot"},
    ]
    return {
        "forms": json.dumps(forms, separators=(",", ":")),
        "lang": '"Polish"',
        "lang_code": '"pl"',
        "senses": "",
        "sounds": "[]",
        "word": '"kot"',
        "wikipedia": '["Kot"]',
        "dataset": "kaikki_enwiktionary",
    }


def test_kaikki_keys_become_columns_of_values() -> None:
    """Each key of a list of objects gets a column of its values."""
    cells = kaikki_cells()
    columns = LIFTS["kaikki_enwiktionary"].columns_of(list(cells))
    assert "lang" not in columns
    assert "wikipedia" not in columns
    assert columns[:3] == ["forms.form", "forms.source", "forms.tags"]
    row = splitter("kaikki_enwiktionary")(cells)
    assert list(row) == columns
    assert json.loads(row["forms.form"]) == ["kota", "kot"]
    assert json.loads(row["forms.source"]) == ["declension", None]
    assert json.loads(row["forms.tags"]) == [["genitive"], None]
    assert "senses.glosses" not in row
    assert row["senses.tags"] == ""
    assert "sounds.ipa" not in row
    assert row["word"] == '"kot"'


def test_kaikki_columns_join_back_to_the_lists_of_objects() -> None:
    """The records come back, except for the order of their keys."""
    lift = LIFTS["kaikki_enwiktionary"]
    cells = kaikki_cells()
    row = lift.split_cells(cells)
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["forms", "senses", "word", "dataset"]
    back = join_cells(row, names, summary)
    assert json.loads(back["forms"]) == json.loads(cells["forms"])
    assert back["senses"] == ""
    assert back["word"] == cells["word"]


def test_object_with_an_unknown_key_or_null_is_refused() -> None:
    """A key without a column, or a null, would not come back."""
    for forms in ('[{"form":"a","unknown":1}]', '[{"form":null}]'):
        cells = kaikki_cells() | {"forms": forms}
        with pytest.raises(ValueError, match="outside the columns"):
            splitter("kaikki_enwiktionary")(cells)


KORBA_RECORD = (
    '{"tag":"seg","attributes":{"{http://www.w3.org/XML/1998/namespace}id"'
    ':"x","corresp":"t#a"},"text":"\\n","tail":"\\n","children":'
    '[{"tag":"w","text":"kot","tail":"\\n"},{"tag":"w","attributes":'
    '{"a":"b"}}]}'
)


def korba_cells(
    member: str, layer: str, record: str = KORBA_RECORD
) -> dict[str, str]:
    """Return the cells of a Stage 00a KORBA row."""
    return {
        "member": member,
        "layer": layer,
        "node_path": "0/1",
        "tag": "seg",
        "id": "x",
        "record": record,
        "dataset": "korba",
    }


def test_korba_record_keys_become_columns_and_come_back() -> None:
    """The keys of a record, its attributes and children get columns."""
    lift = LIFTS["korba"]
    cells = korba_cells("TEI/a/ann_morphosyntax.xml", "ann_morphosyntax.xml")
    row = splitter("korba")(cells)
    xml_id = "{http://www.w3.org/XML/1998/namespace}id"
    assert list(row)[:3] == ["member", "layer", "id"]
    assert row["member"] == "TEI/a/ann_morphosyntax.xml"
    assert row["layer"] == "ann_morphosyntax.xml"
    assert not {"node_path", "tag", "record"} & row.keys()
    assert not {"record.tag", "record.text", "record.tail"} & row.keys()
    assert row[f"record.attributes.{xml_id}"] == '"x"'
    assert row["record.attributes.corresp"] == '"t#a"'
    assert row["record.attributes.n"] == ""
    assert row["record.children.tag"] == '["w","w"]'
    assert row["record.children.text"] == '["kot",null]'
    assert row["record.children.attributes"] == '[null,{"a":"b"}]'
    assert row["record.children.children"] == "[null,null]"
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["member", "layer", "id", "record", "dataset"]
    back = json.loads(join_cells(row, names, summary)["record"])
    # The record's own tag, text and tail are not kept.
    assert back == {
        key: value
        for key, value in json.loads(KORBA_RECORD).items()
        if key not in {"tag", "text", "tail"}
    }


def test_korba_record_without_children_comes_back_without() -> None:
    """Missing children and an empty list stay different."""
    lift = LIFTS["korba"]
    summary = lift.describe(list(korba_cells("m", "l")))
    for children, cell in (("", ""), (',"children":[]', "[]")):
        record = '{"tag":"ab","attributes":{"n":"1"}' + children + "}"
        row = splitter("korba")(korba_cells("m/x", "text.xml", record))
        assert row["record.children.tag"] == cell
        names = original_columns(list(row), lifted_columns(summary))
        back = json.loads(join_cells(row, names, summary)["record"])
        assert back == {"attributes": {"n": "1"}} | (
            {"children": []} if children else {}
        )


def test_korba_record_without_attributes_comes_back_without() -> None:
    """A record without attributes has empty attribute columns."""
    lift = LIFTS["korba"]
    cells = korba_cells("m/a", "text.xml", '{"tag":"ab","children":[]}')
    row = splitter("korba")(cells)
    assert row["record.attributes.corresp"] == ""
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    back = json.loads(join_cells(row, names, summary)["record"])
    assert back == {"children": []}


def test_korba_record_with_other_keys_is_refused() -> None:
    """A key of the record that is not kept or skipped is refused."""
    record = '{"tag":"seg","attributes":{},"extra":1}'
    with pytest.raises(ValueError, match="outside the columns"):
        splitter("korba")(korba_cells("m/a", "text.xml", record))


def unisegments_cells(feats: str) -> dict[str, str]:
    """Return the cells of a Stage 00a UniSegments row."""
    payload = json.dumps(
        {
            "PPM": "7.1",
            "UD_feats": feats,
            "annot_name": "x",
            "segmentation": [{"span": [0, 1]}],
        }
    )
    return {
        "form": "ab",
        "annotation_json": payload.replace('"', '\\"'),
        "dataset": "unisegments_metamorphosis",
    }


def test_unisegments_annotation_keys_become_columns_and_come_back() -> None:
    """The keys of the annotation and its features get columns."""
    lift = LIFTS["unisegments_metamorphosis"]
    cells = unisegments_cells("Case=Nom|Number=Sing")
    row = lift.split_cells(cells)
    assert not {"annotation_json.PPM", "annotation_json.annot_name"} & {*row}
    assert row["annotation_json.UD_feats.Case"] == '["Nom"]'
    assert row["annotation_json.UD_feats.Number"] == '["Sing"]'
    assert row["annotation_json.UD_feats.Gender"] == "[null]"
    assert json.loads(row["annotation_json.segmentation.span"]) == [[0, 1]]
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["form", "annotation_json", "dataset"]
    back = join_cells(row, names, summary)
    # The dropped PPM and annot_name do not come back.
    assert json.loads(back["annotation_json"].replace('\\"', '"')) == {
        "UD_feats": "Case=Nom|Number=Sing",
        "segmentation": [{"span": [0, 1]}],
    }
    empty = lift.split_cells(cells | {"annotation_json": "{}"})
    assert join_cells(empty, names, summary)["annotation_json"] == "{}"
    with pytest.raises(ValueError, match="outside the columns"):
        lift.split_cells(cells | {"annotation_json": "not json"})


def test_unisegments_features_of_several_tokens_come_back() -> None:
    """Groups of features, also empty ones, keep their order."""
    lift = LIFTS["unisegments_metamorphosis"]
    summary = lift.describe(["form", "annotation_json", "dataset"])
    names = ["form", "annotation_json", "dataset"]
    for feats in (
        "",
        "Aspect=Imp|Number=Sing||Number=Plur",
        "Aspect=Imp||||Clitic=Yes|Number=Sing",
    ):
        row = lift.split_cells(unisegments_cells(feats))
        back = join_cells(row, names, summary)["annotation_json"]
        assert json.loads(back.replace('\\"', '"'))["UD_feats"] == feats
    row = lift.split_cells(unisegments_cells("Aspect=Imp||Number=Plur"))
    assert row["annotation_json.UD_feats.Aspect"] == '["Imp",null]'
    assert row["annotation_json.UD_feats.Number"] == '[null,"Plur"]'


def test_unisegments_features_that_cannot_come_back_are_refused() -> None:
    """Unknown, repeated or unordered features are refused."""
    lift = LIFTS["unisegments_metamorphosis"]
    for feats in (
        "Unknown=1",
        "Case=Nom|Case=Gen",
        "Number=Sing|Case=Nom",
        "Case",
        "Case=",
        "Case=Nom|||Number=Sing",
    ):
        with pytest.raises(ValueError, match="outside the columns"):
            lift.split_cells(unisegments_cells(feats))


def test_dropped_columns_are_not_in_the_tables() -> None:
    """The columns of the other reshaped sources are gone."""
    nkjp = ["tokens", "nkjp_ids", "nkjp_text", "split", "dataset"]
    assert LIFTS["nkjp1m"].columns_of(nkjp) == ["tokens", "dataset"]
    uw = ["fields", "headword", "id", "senses", "tags", "url", "dataset"]
    columns = LIFTS["obserwatorium_uw"].columns_of(uw)
    assert columns[:3] == [
        "fields.Odsyłacze.text",
        "fields.Odsyłacze.html",
        "fields.Informacje dodatkowe.text",
    ]
    assert "fields.Hasło opublikowane.html" not in columns
    assert "fields.Aktualizacja hasła.html" not in columns
    assert "fields.Odsyłacze.text" in columns
    assert "fields.Wymowa.text" not in columns
    assert columns[-7:] == [
        "headword",
        "senses.tags.label",
        "senses.fields.label",
        "senses.fields.text",
        "senses.fields.html",
        "tags.label",
        "dataset",
    ]
    assert len(columns) == 2 * 22 - 11 - 6 + 7


def uw_cells(fields: str) -> dict[str, str]:
    """Return the cells of a Stage 00a Observatory row."""
    return {
        "fields": fields,
        "headword": '"a"',
        "senses": "[]",
        "tags": "[]",
        "dataset": "obserwatorium_uw",
    }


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


def test_kaikki_keys_stage_00c_does_not_read_are_not_kept() -> None:
    """Skipped keys are accepted, and dropped lists are not read."""
    lift = LIFTS["kaikki_enwiktionary"]
    cells = kaikki_cells() | {
        "synonyms": '[{"word":"kotek","source":"x","english":"cat"}]',
        "derived": '[{"word":"kotka","sense":"x","english":"cat"}]',
        "meronyms": '[{"word":"łapa"}]',
        "sounds": '[{"ipa":"/kɔt/"}]',
        "related": '[{"word":"kotek","sense":"x","roman":"y"}]',
    }
    columns = lift.columns_of(list(cells))
    assert not any(name.startswith("synonyms") for name in columns)
    assert "derived.word" in columns
    # The sense of a related word is read, to tell which sense it is of.
    assert "derived.sense" in columns
    assert "related.sense" in columns
    assert "derived.english" not in columns
    assert "related.word" in columns
    assert not any(name.startswith(("meronyms", "sounds")) for name in columns)
    row = lift.split_cells(cells)
    assert json.loads(row["derived.word"]) == ["kotka"]
    assert json.loads(row["derived.sense"]) == ["x"]
    assert json.loads(row["related.word"]) == ["kotek"]
    assert list(row) == columns
    unknown = cells | {"derived": '[{"word":"a","unknown":1}]'}
    with pytest.raises(ValueError, match="outside the columns"):
        lift.split_cells(unknown)


DC = "{https://globalwordnet.github.io/schemas/dc/}"
ENTRY: dict[str, Any] = {
    "tag": "LexicalEntry",
    "attributes": {"id": "e-1"},
    "text": "\n",
    "children": [
        {"tag": "Lemma", "attributes": {"writtenForm": "kot"}, "tail": "\n"},
        {
            "tag": "Sense",
            "attributes": {"id": "s-1", "synset": "y-1"},
            "children": [
                {
                    "tag": "SenseRelation",
                    "attributes": {
                        "target": "s-2",
                        "relType": "diminutive",
                        f"{DC}type": "derivation",
                    },
                },
                {"tag": "Example", "text": "Kot śpi."},
            ],
        },
        {"tag": "Sense", "attributes": {"id": "s-3", "synset": "y-2"}},
    ],
}
SYNSET: dict[str, Any] = {
    "tag": "Synset",
    "attributes": {"id": "y-1", "ili": "i1", "partOfSpeech": "n"},
    "children": [
        {"tag": "Definition", "text": "zwierzę. "},
        {
            "tag": "SynsetRelation",
            "attributes": {"target": "y-2", "relType": "hypernym"},
        },
    ],
}


def test_plwordnet_entry_keys_become_columns_and_come_back() -> None:
    """The senses and their relations get columns, level by level."""
    lift = lift_of("plwordnet", "plwordnet/lexical_entries.jsonl")
    cells = {
        "lexicon": "plwn",
        "id": "e-1",
        "written_form": "kot",
        "record": json.dumps(ENTRY),
    }
    row = splitter("plwordnet", "plwordnet/lexical_entries.jsonl")(cells)
    assert "lexicon" not in row
    assert not {"record", "record.tag", "record.attributes.id"} & row.keys()
    assert row["record.children.tag"] == '["Lemma","Sense","Sense"]'
    assert row["record.children.attributes.id"] == '[null,"s-1","s-3"]'
    assert row["record.children.children.tag"] == (
        '[null,["SenseRelation","Example"],null]'
    )
    assert row["record.children.children.attributes.relType"] == (
        '[null,["diminutive",null],null]'
    )
    assert row[f"record.children.children.attributes.{DC}type"] == (
        '[null,["derivation",null],null]'
    )
    assert row["record.children.children.text"] == (
        '[null,[null,"Kot śpi."],null]'
    )
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["id", "written_form", "record"]
    back = json.loads(join_cells(row, names, summary)["record"])
    # Neither the tag of the entry, its attributes, the whitespace, nor
    # the attributes of the lemma (already in ``written_form``) stay.
    assert back == {
        "children": [
            {"tag": "Lemma"},
            ENTRY["children"][1],
            ENTRY["children"][2],
        ]
    }


def test_plwordnet_synset_keys_become_columns_and_come_back() -> None:
    """A definition has no attributes, which is not a relation."""
    lift = lift_of("plwordnet", "plwordnet/synsets.jsonl")
    cells = {"lexicon": "plwn", "id": "y-1", "record": json.dumps(SYNSET)}
    row = splitter("plwordnet", "plwordnet/synsets.jsonl")(cells)
    assert "lexicon" not in row
    assert row["record.attributes.ili"] == '"i1"'
    assert row["record.attributes.partOfSpeech"] == '"n"'
    assert row["record.children.tag"] == '["Definition","SynsetRelation"]'
    assert row["record.children.text"] == '["zwierzę. ",null]'
    assert row["record.children.attributes.relType"] == '[null,"hypernym"]'
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    back = json.loads(join_cells(row, names, summary)["record"])
    assert back == {
        "attributes": {"ili": "i1", "partOfSpeech": "n"},
        "children": SYNSET["children"],
    }
    bare = splitter("plwordnet", "plwordnet/synsets.jsonl")(
        {
            **cells,
            "record": json.dumps(
                {
                    "tag": "Synset",
                    "attributes": {
                        "id": "y-1",
                        "ili": "i1",
                        "partOfSpeech": "n",
                    },
                }
            ),
        }
    )
    assert bare["record.children.tag"] == ""
    back = json.loads(join_cells(bare, names, summary)["record"])
    assert "children" not in back


def test_plwordnet_tables_do_not_share_columns() -> None:
    """Each table has only the columns of its own elements."""
    entries = lift_of("plwordnet", "x/lexical_entries.jsonl")
    synsets = lift_of("plwordnet", "x/synsets.jsonl")
    assert entries is not synsets
    assert "record.attributes.ili" not in entries.columns_of(["record"])
    assert "record.children.children.tag" not in synsets.columns_of(["record"])


def test_00b_sample_does_not_duplicate_dataset_with_sources(
    tmp_path: Path,
) -> None:
    """Samples keep ``dataset`` and omit redundant ``sources``."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    write_manifest(
        sources / "lexical" / "wiktionary_prefixes", ["prefixes.tsv"], "git"
    )
    raw = tmp_path / "raw"
    sgjp_path = raw / "sgjp" / "records.jsonl"
    sgjp_path.parent.mkdir(parents=True)
    sgjp_path.write_text(
        json.dumps({"form": "kota", "lemma": "kot", "dataset": "sgjp"}) + "\n",
        encoding="utf-8",
    )
    pref_path = raw / "wiktionary_prefixes" / "records.jsonl"
    pref_path.parent.mkdir(parents=True)
    pref_path.write_text(
        json.dumps(
            {
                "prefix": "a",
                "sources": "en,pl",
                "dataset": "wiktionary_prefixes",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "sgjp": {
                        "sgjp.tab": {
                            "records": {
                                "path": "sgjp/records.jsonl",
                                "columns": ["form", "lemma", "dataset"],
                                "json_columns": [],
                            }
                        }
                    },
                    "wiktionary_prefixes": {
                        "prefixes.tsv": {
                            "records": {
                                "path": "wiktionary_prefixes/records.jsonl",
                                "columns": ["prefix", "sources", "dataset"],
                                "json_columns": [],
                            }
                        }
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp", "wiktionary_prefixes"),
        )
    )
    sgjp_lines = (
        (out / "sgjp" / "sample_records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert sgjp_lines == [
        "form\tlemma\thomonym\tdataset",
        "kota\tkot\t\tsgjp",
    ]
    pref_lines = (
        (out / "wiktionary_prefixes" / "sample_records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert pref_lines == [
        "prefix\tsources",
        "a\ten,pl",
    ]
    out_summary = load_yaml((out / "SUMMARY.yaml").read_text(encoding="utf-8"))
    sgjp_meta = out_summary["tables"]["sgjp"]["sgjp.tab"]["records"]
    assert sgjp_meta["json_columns"] == []
    assert sgjp_meta["split_id_columns"] == {
        "lemma": {
            "columns": ["lemma", "homonym"],
            "separator": ":",
            "optional_parts": ["homonym"],
            "json_encoded": False,
        }
    }
    pref_meta = out_summary["tables"]["wiktionary_prefixes"]["prefixes.tsv"][
        "records"
    ]
    assert pref_meta["constant_columns"] == {"dataset": "wiktionary_prefixes"}


def test_sgjp_lemma_split_round_trip_and_errors(tmp_path: Path) -> None:
    """SGJP splits ``lemma:homonym`` and rejects malformed colons."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    raw = tmp_path / "raw"
    sgjp_path = raw / "sgjp" / "records.jsonl"
    sgjp_path.parent.mkdir(parents=True)
    rows = [
        {"form": "kota", "lemma": "kot", "tag": "subst", "dataset": "sgjp"},
        {
            "form": "Abakanowicza",
            "lemma": "Abakanowicz:Sm1",
            "tag": "subst",
            "dataset": "sgjp",
        },
        {
            "form": "zrobi",
            "lemma": "zrobić:Vp~sę",
            "tag": "fin",
            "dataset": "sgjp",
        },
    ]
    sgjp_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "sgjp": {
                        "sgjp.tab": {
                            "records": {
                                "path": "sgjp/records.jsonl",
                                "columns": [
                                    "form",
                                    "lemma",
                                    "tag",
                                    "dataset",
                                ],
                                "json_columns": [],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp",),
        )
    )
    lines = (
        (out / "sgjp" / "records.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert lines == [
        "form\tlemma\thomonym\ttag\tdataset",
        "kota\tkot\t\tsubst\tsgjp",
        "Abakanowicza\tAbakanowicz\tSm1\tsubst\tsgjp",
        "zrobi\tzrobić\tVp~sę\tfin\tsgjp",
    ]
    out_summary = load_yaml((out / "SUMMARY.yaml").read_text(encoding="utf-8"))
    sgjp_tables = out_summary["tables"]["sgjp"]
    restored = list(RawSource(out, "sgjp", sgjp_tables).records("records"))
    assert [r.cells["lemma"] for r in restored] == [
        "kot",
        "Abakanowicz:Sm1",
        "zrobić:Vp~sę",
    ]
    assert all("homonym" not in r.cells for r in restored)

    specs = split_id_columns_for("sgjp", ["form", "lemma"])
    for bad in (":Sm1", "kot:", "a:b:c"):
        with pytest.raises(ValueError, match="lemma"):
            expand_row_values(
                ["form", "lemma"], {"form": "x", "lemma": bad}, specs
            )
