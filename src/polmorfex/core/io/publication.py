"""Atomic publication of complete stage directories on Linux."""

import ctypes
import fcntl
import os
import shutil
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import fields, is_dataclass, replace
from functools import wraps
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from _typeshed import DataclassInstance

AT_FDCWD = -100
RENAME_EXCHANGE = 2
RUN_MANIFEST_FILENAME = "RUN_MANIFEST.yaml"
HELD_ROOTS: ContextVar[frozenset[Path]] = ContextVar(
    "held_stage_roots", default=frozenset()
)
FINALIZER: ContextVar[Callable[[Path], None] | None] = ContextVar(
    "stage_finalizer", default=None
)


class StageOptions(Protocol):
    """An immutable options object with an output directory."""

    @property
    def output_dir(self) -> Path:
        """Return the requested output directory."""
        ...


@contextmanager
def locked_roots(roots: Iterable[Path]) -> Iterator[None]:
    """Hold exclusive locks on stable parent directories of stages."""
    previous = HELD_ROOTS.get()
    requested = frozenset(root.resolve() for root in roots if root.is_dir())
    with ExitStack() as stack:
        for root in sorted(requested - previous):
            descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            stack.callback(os.close, descriptor)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                msg = f"Pipeline directory is locked: {root}"
                raise ValueError(msg) from exc
        token = HELD_ROOTS.set(previous | requested)
        try:
            yield
        finally:
            HELD_ROOTS.reset(token)


@contextmanager
def stage_finalizer(finalize: Callable[[Path], None]) -> Iterator[None]:
    """Add runner metadata before a stage directory becomes visible."""
    token = FINALIZER.set(finalize)
    try:
        yield
    finally:
        FINALIZER.reset(token)


def exchange(left: Path, right: Path) -> None:
    """Atomically exchange two existing directory entries."""
    libc = ctypes.CDLL(None, use_errno=True)
    rename = libc.renameat2
    rename.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    rename.restype = ctypes.c_int
    if rename(
        AT_FDCWD,
        os.fsencode(left),
        AT_FDCWD,
        os.fsencode(right),
        RENAME_EXCHANGE,
    ):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(right))


def remove_pending(path: Path) -> None:
    """Remove a leftover pending directory, refusing other paths."""
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        msg = f"Unexpected stage work path: {path}"
        raise ValueError(msg)
    if path.exists():
        shutil.rmtree(path)


@contextmanager
def pending_directory(target: Path, *, preserve: bool) -> Iterator[Path]:
    """Build privately and replace the old generation atomically."""
    pending = target.with_name(f".polmorfex-{target.name}-pending")
    remove_pending(pending)
    if target.exists() and not target.is_dir():
        msg = f"Stage output is not a directory: {target}"
        raise ValueError(msg)
    pending.mkdir()
    try:
        if preserve and target.is_dir():
            shutil.copytree(target, pending, dirs_exist_ok=True)
        (pending / RUN_MANIFEST_FILENAME).unlink(missing_ok=True)
        yield pending
        if target.exists():
            exchange(pending, target)
        else:
            pending.rename(target)
    finally:
        remove_pending(pending)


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
    roots = {output.parent}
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
            roots.add(source.parent)
    return roots


def atomic_stage[O: StageOptions, R](
    factory: Callable[[], O], *, preserve: Callable[[O], bool] | None = None
) -> Callable[[Callable[[O | None], R]], Callable[[O | None], R]]:
    """Publish complete generations through a stage entry point."""

    def decorate(build: Callable[[O | None], R]) -> Callable[[O | None], R]:
        @wraps(build)
        def run(options: O | None = None) -> R:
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
