"""AST-based import graph of the ``polmorfex`` package (REF-179)."""

import ast
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterator


class ImportEdge(NamedTuple):
    """One import edge between two ``polmorfex`` modules."""

    source: str
    target: str
    kind: str


class _Walk(NamedTuple):
    """State shared by the recursive AST walker."""

    source: str
    modules: dict[str, Path]
    is_package: bool
    in_function: bool
    in_type_checking: bool


def package_of(module: str, depth: int) -> str:
    """Return the first ``depth`` dot segments of ``module``."""
    return ".".join(module.split(".")[:depth])


def _module_paths(root: Path) -> dict[str, Path]:
    """Map every module under ``src/polmorfex`` to its source file."""
    package_dir = root / "src" / "polmorfex"
    modules: dict[str, Path] = {}
    for path in package_dir.rglob("*.py"):
        parts = list(path.relative_to(package_dir).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        name = "polmorfex"
        if parts:
            name = ".".join(["polmorfex", *parts])
        modules[name] = path
    return modules


def _absolute_base(state: _Walk, node: ast.ImportFrom) -> list[str] | None:
    """Resolve the base module of a (maybe relative) import."""
    if node.level == 0:
        base = (node.module or "").split(".")
        return base if base[0] == "polmorfex" else None
    parts = state.source.split(".")
    package = parts if state.is_package else parts[:-1]
    if node.level - 1 > len(package):
        return None
    base = package[: len(package) - (node.level - 1)]
    if node.module:
        base = [*base, *node.module.split(".")]
    return base or None


def _edges_of_import(
    node: ast.Import | ast.ImportFrom,
    state: _Walk,
    kind: str,
) -> list[ImportEdge]:
    """Build every edge contributed by one import statement."""
    if isinstance(node, ast.Import):
        return [
            ImportEdge(state.source, alias.name, kind)
            for alias in node.names
            if alias.name.split(".", 1)[0] == "polmorfex"
        ]
    base = _absolute_base(state, node)
    if base is None:
        return []
    prefix = ".".join(base)
    edges: list[ImportEdge] = []
    for alias in node.names:
        candidate = f"{prefix}.{alias.name}"
        target = candidate if candidate in state.modules else prefix
        edges.append(ImportEdge(state.source, target, kind))
    return edges


def _is_type_checking(test: ast.expr) -> bool:
    """Whether ``test`` references the ``TYPE_CHECKING`` flag."""
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    return isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"


def _walk(node: ast.AST, state: _Walk) -> Iterator[ImportEdge]:
    """Yield the edges of every import statement below ``node``."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.Import | ast.ImportFrom):
            kind = "runtime"
            if state.in_type_checking:
                kind = "type_checking"
            elif state.in_function:
                kind = "local"
            yield from _edges_of_import(child, state, kind)
        elif isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
            deeper = state._replace(in_function=True)
            yield from _walk(child, deeper)
        elif isinstance(child, ast.If) and _is_type_checking(child.test):
            guarded = state._replace(in_type_checking=True)
            for stmt in child.body:
                yield from _walk(stmt, guarded)
            for stmt in child.orelse:
                yield from _walk(stmt, state)
        else:
            yield from _walk(child, state)


def build_edges(root: Path) -> list[ImportEdge]:
    """Collect all internal import edges of ``src/polmorfex``."""
    modules = _module_paths(root)
    edges: list[ImportEdge] = []
    for name, path in sorted(modules.items()):
        tree = ast.parse(path.read_text("utf-8"), filename=str(path))
        state = _Walk(
            name,
            modules,
            is_package=path.name == "__init__.py",
            in_function=False,
            in_type_checking=False,
        )
        edges.extend(_walk(tree, state))
    return sorted(edges)


def _repo_root() -> Path:
    """Return the repository root directory."""
    return Path(__file__).resolve().parents[1]


def test_build_edges_finds_the_token_rows_dependency() -> None:
    """``ccpl_table.constants`` imports ``token_rows`` at runtime."""
    edges = build_edges(_repo_root())
    assert (
        ImportEdge(
            "polmorfex.source_modules.ccpl.table.constants",
            "polmorfex.pipeline.token_rows",
            "runtime",
        )
        in edges
    )


def test_every_edge_targets_polmorfex() -> None:
    """No edge may point outside the ``polmorfex`` package."""
    edges = build_edges(_repo_root())
    assert all(edge.target.startswith("polmorfex") for edge in edges)


def test_package_of_truncates_to_depth() -> None:
    """``package_of`` keeps the first ``depth`` segments."""
    module = "polmorfex.source_modules.ccpl.table.constants"
    assert package_of(module, 2) == "polmorfex.source_modules"
