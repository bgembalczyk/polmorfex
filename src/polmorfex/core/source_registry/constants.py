"""Constants of the lazy per-source registry package."""

from typing import Final

SOURCE_MODULES_PACKAGE: Final = "polmorfex.source_modules"

#: The state is one shared dict, changed only by ``ensure_loaded``.
STATE: Final = {"loading": False, "loaded": False}

__all__ = ["SOURCE_MODULES_PACKAGE", "STATE"]
