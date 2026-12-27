"""Tests for Stage 00c cleaning, routing, and text normalization."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.parsed_sources import (
    DIVIDER_COLUMN,
    DIVIDER_VALUE,
    ParsedSources,
    ParsedSourcesOptions,
)
from polmorfex.pipeline.parsed_sources.cleaning import (
    classify_row,
    clean_table_file,
    maybe_lower_form,
    normalize_lexical_text,
)
from tests.helpers import load_yaml_mapping

if TYPE_CHECKING:
    from pathlib import Path


def test_normalize_lexical_text_apostrophe_and_nfc() -> None:
    """Replace U+2019 with ASCII apostrophe and normalize to NFC."""
    assert normalize_lexical_text("fame\u2019owy") == "fame'owy"
    assert normalize_lexical_text("kot") == "kot"
    assert normalize_lexical_text("e\u0301") == "\u00e9"


def test_maybe_lower_form_selective_by_source() -> None:
    """Lowercase only CCPL non-nouns and UW lowercase lemmas."""
    assert maybe_lower_form("ccpl", "WAŻNE", "ważny", "przymiotnik") == "ważne"
    assert maybe_lower_form("ccpl", "Lubicie", "lubić", "czasownik") == (
        "lubicie"
    )
    assert maybe_lower_form("ccpl", "Mi", "ja", "zaimek") == "mi"
    assert maybe_lower_form("ccpl", "Polska", "polska", "rzeczownik") == (
        "Polska"
    )
    assert (
        maybe_lower_form("obserwatorium_uw", "Jagielnik", "jagielnik", "")
        == "jagielnik"
    )
    assert maybe_lower_form("obserwatorium_uw", "Biedra", "Biedra", "") == (
        "Biedra"
    )
    assert maybe_lower_form("polimorf", "Polska", "polska", "rzeczownik") == (
        "Polska"
    )
    assert maybe_lower_form("sgjp", "Warszawa", "Warszawa", "rzeczownik") == (
        "Warszawa"
    )
    assert maybe_lower_form("nkjp1m", "ZUS", "ZUS", "rzeczownik") == "ZUS"


@pytest.mark.parametrize(
    ("kind", "values", "pos", "expected"),
    [
        (
            "relations",
            [("source", "wow"), ("target", "wow")],
            "",
            ("removed", "self_loop", "source,target"),
        ),
        (
            "records",
            [("form", "x"), ("lemma", "x")],
            "interpunkcja",
            ("removed", "non_word_pos", "pos"),
        ),
        (
            "records",
            [("form", "1"), ("lemma", "1")],
            "liczba",
            ("removed", "non_word_pos", "pos"),
        ),
        (
            "records",
            [("form", "$"), ("lemma", "dolar")],
            "rzeczownik",
            ("removed", "no_letters", "form"),
        ),
        (
            "records",
            [("form", "[[nie]]"), ("lemma", "nie")],
            "",
            ("removed", "markup_or_artifact", "form"),
        ),
        (
            "records",
            [("form", "*sъpnǫti"), ("lemma", "*sъpnǫti")],
            "",
            ("removed", "markup_or_artifact", "form,lemma"),
        ),
        (
            "records",
            [("form", 'a\\"b'), ("lemma", "ab")],
            "",
            ("removed", "markup_or_artifact", "form"),
        ),
        (
            "records",
            [("form", ""), ("lemma", "spowodowanie _DZIAŁANIE DK_")],
            "",
            ("removed", "markup_or_artifact", "lemma"),
        ),
        (
            "records",
            [("form", "mglisto /mgliście"), ("lemma", "mglisto")],
            "",
            ("removed", "markup_or_artifact", "form"),
        ),
        (
            "records",
            [("form", "http://example.pl"), ("lemma", "http://example.pl")],
            "",
            ("removed", "url_or_email", "form,lemma"),
        ),
        (
            "records",
            [("form", "trader.pl"), ("lemma", "trader.pl")],
            "",
            ("removed", "url_or_email", "form,lemma"),
        ),
        (
            "records",
            [("form", "Na+"), ("lemma", "Na+")],
            "",
            ("removed", "reserved_char", "form,lemma"),
        ),
        (
            "records",
            [("form", "ψευδής"), ("lemma", "ψευδής")],
            "",
            ("removed", "non_latin_script", "form,lemma"),
        ),
        (
            "records",
            [("form", "avē\u0306"), ("lemma", "ave")],
            "",
            ("removed", "non_latin_script", "form"),
        ),
        (
            "records",
            [("form", "MP3"), ("lemma", "MP3")],
            "",
            ("removed", "code_or_id", "form,lemma"),
        ),
        (
            "records",
            [("form", "126p"), ("lemma", "126p")],
            "",
            ("removed", "code_or_id", "form,lemma"),
        ),
        (
            "records",
            [("form", "Przycisk2_1"), ("lemma", "Przycisk2_1")],
            "",
            ("removed", "code_or_id", "form,lemma"),
        ),
        (
            "records",
            [("form", "bać się"), ("lemma", "bać się")],
            "czasownik",
            ("deferred", "multiword", "form,lemma"),
        ),
        (
            "records",
            [("form", "Anno_Domini"), ("lemma", "Anno_Domini")],
            "",
            ("deferred", "multiword", "form,lemma"),
        ),
        (
            "relations",
            [("source", "kot"), ("target", "podawać albo podać")],
            "",
            ("deferred", "multiword", "target"),
        ),
        (
            "relations",
            [("source", "kot"), ("target", "podawać / podać")],
            "",
            ("removed", "disallowed_char", "target"),
        ),
        (
            "records",
            [("form", "18-godzinny"), ("lemma", "18-godzinny")],
            "przymiotnik",
            ("deferred", "number_compound", "form,lemma"),
        ),
        (
            "records",
            [("form", "agrément"), ("lemma", "agrément")],
            "rzeczownik",
            ("deferred", "foreign_latin_diacritic", "form,lemma"),
        ),
        (
            "records",
            [("form", "środķów"), ("lemma", "środek")],
            "rzeczownik",
            ("deferred", "foreign_latin_diacritic", "form"),
        ),
        (
            "records",
            [("form", "-kształtny"), ("lemma", "-kształtny")],
            "",
            ("deferred", "combining_form", "form,lemma"),
        ),
        (
            "affixes",
            [("form", "-kształtny"), ("affix", "kształtny")],
            "",
            None,
        ),
        (
            "records",
            [("form", "quiz"), ("lemma", "quiz")],
            "rzeczownik",
            None,
        ),
        (
            "records",
            [("form", "van"), ("lemma", "van")],
            "rzeczownik",
            None,
        ),
        (
            "records",
            [("form", "CV"), ("lemma", "CV")],
            "rzeczownik",
            None,
        ),
        (
            "records",
            [("form", "PRL-owski"), ("lemma", "PRL-owski")],
            "przymiotnik",
            None,
        ),
        (
            "records",
            [("form", "czarno-biały"), ("lemma", "czarno-biały")],
            "przymiotnik",
            None,
        ),
    ],
)
def test_classify_row_rules_and_active_words(
    kind: str,
    values: list[tuple[str, str]],
    pos: str,
    expected: tuple[str, str, str] | None,
) -> None:
    """Verify priority and routing of every cleaning rule."""
    assert classify_row(kind, values, pos) == expected  # type: ignore[arg-type]


def test_clean_table_file_dedup_and_sample_no_route(tmp_path: Path) -> None:
    """Deduplicate apostrophe pairs without writing sample buckets."""
    root = tmp_path / "00c"
    (root / "polimorf").mkdir(parents=True)
    header = "form\tlemma\tpos\n"
    (root / "polimorf" / "records.tsv").write_text(
        header
        + "fame\u2019owy\tfame\u2019owy\tprzymiotnik\n"
        + "fame'owy\tfame'owy\tprzymiotnik\n"
        + "quiz\tquiz\trzeczownik\n"
        + "Polska\tPolska\trzeczownik\n",
        encoding="utf-8",
    )
    (root / "polimorf" / "sample_records.tsv").write_text(
        header
        + "quiz\tquiz\trzeczownik\n"
        + "bać się\tbać się\tczasownik\n"
        + "MP3\tMP3\trzeczownik\n",
        encoding="utf-8",
    )
    full = clean_table_file(root, "polimorf", "polimorf/records.tsv")
    assert full is not None
    expected_rows = 3
    assert full.rows == expected_rows
    assert full.deferred_rows == 0
    assert full.removed_rows == 0
    lines = (
        (root / "polimorf" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert lines == [
        "form\tlemma\tpos",
        "fame'owy\tfame'owy\tprzymiotnik",
        "quiz\tquiz\trzeczownik",
        "Polska\tPolska\trzeczownik",
    ]
    assert DIVIDER_COLUMN not in lines[0]
    sample = clean_table_file(
        root,
        "polimorf",
        "polimorf/sample_records.tsv",
        route_outputs=False,
        forced_norm_cols=full.kept_norm_cols,
    )
    assert sample is not None
    assert sample.rows == 1
    assert not (root / "deferred").exists()
    assert not (root / "removed").exists()


def test_clean_table_file_no_divider_skips_non_canonical_header(
    tmp_path: Path,
) -> None:
    """Direct clean_table_file ignores non-canonical headers."""
    root = tmp_path / "00c"
    (root / "polish_wfn").mkdir(parents=True)
    raw = "node_id\tword\tparent_id\n0\tbać się\t\n"
    (root / "polish_wfn" / "records.tsv").write_text(raw, encoding="utf-8")
    assert (
        clean_table_file(root, "polish_wfn", "polish_wfn/records.tsv") is None
    )
    assert (root / "polish_wfn" / "records.tsv").read_text(
        encoding="utf-8"
    ) == raw


def test_clean_table_file_with_divider_preserves_divider_and_raw(
    tmp_path: Path,
) -> None:
    """Tables with RAW columns keep DIVIDER in active and buckets."""
    root = tmp_path / "00c"
    (root / "kaikki_enwiktionary").mkdir(parents=True)
    header = f"form\tlemma\tpos\t{DIVIDER_COLUMN}\tsenses.tags\n"
    (root / "kaikki_enwiktionary" / "records.tsv").write_text(
        header
        + f"kot\tkot\trzeczownik\t{DIVIDER_VALUE}\tcolloquial\n"
        + f"bać się\tbać się\tczasownik\t{DIVIDER_VALUE}\trare\n"
        + f"MP3\tMP3\trzeczownik\t{DIVIDER_VALUE}\t\n",
        encoding="utf-8",
    )
    out = clean_table_file(
        root, "kaikki_enwiktionary", "kaikki_enwiktionary/records.tsv"
    )
    assert out is not None
    assert out.rows == 1
    assert out.columns == [
        "form",
        "lemma",
        "pos",
        DIVIDER_COLUMN,
        "senses.tags",
    ]
    active = (
        (root / "kaikki_enwiktionary" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert active == [
        header.rstrip("\n"),
        f"kot\tkot\trzeczownik\t{DIVIDER_VALUE}\tcolloquial",
    ]
    deferred = (
        (root / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert deferred[0] == (
        f"form\tlemma\tpos\t{DIVIDER_COLUMN}\tsenses.tags\t"
        "defer_reason\tdefer_columns"
    )
    removed = (
        (root / "removed" / "kaikki_enwiktionary" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert removed[0] == (
        f"form\tlemma\tpos\t{DIVIDER_COLUMN}\tsenses.tags\t"
        "remove_reason\tremove_columns"
    )


def test_ccpl_raw_and_norm_deferred_no_collision(tmp_path: Path) -> None:
    """Keep raw corrupted rows in deferred/raw apart from deferred/."""
    native = tmp_path / "words"
    src = native / "ccpl"
    src.mkdir(parents=True)
    raw = (
        "orth\tlex.base\tlex.ctag\tns\tdataset\n"
        '"Co"\t"co"\t"subst:sg:nom:N"\tfalse\tccpl\n'
        '"à"\t"à"\t"prep:gen"\tfalse\tccpl\n'
        '"WAŻNE"\t"ważny"\t"adj:sg:nom:n:pos"\tfalse\tccpl\n'
        '"Polska"\t"polska"\t"subst:sg:nom:f"\tfalse\tccpl\n'
        '"MP3"\t"mp3"\t"subst:sg:nom:m3"\tfalse\tccpl\n'
    )
    (src / "records.tsv").write_text(raw, encoding="utf-8")
    (src / "sample_records.tsv").write_text(raw, encoding="utf-8")
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "ccpl": {
                        "records": {
                            "path": "ccpl/records.tsv",
                            "rows": 5,
                            "columns": [
                                "orth",
                                "lex.base",
                                "lex.ctag",
                                "ns",
                                "dataset",
                            ],
                            "sample_file": {
                                "path": "ccpl/sample_records.tsv",
                                "rows": 5,
                                "columns": [
                                    "orth",
                                    "lex.base",
                                    "lex.ctag",
                                    "ns",
                                    "dataset",
                                ],
                            },
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "out"
    result = ParsedSources.parse(
        ParsedSourcesOptions(
            sources_dir=tmp_path / "sources",
            source_words_dir=native,
            output_dir=output,
            workers=1,
        )
    )
    summary = load_yaml_mapping(
        result.summary_path.read_text(encoding="utf-8")
    )
    active = (
        (output / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    expected_active = 3
    assert len(active) == expected_active
    assert active[1].startswith("ważne\tważny\tprzymiotnik\t")
    assert active[2].startswith("Polska\tpolska\trzeczownik\t")
    assert (output / "ccpl" / "sample_records.tsv").read_text(
        encoding="utf-8"
    ).splitlines() == active
    raw_def = (
        (output / "deferred" / "raw" / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert raw_def[0].startswith("orth\tlex.base\tlex.ctag\t")
    expected_raw_def = 2
    assert len(raw_def) == expected_raw_def
    norm_def = (
        (output / "deferred" / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert DIVIDER_COLUMN not in norm_def[0]
    assert norm_def[0].endswith("defer_reason\tdefer_columns")
    assert norm_def[1].endswith("\tforeign_latin_diacritic\tform,lemma")
    rem = (
        (output / "removed" / "ccpl" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert DIVIDER_COLUMN not in rem[0]
    assert rem[1].endswith("\tcode_or_id\tform,lemma")
    tables = summary["tables"]
    assert isinstance(tables, dict)
    rec = tables["ccpl"]["records"]
    assert rec["raw_deferred_file"]["path"] == "deferred/raw/ccpl/records.tsv"
    assert rec["deferred_file"]["path"] == "deferred/ccpl/records.tsv"
    assert rec["removed_file"]["path"] == "removed/ccpl/records.tsv"
