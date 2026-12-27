"""Lazy loading of the installed source packages."""

from importlib import import_module

from polmorfex.core.source_registry.constants import (
    SOURCE_MODULES_PACKAGE,
    STATE,
)


def ensure_loaded() -> None:
    """Import every installed source package exactly once.

    Reads made while the packages are still being imported see the
    entries registered so far and do not start a second import.
    """
    if STATE["loaded"] or STATE["loading"]:
        return
    STATE["loading"] = True
    try:
        import_module(SOURCE_MODULES_PACKAGE)
    finally:
        STATE["loading"] = False
    STATE["loaded"] = True


__all__ = ["ensure_loaded"]
