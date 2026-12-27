"""Tests for the Stage 00d merged_sources stage."""

from contextlib import ExitStack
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
    DedupStats,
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
        "affix",
    ]
    assert DIVIDER_COLUMN not in rel_hdr
    assert rel_rows == [
        [
            "morphynet",
            "pisać",
            "pisanie",
            "derywacja sufiksalna",
            "czasownik",
            "rzeczownik",
            "nie",
        ],
        ["polish_wfn", "tajnebaza", "tajnesłowo", "derywacja", "", "", ""],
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
        "rzecz.plurale_tantum",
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
        "affix",
    )
    rel_spec = build_dedup_spec("relations", rel_cols)
    pub = frozenset({"morphynet", "plwordnet", "kaikki_pl", "kaikki_en"})

    # derywacja < zdrobnienie and etymologia < etymologia: zapożyczenie.
    stats_rel = DedupStats()
    out_rel = deduplicate_group(
        ("kot", "kotek"),
        [
            ("polish_wfn", ("kot", "kotek", "derywacja", "", "", "")),
            (
                "plwordnet",
                (
                    "kot",
                    "kotek",
                    "zdrobnienie",
                    "rzeczownik",
                    "rzeczownik",
                    "",
                ),
            ),
            # Orthogonal morphynet relation stays separate.
            (
                "morphynet",
                (
                    "kot",
                    "kotek",
                    "derywacja sufiksalna",
                    "rzeczownik",
                    "rzeczownik",
                    "ek",
                ),
            ),
            # Intra-source null-pos morphynet row is subsumed.
            (
                "morphynet",
                ("kot", "kotek", "derywacja sufiksalna", "", "", "ek"),
            ),
            # pokrewne is never subsumed.
            ("kaikki_pl", ("kot", "kotek", "pokrewne", "", "", "")),
        ],
        rel_spec,
        pub,
        stats_rel,
    )
    assert len(out_rel) == 3  # noqa: PLR2004
    by_type = {row.payload[2]: row for row in out_rel}
    assert by_type["zdrobnienie"].datasets == {"plwordnet", "polish_wfn"}
    assert by_type["zdrobnienie"].private_only_cols == frozenset()
    # polish_wfn is strictly subsumed by both maximal relations (1->N).
    assert by_type["derywacja sufiksalna"].datasets == {
        "morphynet",
        "polish_wfn",
    }
    assert by_type["pokrewne"].datasets == {"kaikki_pl"}
    assert stats_rel.subsumed == 2  # noqa: PLR2004

    stats_etym = DedupStats()
    out_etym = deduplicate_group(
        ("dom", "domus"),
        [
            ("kaikki_pl", ("dom", "domus", "etymologia", "", "", "")),
            (
                "kaikki_en",
                ("dom", "domus", "etymologia: zapożyczenie", "", "", ""),
            ),
        ],
        rel_spec,
        pub,
        stats_etym,
    )
    assert len(out_etym) == 1
    assert out_etym[0].payload[2] == "etymologia: zapożyczenie"

    # Affixes: cross-source only and block "" -> forma deprecjatywna.
    aff_cols = ("form", "affix", "affix_type", "podklasa")
    aff_spec = build_dedup_spec("affixes", aff_cols)
    stats_aff = DedupStats()
    out_aff = deduplicate_group(
        ("", "acz"),
        [
            ("kaikki_pl", ("", "acz", "sufiks", "")),
            ("kaikki_en", ("", "acz", "sufiks", "forma deprecjatywna")),
        ],
        aff_spec,
        frozenset({"kaikki_pl", "kaikki_en"}),
        stats_aff,
    )
    assert len(out_aff) == 2  # noqa: PLR2004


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
