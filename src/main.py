"""Sample entry script for polmorfex."""

import sys


def print_hi(name: str) -> None:
    """Write a greeting for ``name`` to standard output."""
    sys.stdout.write(f"Hi, {name}\n")


if __name__ == "__main__":
    print_hi("PyCharm")
