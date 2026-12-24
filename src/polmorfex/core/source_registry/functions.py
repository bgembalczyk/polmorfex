"""Lazy loading of the installed source packages.

The state is one shared dict, changed only by ``ensure_loaded``.
"""

from importlib import import_module

from polmorfex.core.source_registry.constants import SOURCE_MODULES_PACKAGE

STATE = {"loading": False, "loaded": False}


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


__all__ = ["STATE", "ensure_loaded"]
