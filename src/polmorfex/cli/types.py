"""Argument types and type aliases of the command line interface."""

import argparse
from functools import partial
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

type AddParser = Callable[..., argparse.ArgumentParser]


def int_in_range(value: str, low: int, high: int | None = None) -> int:
    """Parse ``value`` as an integer within ``low`` and ``high``."""
    try:
        number = int(value)
    except ValueError:
        msg = f"invalid integer: {value!r}"
        raise argparse.ArgumentTypeError(msg) from None
    if number < low or (high is not None and number > high):
        msg = f"{number} is out of range"
        raise argparse.ArgumentTypeError(msg)
    return number


positive_int = partial(int_in_range, low=1)
