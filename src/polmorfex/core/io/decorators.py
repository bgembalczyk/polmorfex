"""Decorator for atomic publication of complete stage directories."""

from dataclasses import dataclass, replace
from functools import update_wrapper
from typing import TYPE_CHECKING, Protocol, cast

from polmorfex.core.io.context_managers import (
    locked_roots,
    pending_directory,
)
from polmorfex.core.io.utils import relocate, roots

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from _typeshed import DataclassInstance


class StageOptions(Protocol):
    """An immutable options object with an output directory."""

    @property
    def output_dir(self) -> Path:
        """Return the requested output directory."""
        ...


@dataclass(eq=False)
class AtomicStage[O: StageOptions, R]:
    """Stage entry point publishing complete generations."""

    build: Callable[[O | None], R]
    factory: Callable[[], O]
    preserve: Callable[[O], bool] | None = None

    def __post_init__(self) -> None:
        """Adopt the name and documentation of the wrapped build."""
        update_wrapper(self, self.build)

    def __call__(self, options: O | None = None) -> R:
        """Run the build inside a locked pending directory."""
        opts = options if options is not None else self.factory()
        output = opts.output_dir.resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        data = cast("DataclassInstance", opts)
        with (
            locked_roots(roots(data, output)),
            pending_directory(
                output,
                preserve=self.preserve is not None and self.preserve(opts),
            ) as pending,
        ):
            result = self.build(cast("O", replace(data, output_dir=pending)))
            return cast("R", relocate(result, pending, opts.output_dir))


@dataclass(frozen=True, slots=True)
class StageDecorator[O: StageOptions]:
    """Wrap stage builds of one options factory into atomic stages."""

    factory: Callable[[], O]
    preserve: Callable[[O], bool] | None = None

    def __call__[R](self, build: Callable[[O | None], R]) -> AtomicStage[O, R]:
        """Wrap the build to publish its result atomically."""
        return AtomicStage(build, self.factory, self.preserve)


def atomic_stage[O: StageOptions](
    factory: Callable[[], O], *, preserve: Callable[[O], bool] | None = None
) -> StageDecorator[O]:
    """Publish complete generations through a stage entry point."""
    return StageDecorator(factory, preserve)
