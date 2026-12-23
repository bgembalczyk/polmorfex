"""Tests of the lazy per-source registries."""

import pytest

from polmorfex.core.source_flags.registry import SourceRegistry, SourceSet


def test_registry_registers_once() -> None:
    """A source can be registered once; reads see the entry."""
    registry: SourceRegistry[int] = SourceRegistry("TEST", {"a": 1})
    registry.register("b", 2)
    assert dict(registry) == {"a": 1, "b": 2}
    assert registry.get("c") is None
    with pytest.raises(ValueError, match="registered twice"):
        registry.register("a", 3)


def test_source_set_behaves_like_a_set() -> None:
    """Membership, iteration and operators work on registered ids."""
    ids = SourceSet("TEST", {"a"})
    ids.register("b")
    assert "a" in ids
    assert len(ids) == len({"a", "b"})
    assert sorted(ids) == ["a", "b"]
    assert frozenset({"a", "z"}) - ids == frozenset({"z"})
    assert ids & {"b", "q"} == {"b"}
