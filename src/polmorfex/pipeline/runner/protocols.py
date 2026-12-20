"""Protocols shared between pipeline stages and the runner."""

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from _typeshed import DataclassInstance


class StageResult(Protocol):
    """Shared summary metadata for a completed stage."""

    @property
    def elapsed_seconds(self) -> float:
        """Time spent executing the stage."""
        ...

    @property
    def summary_path(self) -> Path:
        """Location of the stage summary."""
        ...


class StageTask(Protocol):
    """A stage bound to its immutable options."""

    @property
    def args(self) -> tuple[DataclassInstance, ...]:
        """Return the bound arguments."""
        ...

    def __call__(self) -> StageResult:
        """Execute a stage."""
        ...
