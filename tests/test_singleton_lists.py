"""Tests of Stage 00b singleton-list cell and row helpers."""

import pytest

from polmorfex.pipeline.etymology_cleanup import (
    LANG_PREFIX_RE,
)
from polmorfex.pipeline.pl_cleanup import (
    QUAL_PREFIX_RE,
    SAFE_SLASH_RE,
)
from polmorfex.pipeline.singleton_lists import (
    UnwrappedRow,
    cell_has_non_null,
    cell_has_value,
    collapse_uniform_cell,
    fill_json_shape,
    missing_required_hits,
    rewrap_cell,
    sparse_hits,
    unwrap_cell,
)
from tests.helpers import TWO


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('["kot"]', '"kot"'),
        ("[42]", "42"),
        ("[true]", "true"),
        ('[{"1":"m-in"}]', '{"1":"m-in"}'),
        ('[["noun","masculine"]]', '["noun","masculine"]'),
        ("[null]", "null"),
        ("[]", "[]"),
        ("", ""),
    ],
)
def test_unwrap_and_rewrap_cell_preserves_types(
    before: str, after: str
) -> None:
    """Unwrapping removes the outer list and round-trips cleanly."""
    unwrapped, is_multi = unwrap_cell(before)
    assert unwrapped == after
    assert not is_multi
    assert rewrap_cell(unwrapped) == before


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('[["cat"]]', '"cat"'),
        ("[null]", "null"),
        ("[[]]", "[]"),
        ("[]", "[]"),
        ("", ""),
    ],
)
def test_unwrap_and_rewrap_cell_nested_depth(before: str, after: str) -> None:
    """Nested unwrapping peels two list levels while keeping null."""
    unwrapped, is_multi = unwrap_cell(before, depth=TWO)
    assert unwrapped == after
    assert not is_multi
    if before != "[[]]":
        assert rewrap_cell(unwrapped, depth=TWO) == before


def test_unwrap_cell_flags_multi_element_and_rejects_non_list() -> None:
    """Multi-element lists stay intact and trigger deferral."""
    cell = '["a","b"]'
    assert unwrap_cell(cell) == (cell, True)
    nested_multi = '[["a","b"]]'
    assert unwrap_cell(nested_multi, depth=TWO) == (nested_multi, True)
    with pytest.raises(TypeError, match="JSON list"):
        unwrap_cell('{"a":1}')


def test_unwrap_row_preserves_all_original_columns_when_deferred() -> None:
    """Deferred rows keep original values even in singleton columns."""
    row = {
        "a": '["one"]',
        "b": '["x","y"]',
        "c": "[1,2]",
        "other": "keep",
    }
    processed, multi = UnwrappedRow.unwrap_row(row, ("a", "b", "c"))
    assert processed == row
    assert multi == ("b", "c")


def test_cell_has_non_null_and_sparse_hits() -> None:
    """Trigger only on cells with at least one non-null element."""
    assert not cell_has_non_null("")
    assert not cell_has_non_null("null")
    assert not cell_has_non_null("[]")
    assert not cell_has_non_null("[null]")
    assert not cell_has_non_null("[null,null,null]")
    assert not cell_has_non_null("[[null],[null,null]]")
    assert not cell_has_non_null("[[],[]]")
    assert cell_has_non_null('["Pred"]')
    assert cell_has_non_null('[null,[null,"note"]]')
    assert cell_has_non_null('[null,"Yes"]')
    assert cell_has_non_null("plain")
    assert not cell_has_value("")
    assert not cell_has_value('""')
    assert not cell_has_value('"   "')
    assert not cell_has_value("[null]")
    assert not cell_has_value("[[]]")
    assert cell_has_value('"pl-noun"')
    assert cell_has_value('[["Polish nouns"]]')
    row = {
        "a": "[null]",
        "b": '["Plur"]',
        "c": '["Yes"]',
    }
    assert sparse_hits(row, ("a", "b", "c")) == ("b", "c")
    assert missing_required_hits(
        {"a": '""', "b": '"ok"', "c": "[[]]"}, ("a", "b", "c")
    ) == ("a", "c")


def test_collapse_uniform_lists() -> None:
    """Uniform lists collapse to a scalar."""
    assert collapse_uniform_cell('["declension","declension"]') == (
        '"declension"'
    )
    assert collapse_uniform_cell("[null,null]") == "null"
    assert collapse_uniform_cell('["declension",null]') == (
        '["declension",null]'
    )
    assert collapse_uniform_cell("[]") == "[]"
    assert collapse_uniform_cell("") == ""


def test_fill_json_shape_preserves_nesting_and_nulls() -> None:
    """Shape filling mirrors list depth and keeps nulls intact."""
    assert fill_json_shape('[["a","b"],null,[]]', "other") == (
        '[["other","other"],null,[]]'
    )
    assert fill_json_shape("[null]", "w") == "[null]"
    assert fill_json_shape("", "w") == ""


def test_prefix_regex_groups_keep_results() -> None:
    """Match results of the prefix/slash regexes stay unchanged."""
    lang = LANG_PREFIX_RE.match("fr: bouche")
    assert lang is not None
    assert (lang.group(1), lang.group(2)) == ("fr", " bouche")
    assert LANG_PREFIX_RE.match("fr") is None
    qual = QUAL_PREFIX_RE.match("przest. dawny")
    assert qual is not None
    assert (qual.group(1), qual.group(2)) == ("przest", "dawny")
    assert QUAL_PREFIX_RE.match("now. modny") is None
    assert SAFE_SLASH_RE.match("kot / przest. bywać") is not None
    assert SAFE_SLASH_RE.match("kot / kot, kota") is None
