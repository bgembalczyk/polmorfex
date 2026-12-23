"""Type aliases and context variables shared by the table IO layer."""

from contextvars import ContextVar
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

YAML_DUMPER: type[yaml.CSafeDumper | yaml.SafeDumper] = getattr(
    yaml, "CSafeDumper", yaml.SafeDumper
)

# Context variables for atomic publication of stage directories.
HELD_ROOTS: ContextVar[frozenset[Path]] = ContextVar(
    "held_stage_roots", default=frozenset()
)
FINALIZER: ContextVar[Callable[[Path], None] | None] = ContextVar(
    "stage_finalizer", default=None
)
