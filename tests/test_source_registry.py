"""Tests for the source registry and the shared source selection."""

import ast
from typing import TYPE_CHECKING

import pytest

from polmorfex.cli import chosen_sources
from polmorfex.cli.options import ConfigSelection, SourceSelection
from polmorfex.core.source_flags import (
    DISABLED_BY_DEFAULT,
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    SPECS_BY_ID,
    Capability,
    SourceFlag,
    select_sources,
    sources_with,
)
from polmorfex.pipeline.normalized_words import ADAPTERS
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.sources import (
    SourceError,
    discover_manifests,
)
from tests.test_helpers import (
    REPO_ROOT,
    SOURCES_DIR,
    create_fixture_sources,
    parse_cli,
    write_unsupported_source,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_registry_covers_every_adapter_and_manifest() -> None:
    """One entry per source, whichever table names the source."""
    ids = {spec.source_id for spec in SPECS_BY_ID.values()}
    assert len(ids) == len(SPECS_BY_ID.values())
    assert ids == set(ADAPTERS)
    assert ids == set(SOURCE_READERS)
    assert ids == {m.source_id for m in discover_manifests(SOURCES_DIR)}


def test_every_flag_has_an_entry_and_every_entry_with_a_flag_a_mask() -> None:
    """Bits and registry entries name the same sources."""
    assert {flag.source_id for flag in SourceFlag} <= SPECS_BY_ID.keys()
    for spec in SPECS_BY_ID.values():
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
    assert set(SPECS_BY_ID) >= DISABLED_BY_DEFAULT._items  # noqa: SLF001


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
        {name for name in declared if name not in DISABLED_BY_DEFAULT}
    )
    assert [m.source_id for m in select_sources(sources_dir, {"sgjp"})] == [
        "sgjp"
    ]
    with pytest.raises(SourceError, match=r"Unknown source ID.*nope"):
        select_sources(sources_dir, {"nope"})


def test_source_without_a_package_is_skipped_or_refused(
    tmp_path: Path,
) -> None:
    """A manifest without a source package is skipped, unless named."""
    sources, _ = create_fixture_sources(tmp_path / "data")
    write_unsupported_source(sources)
    with pytest.warns(UserWarning, match="mystery"):
        chosen = select_sources(sources)
    assert "mystery" not in {m.source_id for m in chosen}
    assert "sgjp" in {m.source_id for m in chosen}
    with pytest.raises(SourceError, match=r"Unsupported.*mystery"):
        select_sources(sources, {"mystery"})
    assert [m.source_id for m in select_sources(sources, {"sgjp"})] == ["sgjp"]


def test_cli_chooses_sources_the_same_way_for_every_command(
    tmp_path: Path,
) -> None:
    """``--config`` and ``--all-sources`` suit every source command."""
    config = tmp_path / "pipeline.yaml"
    config.write_text("sources:\n  - sgjp\n", encoding="utf-8")
    for command in ("raw-sources", "normalize-sources", "run"):
        assert chosen_sources(_selection([command])) is None
        argv = [command, "--config", str(config)]
        assert chosen_sources(_selection(argv)) == frozenset({"sgjp"})
        argv = [command, "--all-sources"]
        assert chosen_sources(_selection(argv)) is None
    for command in ("fetch", "verify"):
        assert chosen_sources(_selection([command])) is None
        argv = [command, "--config", str(config)]
        assert chosen_sources(_selection(argv)) == frozenset({"sgjp"})
        argv = [command, "--source", "morphynet"]
        assert chosen_sources(_selection(argv)) == frozenset({"morphynet"})
    both = SourceSelection(config=config, sources=["morphynet"])
    with pytest.raises(ValueError, match="either --config or --source"):
        chosen_sources(both)


def _selection(argv: list[str]) -> ConfigSelection | None:
    """Return the source selection parsed from ``argv``."""
    selection = parse_cli(argv)[1].get("selection")
    assert selection is None or isinstance(selection, ConfigSelection)
    return selection


def test_core_has_no_dependency_on_pipeline() -> None:
    """DIP check: ``polmorfex.core`` never imports ``pipeline``."""
    core_dir = REPO_ROOT / "src" / "polmorfex" / "core"
    paths: list[Path] = sorted(core_dir.rglob("*.py"))
    for path in paths:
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
