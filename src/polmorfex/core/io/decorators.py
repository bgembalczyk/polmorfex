"""Decorator for atomic publication of complete stage directories."""

from dataclasses import replace
from functools import wraps
from typing import TYPE_CHECKING, Protocol, cast

from polmorfex.core.io.context_managers import (
    locked_roots,
    pending_directory,
)
from polmorfex.core.io.types import FINALIZER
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


def atomic_stage[O: StageOptions, R](
    factory: Callable[[], O], *, preserve: Callable[[O], bool] | None = None
) -> Callable[[Callable[[O | None], R]], Callable[[O | None], R]]:
    """Publish complete generations through a stage entry point."""

    def decorate(build: Callable[[O | None], R]) -> Callable[[O | None], R]:
        """Wrap the build to publish its result atomically."""

        @wraps(build)
        def run(options: O | None = None) -> R:
            """Run the build inside a locked pending directory."""
            opts = options if options is not None else factory()
            output = opts.output_dir.resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            data = cast("DataclassInstance", opts)
            with (
                locked_roots(roots(data, output)),
                pending_directory(
                    output, preserve=preserve is not None and preserve(opts)
                ) as pending,
            ):
                result = build(cast("O", replace(data, output_dir=pending)))
                if finalize := FINALIZER.get():
                    finalize(pending)
                return cast("R", relocate(result, pending, opts.output_dir))

        return run

    return decorate
