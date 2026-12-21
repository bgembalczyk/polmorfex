"""Tests for the source registry and the shared source selection."""

import argparse
import ast
import csv
import gzip
from pathlib import Path

import pytest

from polmorfex.cli import build_parser, chosen_sources, main
from polmorfex.core.io import load_yaml
from polmorfex.core.paths import WORD_RELATIONS_DIRNAME
from polmorfex.core.source_flags import (
    DISABLED_BY_DEFAULT,
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    NEVER_SAMPLED,
    SOURCES,
    SPECS_BY_ID,
    Capability,
    SourceFlag,
    public_source_ids,
    select_sources,
    sources_with,
    spec_of,
)
from polmorfex.pipeline.normalized_words import ADAPTERS, normalize_words
from polmorfex.pipeline.polish_wfn import AFFIX_LISTS, read_affixes
from polmorfex.pipeline.run_manifest import AFFIX_SOURCES
from polmorfex.pipeline.runner import PipelineOptions, run_pipeline
from polmorfex.pipeline.source_registry import (
    SOURCE_BINDINGS,
    binding_for,
    bindings_with,
    validate_source_registry,
)
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.readers import READERS_BY_ID
from polmorfex.readers.lexical import SgjpReader, SourceInput
from polmorfex.sources import (
    SourceError,
    SourceFile,
    SourceManifest,
    discover_manifests,
)
from tests.test_base_lemmas_and_relations import create_fixture_sources
from tests.test_helpers import data_kinds

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = REPO_ROOT / "data" / "sources"


def test_registry_covers_every_reader_adapter_and_manifest() -> None:
    """One entry per source, whichever table names the source."""
    ids = {spec.source_id for spec in SOURCES}
    assert len(ids) == len(SOURCES)
    assert ids == set(READERS_BY_ID)
    assert ids == set(ADAPTERS)
    assert ids == set(SOURCE_READERS)
    assert ids == {m.source_id for m in discover_manifests(SOURCES_DIR)}


def test_every_flag_has_an_entry_and_every_entry_with_a_flag_a_mask() -> None:
    """Bits and registry entries name the same sources."""
    assert {flag.source_id for flag in SourceFlag} <= SPECS_BY_ID.keys()
    for spec in SOURCES:
        by_name = SourceFlag.__members__.get(spec.source_id.upper())
        assert spec.flag == by_name
        needs_flag = {
            Capability.LEMMAS,
            Capability.INFLECTIONS,
            Capability.DERIVATIONS,
        } & spec.capabilities
        assert spec.flag is not None or not needs_flag


def test_flag_tables_follow_the_capabilities() -> None:
    """The columns of the tables are the ones the registry implies."""
    assert [flag.name for flag in LEMMA_SOURCES] == [
        "MORPHYNET",
        "UNISEGMENTS_METAMORPHOSIS",
        "SGJP",
        "POLIMORF",
        "NKJP1M",
        "KORBA",
    ]
    assert LEMMA_SOURCES[1:] == INFLECTION_SOURCES
    assert sources_with(Capability.DERIVATIONS) == {
        "morphynet",
        "polish_wfn",
    }
    assert sources_with(Capability.FREQUENCIES) == {"nkjp1m"}
    assert sources_with(Capability.WORDS) == set(SPECS_BY_ID)


def test_stage_lists_come_from_the_registry() -> None:
    """No stage keeps its own copy of a list of source ids."""
    assert {source for source, _ in AFFIX_LISTS} == AFFIX_SOURCES
    assert sources_with(Capability.AFFIX_LISTS) == AFFIX_SOURCES
    assert {"ban_pl"} == NEVER_SAMPLED
    assert set(SPECS_BY_ID) >= DISABLED_BY_DEFAULT
    assert "ban_pl" not in public_source_ids(SOURCES_DIR)


def test_select_sources_checks_ids_before_any_work(tmp_path: Path) -> None:
    """Unknown and unsupported sources are refused with their names."""
    sources_dir, _ = create_fixture_sources(tmp_path / "data")
    assert [m.source_id for m in select_sources(sources_dir, {"sgjp"})] == [
        "sgjp"
    ]
    declared = {
        path.parent.name for path in sources_dir.glob("*/*/SOURCE.yaml")
    }
    assert {m.source_id for m in select_sources(sources_dir)} == (
        declared - DISABLED_BY_DEFAULT
    )
    assert [m.source_id for m in select_sources(sources_dir, {"sgjp"})] == [
        "sgjp"
    ]
    with pytest.raises(SourceError, match=r"Unknown source ID.*nope"):
        select_sources(sources_dir, {"nope"})
    with pytest.raises(SourceError, match="not in the registry"):
        spec_of("mystery")


def write_unsupported_source(sources_dir: Path) -> None:
    """Declare a source the registry has never heard of."""
    directory = sources_dir / "lexical" / "mystery"
    directory.mkdir()
    (directory / "SOURCE.yaml").write_text(
        f"id: mystery\nname: X\nfiles:\n  - path: m.tsv\n"
        f"    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )


def test_unsupported_source_stops_the_run_before_it_starts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Nothing is written when a declared source has no support."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    write_unsupported_source(sources)
    stages = tmp_path / "stages"
    options = PipelineOptions(
        sources_dir=sources, downloads_dir=downloads, stages_dir=stages
    )
    with pytest.raises(SourceError, match=r"Unsupported.*mystery"):
        run_pipeline(options)
    assert not stages.exists()
    # The same selection serves a run that leaves the source out.
    chosen = select_sources(sources, {"sgjp"})
    assert [m.source_id for m in chosen] == ["sgjp"]
    argv = ["--sources-dir", str(sources), "--downloads-dir", str(downloads)]
    with pytest.raises(SystemExit):
        main(["verify", *argv])
    assert "Unsupported source(s): mystery" in capsys.readouterr().err


def read_table(path: Path) -> list[dict[str, str]]:
    """Read a TSV table as rows keyed by column name."""
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def run_to_relations(
    tmp_path: Path, source_ids: frozenset[str]
) -> tuple[Path, dict[str, int]]:
    """Run the fixture pipeline up to Stage 02 for ``source_ids``."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=source_ids,
            to_stage="02",
        )
    )
    directory = stages / WORD_RELATIONS_DIRNAME
    summary = load_yaml(
        (directory / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    rows = {
        name: int(info["rows"]) for name, info in summary["tables"].items()
    }
    return directory, rows


@pytest.mark.parametrize(
    "chosen",
    [
        {"morphynet"},
        {"sgjp"},
        {"polimorf"},
        {"sgjp", "nkjp1m"},
        {"morphynet", "unisegments_metamorphosis", "sgjp", "polimorf"},
    ],
)
def test_each_kind_of_data_follows_the_chosen_sources(
    tmp_path: Path, chosen: set[str]
) -> None:
    """A kind of data is present exactly when a source provides it."""
    kinds = data_kinds(chosen)
    directory, rows = run_to_relations(tmp_path, frozenset(chosen))
    assert (rows["inflections"] > 0) == bool(kinds["inflections"])
    assert (rows["derivations"] > 0) == bool(kinds["derivations"])
    assert (rows["relations"] > 0) == bool(kinds["relations"])
    flags = {flag.column: flag for flag in SourceFlag}
    for row in read_table(directory / "inflections.tsv"):
        marked = {
            flag.source_id
            for column, flag in flags.items()
            if row.get(column) == "1"
        }
        assert marked <= set(kinds["inflections"])
    for row in read_table(directory / "derivations.tsv"):
        assert set(row["sources"].split(",")) <= set(kinds["derivations"])
    for row in read_table(directory / "relations.tsv"):
        assert set(row["sources"].split(",")) <= set(kinds["relations"])
    frequency = sum(
        int(row["nkjp1m_freq"] or 0)
        for row in read_table(directory / "inflections.tsv")
    )
    assert (frequency > 0) <= bool(kinds["frequencies"])


def test_affix_lists_are_read_only_from_chosen_sources(
    tmp_path: Path,
) -> None:
    """Stage 02 reads no affix list that the selection leaves out."""
    sources, _ = create_fixture_sources(tmp_path / "data")
    both = frozenset(AFFIX_SOURCES)
    trusted, _ = read_affixes(sources, both)
    assert {kind for _, kind in trusted} == {"prefix", "suffix"}
    only_suffixes = frozenset({"wiktionary_suffixes"})
    trusted, untrusted = read_affixes(sources, only_suffixes)
    assert {kind for _, kind in trusted | set(untrusted)} == {"suffix"}
    assert read_affixes(sources, frozenset({"sgjp"})) == (set(), {})


def test_cli_chooses_sources_the_same_way_for_every_command(
    tmp_path: Path,
) -> None:
    """``--config`` and ``--all-sources`` suit every source command."""
    config = tmp_path / "pipeline.yaml"
    config.write_text("sources:\n  - sgjp\n", encoding="utf-8")
    parser = build_parser()
    for command in ("raw-sources", "normalize-sources", "run"):
        args = parser.parse_args([command])
        assert args.config is None
        assert chosen_sources(args) is None
        args = parser.parse_args([command, "--config", str(config)])
        assert chosen_sources(args) == frozenset({"sgjp"})
        args = parser.parse_args([command, "--all-sources"])
        assert chosen_sources(args) is None
    for command in ("fetch", "verify"):
        assert chosen_sources(parser.parse_args([command])) is None
        args = parser.parse_args([command, "--config", str(config)])
        assert chosen_sources(args) == frozenset({"sgjp"})
        args = parser.parse_args([command, "--source", "morphynet"])
        assert chosen_sources(args) == frozenset({"morphynet"})
    both = argparse.Namespace(config=config, sources=["morphynet"])
    with pytest.raises(ValueError, match="either --config or --source"):
        chosen_sources(both)


def test_unified_source_bindings_and_completeness() -> None:
    """``SOURCE_BINDINGS`` maps every spec to its pipeline adapters."""
    validate_source_registry()
    assert set(SOURCE_BINDINGS) == set(SPECS_BY_ID)
    for spec in SOURCES:
        binding = binding_for(spec.source_id)
        assert binding.spec == spec
        assert binding.reader is READERS_BY_ID[spec.source_id]
        assert binding.extractor is SOURCE_READERS[spec.source_id]
        assert binding.adapter is ADAPTERS[spec.source_id]
    infl_ids = {b.source_id for b in bindings_with(Capability.INFLECTIONS)}
    assert infl_ids == {flag.source_id for flag in INFLECTION_SOURCES}
    with pytest.raises(KeyError, match="unknown_src"):
        binding_for("unknown_src")


def test_core_has_no_dependency_on_pipeline() -> None:
    """DIP check: ``polmorfex.core`` never imports ``pipeline``."""
    core_dir = REPO_ROOT / "src" / "polmorfex" / "core"
    for path in sorted(core_dir.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("polmorfex.pipeline"), (
                        f"{path} imports {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                assert not node.module.startswith("polmorfex.pipeline"), (
                    f"{path} imports from {node.module}"
                )


def test_reader_compressed_uncompressed_lsp_equivalence(
    tmp_path: Path,
) -> None:
    """LSP check: plain, gzipped, and 00b inputs yield equal entries."""
    payload = "kota\tkot\tsubst:sg:gen:m2\npsy\tpies\tsubst:pl:nom:m2\n"
    plain_dir = tmp_path / "plain" / "sgjp"
    gz_dir = tmp_path / "gz" / "sgjp"
    plain_dir.mkdir(parents=True)
    gz_dir.mkdir(parents=True)
    (plain_dir / "sgjp.tab").write_text(payload, encoding="utf-8")
    with gzip.open(gz_dir / "sgjp.tab.gz", "wt", encoding="utf-8") as handle:
        handle.write(payload)

    gz_manifest = SourceManifest(
        source_id="sgjp",
        name="SGJP",
        directory=gz_dir,
        files=(SourceFile(path="sgjp.tab.gz", sha256="0" * 64),),
    )
    plain_entries = list(
        SgjpReader(
            SourceInput(
                SourceFlag.SGJP,
                SgjpReader.input_parser(),
                plain_dir / "sgjp.tab",
            )
        ).read()
    )
    gz_entries = [
        entry
        for reader in SgjpReader.from_manifest(gz_manifest, tmp_path / "gz")
        for entry in reader.read()
    ]
    tsv_path = tmp_path / "words.tsv"
    tsv_path.write_text(
        "word\tform\tlemma\ttag\tname_category\tqualifier\trecord_id\n"
        "kota\tkota\tkot\tsubst:sg:gen:m2\t\t\t1\n"
        "psy\tpsy\tpies\tsubst:pl:nom:m2\t\t\t2\n",
        encoding="utf-8",
    )
    from_00b = [entry for entry, _ in normalize_words("sgjp", tsv_path)]
    assert plain_entries == gz_entries
    assert plain_entries == from_00b
    assert [e.form for e in plain_entries] == ["kota", "psy"]
