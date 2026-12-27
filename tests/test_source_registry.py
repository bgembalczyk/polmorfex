"""Tests for the source registry and the shared source selection."""

import ast
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.source_flags import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.lifted_tables import LIFTS, Lift
from polmorfex.pipeline.normalized_words import ADAPTERS
from polmorfex.pipeline.source_registry import validate_source_registry
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.sources import (
    SourceError,
    SourceManifest,
    discover_manifests,
)
from tests.helpers import (
    REPO_ROOT,
    SOURCES_DIR,
    create_fixture_sources,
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


def test_a_source_without_a_package_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A spec without a package and an unknown entry are errors."""
    validate_source_registry()
    with monkeypatch.context() as patch:
        patch.setitem(LIFTS._items, "nope", Lift())  # noqa: SLF001
        with pytest.raises(ValueError, match=r"LIFTS.*nope"):
            validate_source_registry()
    monkeypatch.delitem(SAMPLE_FIELDS._items, "plwordnet")  # noqa: SLF001
    monkeypatch.delitem(LIFTS._items, "plwordnet")  # noqa: SLF001
    with pytest.raises(ValueError, match=r"extra=.*plwordnet"):
        validate_source_registry()


def test_stage_lists_come_from_the_registry() -> None:
    """No stage keeps its own copy of a list of source ids."""
    assert set(SPECS_BY_ID) >= DISABLED_BY_DEFAULT._items  # noqa: SLF001


def test_select_sources_checks_ids_before_any_work(tmp_path: Path) -> None:
    """Unknown and unsupported sources are refused with their names."""
    sources_dir, _ = create_fixture_sources(tmp_path / "data")
    assert [
        m.source_id for m in SourceManifest.select(sources_dir, {"sgjp"})
    ] == ["sgjp"]
    declared = {
        path.parent.name for path in sources_dir.glob("*/*/SOURCE.yaml")
    }
    assert {m.source_id for m in SourceManifest.select(sources_dir)} == (
        {name for name in declared if name not in DISABLED_BY_DEFAULT}
    )
    assert [
        m.source_id for m in SourceManifest.select(sources_dir, {"sgjp"})
    ] == ["sgjp"]
    with pytest.raises(SourceError, match=r"Unknown source ID.*nope"):
        SourceManifest.select(sources_dir, {"nope"})


def test_source_without_a_package_is_skipped_or_refused(
    tmp_path: Path,
) -> None:
    """A manifest without a source package is skipped, unless named."""
    sources, _ = create_fixture_sources(tmp_path / "data")
    write_unsupported_source(sources)
    with pytest.warns(UserWarning, match="mystery"):
        chosen = SourceManifest.select(sources)
    assert "mystery" not in {m.source_id for m in chosen}
    assert "sgjp" in {m.source_id for m in chosen}
    with pytest.raises(SourceError, match=r"Unsupported.*mystery"):
        SourceManifest.select(sources, {"mystery"})
    assert [m.source_id for m in SourceManifest.select(sources, {"sgjp"})] == [
        "sgjp"
    ]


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
