"""Helpers for parsing CLI argument lists (REF-397)."""

from typing import TYPE_CHECKING

from polmorfex.cli import app

if TYPE_CHECKING:
    from collections.abc import Callable

from typing import TYPE_CHECKING, Any, cast


def parse_cli(
    argv: list[str],
) -> tuple[Callable[..., None], dict[str, Any]]:
    """Return the handler and the option objects ``argv`` selects.

    Options that ``argv`` leaves out are missing from the mapping, as
    the handlers then build their defaults themselves.
    """
    handler, bound, _ = app.parse_args(argv, exit_on_error=False)
    return cast("Callable[..., None]", handler), dict(bound.arguments)
