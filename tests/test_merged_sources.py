"""Tests for the Stage 00d merged_sources stage."""

from contextlib import ExitStack
from itertools import product
from typing import TYPE_CHECKING, Any, cast

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.paths import MERGED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.pipeline.merged_sources import (
    MergedSources,
    MergedSourcesOptions,
)
from polmorfex.pipeline.merged_sources.deduplication import (
    Candidate,
    DedupStats,
    _fold_column,
    bucket_index,
    build_dedup_spec,
    deduplicate_group,
)
from polmorfex.pipeline.merged_sources.merged_sources import _MergedTsvWriter
from polmorfex.pipeline.parsed_sources import DIVIDER_COLUMN, DIVIDER_VALUE
from tests.helpers import write_manifest

if TYPE_CHECKING:
    from pathlib import Path


def _write_tsv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["\t".join(header), *("\t".join(row) for row in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _read_tsv(path: Path) -> tuple[list[str], list[list[str]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return lines[0].split("\t"), [line.split("\t") for line in lines[1:]]


def _write_sources(
    root: Path, public_ids: set[str], all_ids: set[str]
) -> Path:
    sources_dir = root / "sources"
    for source_id in sorted(all_ids):
        directory = sources_dir / "lexical" / source_id
        license_spdx = (
            "CC-BY-4.0" if source_id in public_ids else "LicenseRef-Closed"
        )
        write_manifest(directory, ["dummy.tsv"], "git")
        manifest = directory / "SOURCE.yaml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8")
            + f"license:\n  spdx: {license_spdx}\n",
            encoding="utf-8",
        )
    return sources_dir


def _build_00c_fixture(
    tmp_path: Path,
) -> tuple[Path, Path, Path]:
    sources_dir = _write_sources(
        tmp_path,
        public_ids={"kaikki_enwiktionary", "morphynet"},
        all_ids={"kaikki_enwiktionary", "morphynet", "polish_wfn", "sgjp"},
    )
    in_dir = tmp_path / "00c"
    out_dir = tmp_path / "00d"

    _write_tsv(
        in_dir / "kaikki_enwiktionary" / "records.tsv",
        ["form", "lemma", "pos", DIVIDER_COLUMN, "senses.tags"],
        [
            ["domu", "dom", "rzeczownik", DIVIDER_VALUE, "rare"],
            ["", "kot", "rzeczownik", DIVIDER_VALUE, ""],
        ],
    )
    _write_tsv(
        in_dir / "kaikki_enwiktionary" / "affixes.tsv",
        ["form", "affix", "affix_type", DIVIDER_COLUMN, "senses.tags"],
        [["", "nie", "prefiks", DIVIDER_VALUE, "colloquial"]],
    )
    _write_tsv(
        in_dir / "morphynet" / "records.tsv",
        ["lemma", "pos"],
        [["pisać", "czasownik"]],
    )
    _write_tsv(
        in_dir / "morphynet" / "relations.tsv",
        [
            "source",
            "target",
            "relation_type",
            "source_pos",
            "target_pos",
            "affix",
        ],
        [
            [
                "pisać",
                "pisanie",
                "derywacja sufiksalna",
                "czasownik",
                "rzeczownik",
                "nie",
            ]
        ],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "records.tsv",
        ["lemma"],
        [["tajnesłowo"]],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "affixes.tsv",
        ["affix", "affix_type"],
        [["krotny", "sufiks"]],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "relations.tsv",
        ["source", "target", "relation_type"],
        [["tajnebaza", "tajnesłowo", "derywacja"]],
    )
    summary: dict[str, Any] = {
        "stage": "00c_normalized_sources",
        "tables": {
            "kaikki_enwiktionary": {
                "enwiktionary-pl.jsonl.gz": {
                    "records": {"path": "kaikki_enwiktionary/records.tsv"},
                    "affixes": {"path": "kaikki_enwiktionary/affixes.tsv"},
                }
            },
            "morphynet": {
                "pol.derivational.v1.tsv": {
                    "records": {"path": "morphynet/records.tsv"},
                    "relations": {"path": "morphynet/relations.tsv"},
                }
            },
            "polish_wfn": {
                "polish-wfn-0.5.zip": {
                    "records": {"path": "polish_wfn/records.tsv"},
                    "affixes": {"path": "polish_wfn/affixes.tsv"},
                    "relations": {"path": "polish_wfn/relations.tsv"},
                }
            },
        },
        "stats": {"total_records": 8},
    }
    in_dir.mkdir(parents=True, exist_ok=True)
    (in_dir / SUMMARY_FILENAME).write_text(
        dump_yaml(summary), encoding="utf-8"
    )
    return sources_dir, in_dir, out_dir


def test_merge_combines_types_drops_raw_and_isolates_samples(
    tmp_path: Path,
) -> None:
    """Merge 3 types, drop RAW columns, and isolate samples."""
    sources_dir, in_dir, out_dir = _build_00c_fixture(tmp_path)

    result = MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_dir,
        )
    )

    assert (result.tables, result.sources, result.records) == (3, 3, 8)

    rec_hdr, rec_rows = _read_tsv(out_dir / "records.tsv")
    assert rec_hdr == ["dataset", "form", "lemma", "pos"]
    assert DIVIDER_COLUMN not in rec_hdr
    assert "senses.tags" not in rec_hdr
    assert rec_rows == [
        ["kaikki_enwiktionary", "", "kot", "rzeczownik"],
        ["morphynet", "", "pisać", "czasownik"],
        ["polish_wfn", "", "tajnesłowo", ""],
        ["kaikki_enwiktionary", "domu", "dom", "rzeczownik"],
    ] or sorted(rec_rows) == sorted(
        [
            ["kaikki_enwiktionary", "", "kot", "rzeczownik"],
            ["morphynet", "", "pisać", "czasownik"],
            ["polish_wfn", "", "tajnesłowo", ""],
            ["kaikki_enwiktionary", "domu", "dom", "rzeczownik"],
        ]
    )

    aff_hdr, aff_rows = _read_tsv(out_dir / "affixes.tsv")
    assert aff_hdr == ["dataset", "form", "affix", "affix_type"]
    assert DIVIDER_COLUMN not in aff_hdr
    assert "senses.tags" not in aff_hdr
    assert aff_rows == [
        ["polish_wfn", "", "krotny", "sufiks"],
        ["kaikki_enwiktionary", "", "nie", "prefiks"],
    ]

    rel_hdr, rel_rows = _read_tsv(out_dir / "relations.tsv")
    assert rel_hdr == [
        "dataset",
        "source",
        "target",
        "relation_type",
        "source_pos",
        "target_pos",
        "affix_type",
        "affix",
    ]
    assert DIVIDER_COLUMN not in rel_hdr
    assert rel_rows == [
        [
            "morphynet",
            "pisać",
            "pisanie",
            "derywacja",
            "czasownik",
            "rzeczownik",
            "sufiks",
            "nie",
        ],
        ["polish_wfn", "tajnebaza", "tajnesłowo", "derywacja", "", "", "", ""],
    ]

    # Sample isolation: no non-public rows, no extra ``sources`` column.
    for name, expected_hdr in (
        ("records", rec_hdr),
        ("affixes", aff_hdr),
        ("relations", rel_hdr),
    ):
        sample_hdr, sample_rows = _read_tsv(out_dir / f"sample_{name}.tsv")
        assert sample_hdr == expected_hdr
        assert "sources" not in sample_hdr
        assert all(
            "polish_wfn" not in row[0].split("|") for row in sample_rows
        )
        assert len(sample_rows) >= 1

    summary = cast(
        "dict[str, Any]",
        load_yaml((out_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")),
    )
    assert summary["stage"] == MERGED_SOURCES_DIRNAME
    assert summary["stats"] == {
        "input_per_table": {"records": 4, "affixes": 2, "relations": 2},
        "per_table": {"records": 4, "affixes": 2, "relations": 2},
        "per_dataset": {
            "kaikki_enwiktionary": 3,
            "morphynet": 2,
            "polish_wfn": 3,
        },
        "total_input_records": 8,
        "total_records": 8,
        "dedup": {
            "exact": 0,
            "subsumed": 0,
            "complementary": 0,
            "folded": 0,
            "total_removed": 0,
        },
    }
    sample_summary = cast(
        "dict[str, Any]",
        load_yaml(
            (out_dir / f"sample_{SUMMARY_FILENAME}").read_text(
                encoding="utf-8"
            )
        ),
    )
    assert sample_summary["stats"] == summary["stats"]


def test_merge_subset_skips_missing_table_types(tmp_path: Path) -> None:
    """Skip affixes.tsv when selected sources contain no affixes."""
    sources_dir, in_dir, out_dir = _build_00c_fixture(tmp_path)

    result = MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_dir,
            source_ids=frozenset({"morphynet"}),
        )
    )

    assert (result.tables, result.sources, result.records) == (2, 1, 2)
    assert (out_dir / "records.tsv").is_file()
    assert (out_dir / "relations.tsv").is_file()
    assert not (out_dir / "affixes.tsv").exists()
    rec_hdr, _ = _read_tsv(out_dir / "records.tsv")
    assert DIVIDER_COLUMN not in rec_hdr


def test_merge_thinning_uses_lexical_key_not_dataset(tmp_path: Path) -> None:
    """Thinning hashes lemma or form instead of the dataset column."""
    target = tmp_path / "records.tsv"
    with ExitStack() as stack:
        writer = _MergedTsvWriter.open_merged(
            stack,
            target,
            ["dataset", "form", "lemma"],
            key_indices=(2, 1),
        )
        hash_lemma = writer._line_hash("polimorf\tdomu\tdom\n")  # noqa: SLF001
        hash_form = writer._line_hash("sgjp\tdomu\t\n")  # noqa: SLF001
        assert hash_lemma == thinning_hash("dom")
        assert hash_form == thinning_hash("domu")
        assert hash_lemma != thinning_hash("polimorf")


def test_merge_rejects_unknown_column_table_and_missing_source(
    tmp_path: Path,
) -> None:
    """Fail fast on unknown column, table type, or missing source."""
    sources_dir, in_dir, out_dir = _build_00c_fixture(tmp_path)

    with pytest.raises(ValueError, match="Missing Stage 00c sources: sgjp"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
                source_ids=frozenset({"sgjp"}),
            )
        )

    _write_tsv(
        in_dir / "morphynet" / "records.tsv",
        ["lemma", "słowotwórstwo"],
        [["dom", "derywat"]],
    )
    with pytest.raises(ValueError, match="Unknown normalized column"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
                source_ids=frozenset({"morphynet"}),
            )
        )

    summary_path = in_dir / SUMMARY_FILENAME
    summary = cast(
        "dict[str, Any]", load_yaml(summary_path.read_text(encoding="utf-8"))
    )
    summary["tables"]["morphynet"]["pol.derivational.v1.tsv"]["extra"] = {
        "path": "morphynet/extra.tsv"
    }
    summary_path.write_text(dump_yaml(summary), encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown Stage 00c table type"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
                source_ids=frozenset({"morphynet"}),
            )
        )


def test_bucket_index_is_deterministic() -> None:
    """Bucket index depends only on the two key strings."""
    idx_a = bucket_index("domu", "dom", n_buckets=128)
    idx_b = bucket_index("domu", "dom", n_buckets=128)
    idx_lemma = bucket_index("", "dom", n_buckets=128)
    assert idx_a == idx_b
    assert 0 <= idx_a < 128  # noqa: PLR2004
    assert 0 <= idx_lemma < 128  # noqa: PLR2004


def test_dedup_level1_exact_and_license_tracking() -> None:
    """Exact duplicates merge datasets and intersect private cols."""
    cols = ("form", "lemma", "pos")
    spec = build_dedup_spec("records", cols)
    stats = DedupStats()
    out = deduplicate_group(
        ("domu", "dom"),
        [
            ("sgjp", ("domu", "dom", "rzeczownik")),
            ("polimorf", ("domu", "dom", "rzeczownik")),
            ("polish_wfn", ("domu", "dom", "rzeczownik")),
        ],
        spec,
        frozenset({"polimorf", "sgjp"}),
        stats,
    )
    assert len(out) == 1
    assert out[0].datasets == {"polimorf", "polish_wfn", "sgjp"}
    assert out[0].private_only_cols == frozenset()
    assert stats.to_dict() == {
        "exact": 2,
        "subsumed": 0,
        "complementary": 0,
        "folded": 0,
        "total_removed": 2,
    }


def test_dedup_level2_subsumption_1_to_n_and_chain() -> None:
    """Propagate 1->N subsumption to all maxima and collapse chains."""
    cols = ("form", "lemma", "pos", "odm.liczba", "odm.rodzaj")
    spec = build_dedup_spec("records", cols)
    pub = frozenset({"enwikt", "polimorf", "sgjp"})

    # 1 -> N propagation to both maximal genders.
    stats_n = DedupStats()
    out_n = deduplicate_group(
        ("dobre", "dobry"),
        [
            ("enwikt", ("dobre", "dobry", "przymiotnik", "mnoga", "")),
            ("polimorf", ("dobre", "dobry", "przymiotnik", "mnoga", "żeński")),
            ("sgjp", ("dobre", "dobry", "przymiotnik", "mnoga", "nijaki")),
        ],
        spec,
        pub,
        stats_n,
    )
    assert len(out_n) == 2  # noqa: PLR2004
    assert all("enwikt" in item.datasets for item in out_n)
    assert stats_n.subsumed == 1

    # Chain A < B < C with private_only_cols support from public A.
    stats_chain = DedupStats()
    out_chain = deduplicate_group(
        ("domu", "dom"),
        [
            ("enwikt", ("domu", "dom", "", "", "")),
            ("priv_b", ("domu", "dom", "rzeczownik", "", "")),
            ("priv_c", ("domu", "dom", "rzeczownik", "pojedyncza", "")),
        ],
        spec,
        frozenset({"enwikt"}),
        stats_chain,
    )
    assert len(out_chain) == 1
    assert out_chain[0].datasets == {"enwikt", "priv_b", "priv_c"}
    # Columns 0, 1 supported by public enwikt; 2, 3 remain private-only.
    assert out_chain[0].private_only_cols == frozenset({2, 3})
    assert stats_chain.subsumed == 2  # noqa: PLR2004


def test_dedup_level2_records_protections_and_hierarchy() -> None:
    """Protect intra-source rows, marked subclasses, and foreign."""
    cols = (
        "form",
        "lemma",
        "pos",
        "podklasa",
        "czas_zaim.osoba",
        "rzecz.tantum",
    )
    spec = build_dedup_spec("records", cols)
    pub = frozenset({"polimorf", "sgjp", "nkjp1m", "enwikt"})

    # kryl: intra-source past tense empty osoba vs trzecia -> kept.
    stats_kryl = DedupStats()
    out_kryl = deduplicate_group(
        ("krył", "kryć"),
        [
            (
                "polimorf",
                ("krył", "kryć", "czasownik", "czas przeszły", "", ""),
            ),
            (
                "sgjp",
                ("krył", "kryć", "czasownik", "czas przeszły", "trzecia", ""),
            ),
        ],
        spec,
        pub,
        stats_kryl,
    )
    assert len(out_kryl) == 2  # noqa: PLR2004

    # trolle: marked subclass forma deprecjatywna -> kept.
    stats_trolle = DedupStats()
    out_trolle = deduplicate_group(
        ("trolle", "troll"),
        [
            ("polimorf", ("trolle", "troll", "rzeczownik", "", "", "")),
            (
                "sgjp",
                (
                    "trolle",
                    "troll",
                    "rzeczownik",
                    "forma deprecjatywna",
                    "",
                    "",
                ),
            ),
        ],
        spec,
        pub,
        stats_trolle,
    )
    assert len(out_trolle) == 2  # noqa: PLR2004

    # po: foreign token obcy nieodmienny with empty pos -> kept.
    stats_po = DedupStats()
    out_po = deduplicate_group(
        ("po", "po"),
        [
            ("nkjp1m", ("po", "po", "", "obcy nieodmienny", "", "")),
            ("polimorf", ("po", "po", "przyimek", "", "", "")),
        ],
        spec,
        pub,
        stats_po,
    )
    assert len(out_po) == 2  # noqa: PLR2004

    # plurale tantum empty value is meaningful -> kept.
    stats_pt = DedupStats()
    out_pt = deduplicate_group(
        ("drzwi", "drzwi"),
        [
            ("enwikt", ("drzwi", "drzwi", "rzeczownik", "", "", "")),
            (
                "polimorf",
                ("drzwi", "drzwi", "rzeczownik", "", "", "plurale tantum"),
            ),
        ],
        spec,
        pub,
        stats_pt,
    )
    assert len(out_pt) == 2  # noqa: PLR2004

    # podklasa hierarchy: imiesłów < imiesłów przymiotnikowy bierny.
    stats_part = DedupStats()
    out_part = deduplicate_group(
        ("pisany", "pisać"),
        [
            ("enwikt", ("pisany", "pisać", "przymiotnik", "imiesłów", "", "")),
            (
                "polimorf",
                (
                    "pisany",
                    "pisać",
                    "przymiotnik",
                    "imiesłów przymiotnikowy bierny",
                    "",
                    "",
                ),
            ),
        ],
        spec,
        pub,
        stats_part,
    )
    assert len(out_part) == 1
    assert out_part[0].datasets == {"enwikt", "polimorf"}
    assert stats_part.subsumed == 1


def test_dedup_level2_relations_and_affixes() -> None:
    """Apply relation hierarchy, block pokrewne, guard affixes."""
    rel_cols = (
        "source",
        "target",
        "relation_type",
        "source_pos",
        "target_pos",
        "affix_type",
        "affix",
    )
    rel_spec = build_dedup_spec("relations", rel_cols)
    pub = frozenset({"morphynet", "plwordnet", "kaikki_pl", "kaikki_en"})

    # derywacja < zdrobnienie and L3 joins affix row with subtype row.
    stats_rel = DedupStats()
    out_rel = deduplicate_group(
        ("kot", "kotek"),
        [
            ("polish_wfn", ("kot", "kotek", "derywacja", "", "", "", "")),
            (
                "plwordnet",
                (
                    "kot",
                    "kotek",
                    "zdrobnienie",
                    "rzeczownik",
                    "rzeczownik",
                    "",
                    "",
                ),
            ),
            (
                "morphynet",
                (
                    "kot",
                    "kotek",
                    "derywacja",
                    "rzeczownik",
                    "rzeczownik",
                    "sufiks",
                    "ek",
                ),
            ),
            # Intra-source null-pos morphynet row is subsumed.
            (
                "morphynet",
                ("kot", "kotek", "derywacja", "", "", "sufiks", "ek"),
            ),
            # pokrewne is never subsumed.
            ("kaikki_pl", ("kot", "kotek", "pokrewne", "", "", "", "")),
        ],
        rel_spec,
        pub,
        stats_rel,
    )
    assert len(out_rel) == 2  # noqa: PLR2004
    by_type = {row.payload[2]: row for row in out_rel}
    assert by_type["zdrobnienie"].datasets == {
        "morphynet",
        "plwordnet",
        "polish_wfn",
    }
    assert by_type["zdrobnienie"].payload[5:] == ("sufiks", "ek")
    assert by_type["zdrobnienie"].private_only_cols == frozenset()
    assert by_type["pokrewne"].datasets == {"kaikki_pl"}
    assert stats_rel.subsumed == 2  # noqa: PLR2004
    assert stats_rel.complementary == 1

    stats_etym = DedupStats()
    out_etym = deduplicate_group(
        ("dom", "domus"),
        [
            ("kaikki_pl", ("dom", "domus", "etymologia", "", "", "", "")),
            (
                "kaikki_en",
                (
                    "dom",
                    "domus",
                    "etymologia: zapożyczenie",
                    "",
                    "",
                    "",
                    "",
                ),
            ),
        ],
        rel_spec,
        pub,
        stats_etym,
    )
    assert len(out_etym) == 1
    assert out_etym[0].payload[2] == "etymologia: zapożyczenie"

    # Affixes: block "" -> forma deprecjatywna and "" -> temat.
    aff_cols = ("form", "affix", "affix_type", "podklasa")
    aff_spec = build_dedup_spec("affixes", aff_cols)
    stats_aff = DedupStats()
    out_aff = deduplicate_group(
        ("", "acz"),
        [
            ("kaikki_pl", ("", "acz", "sufiks", "")),
            ("kaikki_en", ("", "acz", "sufiks", "forma deprecjatywna")),
            ("kaikki_en", ("", "acz", "sufiks", "temat")),
        ],
        aff_spec,
        frozenset({"kaikki_pl", "kaikki_en"}),
        stats_aff,
    )
    assert len(out_aff) == 3  # noqa: PLR2004


def test_dedup_level3_enrichment_conflicts_and_homographs() -> None:
    """Test Level 3 enrichment rules, conflicts, and homograph guard."""
    cols = (
        "form",
        "lemma",
        "pos",
        "podklasa",
        "odm.rodzaj",
        "przym_przysl.stopień",
        "slowotw.typ",
        "segmentation",
    )
    spec = build_dedup_spec("records", cols)
    pub = frozenset({"polimorf", "sgjp", "plwikt", "uniseg", "plwordnet"})

    # podklasa=relacyjny + stopień=równy + segmentation.
    stats_adj = DedupStats()
    out_adj = deduplicate_group(
        ("kurierska", "kurierski"),
        [
            (
                "polimorf",
                (
                    "kurierska",
                    "kurierski",
                    "przymiotnik",
                    "",
                    "",
                    "równy",
                    "",
                    "",
                ),
            ),
            (
                "plwikt",
                (
                    "kurierska",
                    "kurierski",
                    "przymiotnik",
                    "relacyjny",
                    "",
                    "",
                    "",
                    "",
                ),
            ),
            (
                "uniseg",
                (
                    "kurierska",
                    "kurierski",
                    "przymiotnik",
                    "",
                    "",
                    "",
                    "",
                    "kurier-sk-a",
                ),
            ),
        ],
        spec,
        pub,
        stats_adj,
    )
    assert len(out_adj) == 1
    assert out_adj[0].payload == (
        "kurierska",
        "kurierski",
        "przymiotnik",
        "relacyjny",
        "",
        "równy",
        "",
        "kurier-sk-a",
    )
    assert out_adj[0].datasets == {"plwikt", "polimorf", "uniseg"}
    assert stats_adj.complementary == 2  # noqa: PLR2004

    # Lemma-only form == "" enriches odm.rodzaj.
    stats_lem = DedupStats()
    out_lem = deduplicate_group(
        ("", "tirówka"),
        [
            ("plwordnet", ("", "tirówka", "rzeczownik", "", "", "", "", "")),
            ("plwikt", ("", "tirówka", "", "", "żeński", "", "", "")),
        ],
        spec,
        pub,
        stats_lem,
    )
    assert len(out_lem) == 1
    assert out_lem[0].payload[2] == "rzeczownik"
    assert out_lem[0].payload[4] == "żeński"
    assert stats_lem.complementary == 1

    # Conflict between two enrichers keeps both separate.
    stats_conf = DedupStats()
    out_conf = deduplicate_group(
        ("dom", "dom"),
        [
            (
                "polimorf",
                (
                    "dom",
                    "dom",
                    "rzeczownik",
                    "",
                    "męski nieżywotny",
                    "",
                    "",
                    "",
                ),
            ),
            ("uniseg", ("dom", "dom", "rzeczownik", "", "", "", "", "d-om")),
            ("plwikt", ("dom", "dom", "rzeczownik", "", "", "", "", "do-m")),
        ],
        spec,
        pub,
        stats_conf,
    )
    assert len(out_conf) == 3  # noqa: PLR2004
    assert stats_conf.complementary == 0

    # Homograph guard: empty-pos enricher blocked on mixed base pos.
    stats_homo = DedupStats()
    out_homo = deduplicate_group(
        ("", "głuchy"),
        [
            ("plwordnet", ("", "głuchy", "przymiotnik", "", "", "", "", "")),
            ("sgjp", ("", "głuchy", "rzeczownik", "", "", "", "", "")),
            ("plwikt", ("", "głuchy", "", "", "męski osobowy", "", "", "")),
        ],
        spec,
        pub,
        stats_homo,
    )
    assert len(out_homo) == 3  # noqa: PLR2004
    assert stats_homo.complementary == 0

    # Mutual enrichment (B1 <-> B2) collapses without dropping data.
    stats_mut = DedupStats()
    out_mut = deduplicate_group(
        ("domek", "domek"),
        [
            (
                "plwikt",
                (
                    "domek",
                    "domek",
                    "rzeczownik",
                    "",
                    "",
                    "",
                    "zdrobnienie",
                    "",
                ),
            ),
            (
                "uniseg",
                ("domek", "domek", "rzeczownik", "", "", "", "", "dom-ek"),
            ),
        ],
        spec,
        pub,
        stats_mut,
    )
    assert len(out_mut) == 1
    assert out_mut[0].payload[6] == "zdrobnienie"
    assert out_mut[0].payload[7] == "dom-ek"
    assert out_mut[0].datasets == {"plwikt", "uniseg"}


def test_merge_license_protection_and_determinism(tmp_path: Path) -> None:
    """Private enrichment blocks sample; subsumed stays public."""
    sources_dir = _write_sources(
        tmp_path,
        public_ids={"polimorf", "plwordnet"},
        all_ids={"polimorf", "plwordnet", "obserwatorium_uw", "polish_wfn"},
    )
    in_dir = tmp_path / "00c"
    _write_tsv(
        in_dir / "polimorf" / "records.tsv",
        ["form", "lemma", "pos", "odm.liczba"],
        [["tirówki", "tirówka", "rzeczownik", "mnoga"]],
    )
    _write_tsv(
        in_dir / "obserwatorium_uw" / "records.tsv",
        ["form", "lemma", "pos", "slowotw.typ"],
        [["tirówki", "tirówka", "rzeczownik", "derywat prosty"]],
    )
    _write_tsv(
        in_dir / "plwordnet" / "records.tsv",
        ["lemma", "pos"],
        [["jabłko", "rzeczownik"]],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "records.tsv",
        ["lemma"],
        [["jabłko"]],
    )
    summary: dict[str, Any] = {
        "stage": "00c_normalized_sources",
        "tables": {
            "polimorf": {"p": {"records": {"path": "polimorf/records.tsv"}}},
            "obserwatorium_uw": {
                "o": {"records": {"path": "obserwatorium_uw/records.tsv"}}
            },
            "plwordnet": {"w": {"records": {"path": "plwordnet/records.tsv"}}},
            "polish_wfn": {
                "f": {"records": {"path": "polish_wfn/records.tsv"}}
            },
        },
        "stats": {"total_records": 4},
    }
    (in_dir / SUMMARY_FILENAME).write_text(
        dump_yaml(summary), encoding="utf-8"
    )

    out_1 = tmp_path / "00d_1"
    out_2 = tmp_path / "00d_2"
    MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_1,
        )
    )
    MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_2,
        )
    )

    # Identical byte-for-byte output across runs.
    text_1 = (out_1 / "records.tsv").read_text(encoding="utf-8")
    text_2 = (out_2 / "records.tsv").read_text(encoding="utf-8")
    assert text_1 == text_2

    _, full_rows = _read_tsv(out_1 / "records.tsv")
    by_lemma = {row[2]: row for row in full_rows}
    assert by_lemma["tirówka"][0] == "obserwatorium_uw|polimorf"
    assert by_lemma["jabłko"][0] == "plwordnet|polish_wfn"

    _, sample_rows = _read_tsv(out_1 / "sample_records.tsv")
    sample_lemmas = {row[2]: row for row in sample_rows}
    # Enriched private cell MUST block sample inclusion.
    assert "tirówka" not in sample_lemmas
    # Subsumed private row MUST stay in sample with public dataset only.
    assert sample_lemmas["jabłko"][0] == "plwordnet"
    assert all(
        "obserwatorium_uw" not in r[0].split("|")
        and "polish_wfn" not in r[0].split("|")
        for r in sample_rows
    )


def test_relations_rewrite_canonicalize_join_and_license(
    tmp_path: Path,
) -> None:
    """Test Change 1: split affix_type, pokrewne, L3 join, license."""
    sources_dir = _write_sources(
        tmp_path,
        public_ids={"morphynet", "plwordnet", "kaikki_plwiktionary"},
        all_ids={
            "morphynet",
            "plwordnet",
            "kaikki_plwiktionary",
            "polish_wfn",
        },
    )
    in_dir = tmp_path / "00c"
    out_dir = tmp_path / "00d"
    rel_hdr = [
        "source",
        "target",
        "relation_type",
        "source_pos",
        "target_pos",
        "affix",
    ]
    _write_tsv(
        in_dir / "morphynet" / "relations.tsv",
        rel_hdr,
        [
            [
                "agnostyk",
                "agnostyczka",
                "derywacja sufiksalna",
                "rzeczownik",
                "rzeczownik",
                "ka",
            ],
            [
                "agnostyk",
                "agnostyczka",
                "derywacja sufiksalna",
                "rzeczownik",
                "rzeczownik",
                "yczka",
            ],
            [
                "pisać",
                "napisać",
                "derywacja prefiksalna",
                "czasownik",
                "czasownik",
                "na",
            ],
            # POS conflict with plwordnet (czasownik vs rzeczownik).
            [
                "abonent",
                "abonentka",
                "derywacja sufiksalna",
                "czasownik",
                "rzeczownik",
                "ka",
            ],
            # 2x2 complete bipartite: must not multiply rows.
            [
                "dwax",
                "dway",
                "derywacja sufiksalna",
                "rzeczownik",
                "rzeczownik",
                "a",
            ],
            [
                "dwax",
                "dway",
                "derywacja sufiksalna",
                "rzeczownik",
                "rzeczownik",
                "b",
            ],
        ],
    )
    _write_tsv(
        in_dir / "plwordnet" / "relations.tsv",
        ["source", "target", "relation_type", "source_pos", "target_pos"],
        [
            [
                "agnostyk",
                "agnostyczka",
                "forma żeńska",
                "rzeczownik",
                "rzeczownik",
            ],
            [
                "pisać",
                "napisać",
                "para aspektowa prosta",
                "czasownik",
                "czasownik",
            ],
            [
                "pisać",
                "napisać",
                "para aspektowa wtórna",
                "czasownik",
                "czasownik",
            ],
            [
                "abonent",
                "abonentka",
                "forma żeńska",
                "rzeczownik",
                "rzeczownik",
            ],
            ["dwax", "dway", "zdrobnienie", "rzeczownik", "rzeczownik"],
            ["dwax", "dway", "zgrubienie", "rzeczownik", "rzeczownik"],
            # Direction kept for non-pokrewne.
            ["napisać", "pisać", "derywacja", "czasownik", "czasownik"],
            ["tajny", "tajnik", "zdrobnienie", "rzeczownik", "rzeczownik"],
        ],
    )
    _write_tsv(
        in_dir / "kaikki_plwiktionary" / "relations.tsv",
        ["source", "target", "relation_type", "source_pos", "target_pos"],
        [
            ["beta", "alfa", "pokrewne", "przymiotnik", "rzeczownik"],
            ["alfa", "beta", "pokrewne", "rzeczownik", "przymiotnik"],
            ["dom", "domus", "etymologia", "rzeczownik", ""],
            ["domus", "dom", "etymologia", "", "rzeczownik"],
        ],
    )
    _write_tsv(
        in_dir / "polish_wfn" / "relations.tsv",
        rel_hdr,
        [
            ["pisać", "napisać", "derywacja", "", "", ""],
            [
                "tajny",
                "tajnik",
                "derywacja sufiksalna",
                "rzeczownik",
                "rzeczownik",
                "ik",
            ],
        ],
    )
    summary: dict[str, Any] = {
        "stage": "00c_normalized_sources",
        "tables": {
            "morphynet": {
                "m": {"relations": {"path": "morphynet/relations.tsv"}}
            },
            "plwordnet": {
                "p": {"relations": {"path": "plwordnet/relations.tsv"}}
            },
            "kaikki_plwiktionary": {
                "k": {
                    "relations": {"path": "kaikki_plwiktionary/relations.tsv"}
                }
            },
            "polish_wfn": {
                "w": {"relations": {"path": "polish_wfn/relations.tsv"}}
            },
        },
        "stats": {"total_records": 20},
    }
    (in_dir / SUMMARY_FILENAME).write_text(
        dump_yaml(summary), encoding="utf-8"
    )

    MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_dir,
        )
    )
    out_hdr, rows = _read_tsv(out_dir / "relations.tsv")
    assert out_hdr == [
        "dataset",
        "source",
        "target",
        "relation_type",
        "source_pos",
        "target_pos",
        "affix_type",
        "affix",
    ]
    assert all(
        r[3] not in {"derywacja sufiksalna", "derywacja prefiksalna"}
        for r in rows
    )

    by_pair: dict[tuple[str, str], list[list[str]]] = {}
    for row in rows:
        by_pair.setdefault((row[1], row[2]), []).append(row)

    # Symmetric pokrewne collapsed to (alfa, beta) with swapped POS.
    assert ("beta", "alfa") not in by_pair
    assert by_pair[("alfa", "beta")] == [
        [
            "kaikki_plwiktionary",
            "alfa",
            "beta",
            "pokrewne",
            "rzeczownik",
            "przymiotnik",
            "",
            "",
        ]
    ]
    # Etymology direction preserved.
    assert ("dom", "domus") in by_pair
    assert ("domus", "dom") in by_pair
    assert ("napisać", "pisać") in by_pair

    # multi_A x 1_B join.
    agn = by_pair[("agnostyk", "agnostyczka")]
    assert len(agn) == 2  # noqa: PLR2004
    assert {r[7] for r in agn} == {"ka", "yczka"}
    assert {r[3] for r in agn} == {"forma żeńska"}
    assert {r[6] for r in agn} == {"sufiks"}

    # 1_A x multi_B join with shared L2 polish_wfn.
    pis = by_pair[("pisać", "napisać")]
    assert len(pis) == 2  # noqa: PLR2004
    assert {r[3] for r in pis} == {
        "para aspektowa prosta",
        "para aspektowa wtórna",
    }
    assert {r[6] for r in pis} == {"prefiks"}
    assert {r[7] for r in pis} == {"na"}
    assert all(r[0] == "morphynet|plwordnet|polish_wfn" for r in pis)

    # POS conflict prevents join.
    abo = by_pair[("abonent", "abonentka")]
    assert len(abo) == 2  # noqa: PLR2004

    # 2x2 stays unjoined (4 rows).
    assert len(by_pair[("dwax", "dway")]) == 4  # noqa: PLR2004

    # Sample license isolation: private affix in tajny->tajnik blocked;
    # polish_wfn stripped from pisać->napisać.
    _, sample_rows = _read_tsv(out_dir / "sample_relations.tsv")
    assert all("polish_wfn" not in r[0].split("|") for r in sample_rows)
    sample_pairs = {(r[1], r[2]): r for r in sample_rows}
    assert ("tajny", "tajnik") not in sample_pairs
    assert sample_pairs[("pisać", "napisać")][0] == "morphynet|plwordnet"


def test_affixes_level2_intra_source_and_level3_target_pos() -> None:
    """Test Change 2: intra-source L2 and L3 target_pos enrichment."""
    cols = (
        "form",
        "affix",
        "affix_type",
        "target_pos",
        "odm.liczba",
        "podklasa",
    )
    spec = build_dedup_spec("affixes", cols)
    pub = frozenset({"wiktionary_suffixes", "kaikki_plwiktionary"})

    # Intra-source subsumption inside wiktionary_suffixes.
    stats_intra = DedupStats()
    out_intra = deduplicate_group(
        ("owy", "owy"),
        [
            ("wiktionary_suffixes", ("owy", "owy", "sufiks", "", "", "")),
            (
                "wiktionary_suffixes",
                ("owy", "owy", "sufiks", "przymiotnik", "", ""),
            ),
        ],
        spec,
        pub,
        stats_intra,
    )
    assert len(out_intra) == 1
    assert out_intra[0].payload[3] == "przymiotnik"
    assert stats_intra.subsumed == 1

    # L3 enriches target_pos from wiktionary_suffixes into plwiktionary.
    stats_enr = DedupStats()
    out_enr = deduplicate_group(
        ("owych", "owy"),
        [
            (
                "kaikki_plwiktionary",
                ("owych", "owy", "sufiks", "", "mnoga", ""),
            ),
            (
                "wiktionary_suffixes",
                ("owych", "owy", "sufiks", "przymiotnik", "", ""),
            ),
        ],
        spec,
        pub,
        stats_enr,
    )
    assert len(out_enr) == 1
    assert out_enr[0].payload[3] == "przymiotnik"
    assert out_enr[0].payload[4] == "mnoga"
    assert out_enr[0].datasets == {
        "kaikki_plwiktionary",
        "wiktionary_suffixes",
    }
    assert stats_enr.complementary == 1

    # Conflicting target_pos enrichers stay blocked.
    stats_conf = DedupStats()
    out_conf = deduplicate_group(
        ("owych", "owy"),
        [
            (
                "kaikki_plwiktionary",
                ("owych", "owy", "sufiks", "", "mnoga", ""),
            ),
            (
                "wiktionary_suffixes",
                ("owych", "owy", "sufiks", "przymiotnik", "", ""),
            ),
            (
                "kaikki_enwiktionary",
                ("owych", "owy", "sufiks", "rzeczownik", "", ""),
            ),
        ],
        spec,
        pub | {"kaikki_enwiktionary"},
        stats_conf,
    )
    assert len(out_conf) == 3  # noqa: PLR2004
    assert stats_conf.complementary == 0


def test_records_tantum_merge_and_guards(tmp_path: Path) -> None:
    """Test Change 3: merge tantum cols, conflict error, L2/L3 rules."""
    sources_dir = _write_sources(
        tmp_path,
        public_ids={"polimorf", "sgjp"},
        all_ids={"polimorf", "sgjp"},
    )
    in_dir = tmp_path / "00c"
    out_dir = tmp_path / "00d"
    _write_tsv(
        in_dir / "polimorf" / "records.tsv",
        [
            "form",
            "lemma",
            "pos",
            "rzecz.plurale_tantum",
            "rzecz.singulare_tantum",
        ],
        [
            ["drzwi", "drzwi", "rzeczownik", "plurale tantum", ""],
            ["mleko", "mleko", "rzeczownik", "", "singulare tantum"],
        ],
    )
    summary: dict[str, Any] = {
        "stage": "00c_normalized_sources",
        "tables": {
            "polimorf": {"p": {"records": {"path": "polimorf/records.tsv"}}},
        },
        "stats": {"total_records": 2},
    }
    (in_dir / SUMMARY_FILENAME).write_text(
        dump_yaml(summary), encoding="utf-8"
    )

    MergedSources.merge(
        MergedSourcesOptions(
            sources_dir=sources_dir,
            parsed_sources_dir=in_dir,
            output_dir=out_dir,
        )
    )
    hdr, rows = _read_tsv(out_dir / "records.tsv")
    assert hdr == ["dataset", "form", "lemma", "pos", "rzecz.tantum"]
    assert "rzecz.plurale_tantum" not in hdr
    assert "rzecz.singulare_tantum" not in hdr
    assert {r[2]: r[4] for r in rows} == {
        "drzwi": "plurale tantum",
        "mleko": "singulare tantum",
    }

    # Both non-empty & different -> ValueError.
    _write_tsv(
        in_dir / "polimorf" / "records.tsv",
        [
            "form",
            "lemma",
            "pos",
            "rzecz.plurale_tantum",
            "rzecz.singulare_tantum",
        ],
        [
            [
                "x",
                "x",
                "rzeczownik",
                "plurale tantum",
                "singulare tantum",
            ]
        ],
    )
    with pytest.raises(ValueError, match="Conflicting tantum values"):
        MergedSources.merge(
            MergedSourcesOptions(
                sources_dir=sources_dir,
                parsed_sources_dir=in_dir,
                output_dir=out_dir,
            )
        )

    # L2 blocks "" -> either tantum; L3 allows singulare only.
    spec = build_dedup_spec(
        "records",
        ("form", "lemma", "pos", "odm.liczba", "rzecz.tantum"),
    )
    pub = frozenset({"polimorf", "sgjp"})

    stats_l2_pt = DedupStats()
    out_l2_pt = deduplicate_group(
        ("drzwi", "drzwi"),
        [
            ("polimorf", ("drzwi", "drzwi", "rzeczownik", "", "")),
            (
                "sgjp",
                ("drzwi", "drzwi", "rzeczownik", "", "plurale tantum"),
            ),
        ],
        spec,
        pub,
        stats_l2_pt,
    )
    assert len(out_l2_pt) == 2  # noqa: PLR2004

    stats_l2_st = DedupStats()
    out_l2_st = deduplicate_group(
        ("mleko", "mleko"),
        [
            ("polimorf", ("mleko", "mleko", "rzeczownik", "", "")),
            (
                "sgjp",
                ("mleko", "mleko", "rzeczownik", "", "singulare tantum"),
            ),
        ],
        spec,
        pub,
        stats_l2_st,
    )
    assert len(out_l2_st) == 2  # noqa: PLR2004

    stats_l3_st = DedupStats()
    out_l3_st = deduplicate_group(
        ("mleko", "mleko"),
        [
            ("polimorf", ("mleko", "mleko", "rzeczownik", "pojedyncza", "")),
            ("sgjp", ("mleko", "mleko", "rzeczownik", "", "singulare tantum")),
        ],
        spec,
        pub,
        stats_l3_st,
    )
    assert len(out_l3_st) == 1
    assert out_l3_st[0].payload[4] == "singulare tantum"
    assert stats_l3_st.complementary == 1

    stats_l3_pt = DedupStats()
    out_l3_pt = deduplicate_group(
        ("drzwi", "drzwi"),
        [
            ("polimorf", ("drzwi", "drzwi", "rzeczownik", "mnoga", "")),
            ("sgjp", ("drzwi", "drzwi", "rzeczownik", "", "plurale tantum")),
        ],
        spec,
        pub,
        stats_l3_pt,
    )
    assert len(out_l3_pt) == 2  # noqa: PLR2004
    assert stats_l3_pt.complementary == 0


def test_level4_syncretism_folding_roundtrip_and_guards() -> None:
    """Test Change 4: lossless Cartesian round-trip and guards."""
    cols = (
        "form",
        "lemma",
        "pos",
        "odm.liczba",
        "odm.przypadek",
        "odm.rodzaj",
        "czas_zaim.osoba",
    )
    spec = build_dedup_spec("records", cols)
    pub = frozenset({"polimorf", "sgjp"})

    # Partial syncretism: different gender sets per case.
    input_payloads = {
        ("dobre", "dobry", "przymiotnik", "mnoga", "mianownik", "żeński", ""),
        ("dobre", "dobry", "przymiotnik", "mnoga", "mianownik", "nijaki", ""),
        ("dobre", "dobry", "przymiotnik", "mnoga", "biernik", "żeński", ""),
        ("dobre", "dobry", "przymiotnik", "mnoga", "biernik", "nijaki", ""),
        ("dobre", "dobry", "przymiotnik", "mnoga", "wołacz", "żeński", ""),
        (
            "dobre",
            "dobry",
            "przymiotnik",
            "mnoga",
            "wołacz",
            "męski żywotny",
            "",
        ),
    }
    stats = DedupStats()
    out = deduplicate_group(
        ("dobre", "dobry"),
        [("polimorf", p) for p in sorted(input_payloads)],
        spec,
        pub,
        stats,
    )
    assert len(out) == 2  # noqa: PLR2004
    assert stats.folded == 4  # noqa: PLR2004
    expanded = {
        (
            r.payload[0],
            r.payload[1],
            r.payload[2],
            num,
            case,
            gen,
            per,
        )
        for r in out
        for num in r.payload[3].split("|")
        for case in r.payload[4].split("|")
        for gen in r.payload[5].split("|")
        for per in r.payload[6].split("|")
    }
    assert expanded == input_payloads

    # Empty czas_zaim.osoba never folds with "trzecia".
    stats_empty = DedupStats()
    out_empty = deduplicate_group(
        ("krył", "kryć"),
        [
            (
                "polimorf",
                ("krył", "kryć", "czasownik", "pojedyncza", "", "m1", ""),
            ),
            (
                "polimorf",
                (
                    "krył",
                    "kryć",
                    "czasownik",
                    "pojedyncza",
                    "",
                    "m1",
                    "trzecia",
                ),
            ),
        ],
        spec,
        pub,
        stats_empty,
    )
    assert len(out_empty) == 2  # noqa: PLR2004
    assert all(not r.payload[6].startswith("|") for r in out_empty)

    # Different datasets never fold together.
    stats_ds = DedupStats()
    out_ds = deduplicate_group(
        ("domu", "dom"),
        [
            (
                "polimorf",
                (
                    "domu",
                    "dom",
                    "rzeczownik",
                    "pojedyncza",
                    "dopełniacz",
                    "m3",
                    "",
                ),
            ),
            (
                "sgjp",
                (
                    "domu",
                    "dom",
                    "rzeczownik",
                    "pojedyncza",
                    "miejscownik",
                    "m3",
                    "",
                ),
            ),
        ],
        spec,
        pub,
        stats_ds,
    )
    assert len(out_ds) == 2  # noqa: PLR2004
    assert stats_ds.folded == 0

    # Different private_only_cols never fold together.
    stats_priv = DedupStats()
    out_priv = _fold_column(
        [
            Candidate(
                payload=(
                    "domu",
                    "dom",
                    "rzeczownik",
                    "pojedyncza",
                    "dopełniacz",
                    "m3",
                    "",
                ),
                datasets={"polimorf", "priv"},
                private_only_cols=frozenset(),
                origin_datasets={"polimorf", "priv"},
            ),
            Candidate(
                payload=(
                    "domu",
                    "dom",
                    "rzeczownik",
                    "pojedyncza",
                    "miejscownik",
                    "m3",
                    "",
                ),
                datasets={"polimorf", "priv"},
                private_only_cols=frozenset({4}),
                origin_datasets={"polimorf", "priv"},
            ),
        ],
        col_idx=4,
        stats=stats_priv,
    )
    assert len(out_priv) == 2  # noqa: PLR2004
    assert stats_priv.folded == 0

    # Affixes fold odm.rodzaj/odm.przypadek/odm.liczba.
    aff_cols = (
        "form",
        "affix",
        "affix_type",
        "odm.liczba",
        "odm.przypadek",
        "odm.rodzaj",
    )
    aff_spec = build_dedup_spec("affixes", aff_cols)
    aff_inputs = [
        ("ym", "y", "sufiks", "pojedyncza", case, gen)
        for case, gen in product(
            ("narzędnik", "miejscownik"), ("męski żywotny", "nijaki")
        )
    ]
    stats_aff = DedupStats()
    out_aff = deduplicate_group(
        ("ym", "y"),
        [("kaikki_pl", p) for p in aff_inputs],
        aff_spec,
        frozenset({"kaikki_pl"}),
        stats_aff,
    )
    assert len(out_aff) == 1
    assert out_aff[0].payload[4] == "miejscownik|narzędnik"
    assert out_aff[0].payload[5] == "męski żywotny|nijaki"
    assert stats_aff.folded == 3  # noqa: PLR2004


def test_origin_datasets_gender_tree_and_guards() -> None:
    """Test origin_datasets L3, gender guards, L2 & L4 binary fold."""
    cols = (
        "form",
        "lemma",
        "pos",
        "odm.liczba",
        "odm.przypadek",
        "odm.rodzaj",
        "odm.żywotność",
        "odm.osobowość",
    )
    spec = build_dedup_spec("records", cols)
    pub = frozenset({"kaikki_plwiktionary", "morphynet", "plwordnet", "sgjp"})

    # neofaszyzm: polish_wfn propagated in L2 must not block L3.
    stats_neo = DedupStats()
    out_neo = deduplicate_group(
        ("", "neofaszyzm"),
        [
            ("polish_wfn", ("", "neofaszyzm", "", "", "", "", "", "")),
            (
                "kaikki_plwiktionary",
                ("", "neofaszyzm", "", "", "", "męski", "", ""),
            ),
            (
                "morphynet",
                ("", "neofaszyzm", "rzeczownik", "", "", "", "", ""),
            ),
            (
                "plwordnet",
                ("", "neofaszyzm", "rzeczownik", "", "", "", "", ""),
            ),
        ],
        spec,
        pub,
        stats_neo,
    )
    assert len(out_neo) == 1
    assert out_neo[0].datasets == {
        "kaikki_plwiktionary",
        "morphynet",
        "plwordnet",
        "polish_wfn",
    }
    assert out_neo[0].payload == (
        "",
        "neofaszyzm",
        "rzeczownik",
        "",
        "",
        "męski",
        "",
        "",
    )
    assert out_neo[0].private_only_cols == frozenset()

    # Never attach animacy/personality to feminine or neuter.
    stats_guard = DedupStats()
    out_guard = deduplicate_group(
        ("", "kobieta"),
        [
            (
                "plwordnet",
                ("", "kobieta", "rzeczownik", "", "", "żeński", "", ""),
            ),
            ("sgjp", ("", "kobieta", "", "", "", "", "żywotny", "osobowy")),
        ],
        spec,
        pub,
        stats_guard,
    )
    assert len(out_guard) == 2  # noqa: PLR2004
    assert stats_guard.complementary == 0

    # Level 2 subsumption along masculine tree.
    stats_l2 = DedupStats()
    out_l2 = deduplicate_group(
        ("", "test"),
        [
            ("morphynet", ("", "test", "rzeczownik", "", "", "męski", "", "")),
            (
                "sgjp",
                ("", "test", "rzeczownik", "", "", "męski", "nieżywotny", ""),
            ),
        ],
        spec,
        pub,
        stats_l2,
    )
    assert len(out_l2) == 1
    assert out_l2[0].payload[5:8] == ("męski", "nieżywotny", "")
    assert stats_l2.subsumed == 1

    stats_l2b = DedupStats()
    out_l2b = deduplicate_group(
        ("", "kot"),
        [
            (
                "morphynet",
                ("", "kot", "rzeczownik", "", "", "męski", "żywotny", ""),
            ),
            (
                "sgjp",
                (
                    "",
                    "kot",
                    "rzeczownik",
                    "",
                    "",
                    "męski",
                    "żywotny",
                    "osobowy",
                ),
            ),
        ],
        spec,
        pub,
        stats_l2b,
    )
    assert len(out_l2b) == 1
    assert out_l2b[0].payload[5:8] == ("męski", "żywotny", "osobowy")

    # Level 4 masculine tree collapse; no | in animacy/personality.
    stats_fold = DedupStats()
    out_fold = deduplicate_group(
        ("dobrego", "dobry"),
        [
            (
                "sgjp",
                (
                    "dobrego",
                    "dobry",
                    "przymiotnik",
                    "pojedyncza",
                    "dopełniacz",
                    "męski",
                    "żywotny",
                    "osobowy",
                ),
            ),
            (
                "sgjp",
                (
                    "dobrego",
                    "dobry",
                    "przymiotnik",
                    "pojedyncza",
                    "dopełniacz",
                    "męski",
                    "żywotny",
                    "nieosobowy",
                ),
            ),
            (
                "sgjp",
                (
                    "dobrego",
                    "dobry",
                    "przymiotnik",
                    "pojedyncza",
                    "dopełniacz",
                    "męski",
                    "nieżywotny",
                    "",
                ),
            ),
        ],
        spec,
        pub,
        stats_fold,
    )
    assert len(out_fold) == 1
    assert out_fold[0].payload[5:8] == ("męski", "", "")
    assert stats_fold.folded == 2  # noqa: PLR2004

    # Standard | folding on odm.rodzaj.
    stats_ab = DedupStats()
    out_ab = deduplicate_group(
        ("abietynowemu", "abietynowy"),
        [
            (
                "sgjp",
                (
                    "abietynowemu",
                    "abietynowy",
                    "przymiotnik",
                    "pojedyncza",
                    "celownik",
                    "męski",
                    "",
                    "",
                ),
            ),
            (
                "sgjp",
                (
                    "abietynowemu",
                    "abietynowy",
                    "przymiotnik",
                    "pojedyncza",
                    "celownik",
                    "nijaki",
                    "",
                    "",
                ),
            ),
        ],
        spec,
        pub,
        stats_ab,
    )
    assert len(out_ab) == 1
    assert out_ab[0].payload[5:8] == ("męski|nijaki", "", "")

    stats_pl = DedupStats()
    out_pl = deduplicate_group(
        ("ablaktowalnym", "ablaktowalny"),
        [
            (
                "sgjp",
                (
                    "ablaktowalnym",
                    "ablaktowalny",
                    "przymiotnik",
                    "mnoga",
                    "celownik",
                    "męskoosobowy",
                    "",
                    "",
                ),
            ),
            (
                "sgjp",
                (
                    "ablaktowalnym",
                    "ablaktowalny",
                    "przymiotnik",
                    "mnoga",
                    "celownik",
                    "niemęskoosobowy",
                    "",
                    "",
                ),
            ),
        ],
        spec,
        pub,
        stats_pl,
    )
    assert len(out_pl) == 1
    assert out_pl[0].payload[5:8] == ("męskoosobowy|niemęskoosobowy", "", "")
