"""The ``MergeInputs`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import Derivations


@dataclass(frozen=True, slots=True)
class MergeInputs:
    """Every input of one ``merge_polish_wfn`` call."""

    derivations: Derivations
    sources_dir: Path
    downloads_dir: Path
    allowed: frozenset[str]
    links: Iterable[Pair] | None = None
    source_ids: frozenset[str] | None = None
    affixes: tuple[set[tuple[str, str]], dict[tuple[str, str], str]] | None = (
        None
    )
