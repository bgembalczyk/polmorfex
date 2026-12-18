"""Tests for ``polmorfex.readers`` and its ``Reader`` base class."""

import pickle
from pathlib import Path

import pytest

from polmorfex.core.word_readers import Entry
from polmorfex.readers import (
    READERS,
    READERS_BY_ID,
    BanPlVulgarismsReader,
    Reader,
    get_reader,
    reader_inputs,
)
from polmorfex.sources import discover_manifests
from tests.test_base_lemmas_and_relations import _create_fixture_sources

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SOURCES_DIR = _REPO_ROOT / "data" / "sources"


def test_every_manifest_has_a_reader_subclass() -> None:
    """Every source in ``data/sources/`` has a registered ``Reader``."""
    manifest_ids = {m.source_id for m in discover_manifests(_SOURCES_DIR)}
    assert manifest_ids == set(READERS_BY_ID)
    assert len(READERS) == len(READERS_BY_ID)
    for reader_cls in READERS:
        assert issubclass(reader_cls, Reader)
        assert get_reader(reader_cls.source_id) is reader_cls


def test_get_reader_rejects_unknown_source() -> None:
    """Looking up an unregistered source raises ``KeyError``."""
    with pytest.raises(KeyError, match="No reader registered"):
        get_reader("no_such_source")


def test_reader_is_callable_and_picklable(tmp_path: Path) -> None:
    """Concrete ``Reader`` instances run and survive pickling."""
    path = tmp_path / "polish_vulgarisms.txt"
    path.write_text("chuj\n", encoding="utf-8")
    reader = BanPlVulgarismsReader((path,))
    restored = pickle.loads(pickle.dumps(reader))  # noqa: S301
    assert isinstance(restored, Reader)
    assert list(restored()) == [Entry("chuj", qualifiers="wulg.")]


def test_reader_inputs_builds_reader_instances(tmp_path: Path) -> None:
    """``reader_inputs`` returns picklable ``Reader`` slices."""
    sources_dir, downloads_dir = _create_fixture_sources(tmp_path / "data")
    inputs = reader_inputs(sources_dir, downloads_dir, workers=2)
    assert inputs
    for source_id, reader in inputs:
        assert isinstance(reader, Reader)
        assert reader.source_id == source_id
        restored = pickle.loads(pickle.dumps(reader))  # noqa: S301
        assert isinstance(restored, Reader)
