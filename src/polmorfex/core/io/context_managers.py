"""Context managers for atomic publication of stage directories."""

import ctypes
import fcntl
import os
import shutil
import sys
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

from polmorfex.core.io.constants import (
    AT_FDCWD,
    RENAME_EXCHANGE,
    RENAME_SWAP,
    RUN_MANIFEST_FILENAME,
)
from polmorfex.core.io.types import FINALIZER, HELD_ROOTS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path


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
    if sys.platform == "darwin":
        rename = libc.renamex_np
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        failed = rename(os.fsencode(left), os.fsencode(right), RENAME_SWAP)
    else:
        rename = libc.renameat2
        rename.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        rename.restype = ctypes.c_int
        failed = rename(
            AT_FDCWD,
            os.fsencode(left),
            AT_FDCWD,
            os.fsencode(right),
            RENAME_EXCHANGE,
        )
    if failed:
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
