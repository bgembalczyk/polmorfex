"""Type aliases of the command line interface."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable

type AddParser = Callable[..., argparse.ArgumentParser]
