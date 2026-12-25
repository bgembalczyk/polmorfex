"""Utility functions for atomic publication of stage directories."""

from dataclasses import fields, is_dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.core.paths import DEFAULT_DOWNLOADS_DIR

if TYPE_CHECKING:
    from _typeshed import DataclassInstance


def relocate(value: object, pending: Path, output: Path) -> object:
    """Move paths under ``pending`` to ``output``, in nested options."""
    if isinstance(value, Path) and value.is_relative_to(pending):
        return output / value.relative_to(pending)
    if is_dataclass(value) and not isinstance(value, type):
        return replace(
            value,
            **{
                field.name: relocate(
                    getattr(value, field.name), pending, output
                )
                for field in fields(value)
            },
        )
    return value


def roots(options: DataclassInstance, output: Path) -> set[Path]:
    """Return the directories held by a stage; reject overlaps."""
    root_dirs = {output.parent}
    for item in fields(options):
        if item.name == "output_dir":
            continue
        value = getattr(options, item.name)
        if not isinstance(value, Path) or not item.name.endswith("_dir"):
            continue
        source = value.resolve()
        if source.is_relative_to(output) or output.is_relative_to(source):
            msg = f"Stage output overlaps its input: {output} and {source}"
            raise ValueError(msg)
        if item.name not in {"downloads_dir", "sources_dir"}:
            root_dirs.add(source.parent)
    downloads = DEFAULT_DOWNLOADS_DIR.resolve()
    resolved = output.resolve()
    inside = resolved.is_relative_to(downloads)
    above = downloads.is_relative_to(resolved)
    if inside or above:
        msg = (
            "Stage output overlaps the downloads directory: "
            f"{output} and {downloads}"
        )
        raise ValueError(msg)
    return root_dirs
