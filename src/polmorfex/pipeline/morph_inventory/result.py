"""The ``MorphInventoryResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class MorphInventoryResult:
    """Summary of a completed morph inventory build."""

    word_morphs_path: Path
    prefixes_path: Path
    suffixes_path: Path
    interfixes_path: Path
    separators_path: Path
    clitics_path: Path
    endings_path: Path
    stems_path: Path
    morph_roles_path: Path
    summary_path: Path
    word_rows: int
    unique_words: int
    dual_analysis_words: int
    prefixes: int
    suffixes: int
    interfixes: int
    separators: int
    clitics: int
    endings: int
    stems: int
    multi_role_morphs: int
    elapsed_seconds: float
