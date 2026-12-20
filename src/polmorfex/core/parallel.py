"""Ordered mapping over inputs, in this process or in a pool."""

import os
from concurrent.futures import ProcessPoolExecutor
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator


def worker_count(requested: int | None) -> int:
    """Return the number of processes to use."""
    if requested is None:
        return os.process_cpu_count() or 1
    return max(1, requested)


def parallel_map[T, R, *Ts](
    function: Callable[[T], R],
    items: list[T],
    workers: int,
    *,
    setup: tuple[Callable[[*Ts], None], tuple[*Ts]] | None = None,
    buffersize: int | None = None,
) -> Iterator[R]:
    """Yield ``function(item)`` in order, one result at a time.

    ``setup`` is ``(function, args)``, run once in each process.
    ``buffersize`` bounds in-flight tasks in the worker pool (defaults
    to ``workers * 2``).
    """
    if workers <= 1:
        if setup is not None:
            setup[0](*setup[1])
        yield from map(function, items)
        return
    limit = workers * 2 if buffersize is None else buffersize
    executor = (
        ProcessPoolExecutor(max_workers=workers)
        if setup is None
        else ProcessPoolExecutor(
            max_workers=workers, initializer=setup[0], initargs=setup[1]
        )
    )
    with executor as pool:
        yield from pool.map(function, items, buffersize=limit)
