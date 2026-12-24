"""Entry point of the polmorfex CLI."""

import gc
import sys
from typing import TYPE_CHECKING

from cyclopts import CycloptsError

from polmorfex.cli.app import app
from polmorfex.sources import SourceError

if TYPE_CHECKING:
    from collections.abc import Sequence

USAGE_ERROR = 2


def main(argv: Sequence[str] | None = None) -> None:
    """Run the polmorfex CLI."""
    # Stages hold millions of acyclic containers; the cycle collector
    # only rescans them.
    gc.disable()
    try:
        app(None if argv is None else list(argv), exit_on_error=False)
    except CycloptsError as exc:
        raise SystemExit(USAGE_ERROR) from exc
    except (SourceError, OSError, ValueError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        raise SystemExit(1) from exc
