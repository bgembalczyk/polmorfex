"""Named result types of the etymology cleanup functions."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.etymology_cleanup.etymology_node import (
        EtymologyNode,
    )


@dataclass(slots=True)
class SplitModifiers:
    """Head and top-level modifiers split from one expression."""

    head: str
    modifiers: list[str]


@dataclass(slots=True)
class CleanedEtymologyArg:
    """Cleaned text of one argument and its extracted nodes."""

    text: str
    nodes: list[EtymologyNode]


@dataclass(slots=True)
class DeduplicatedTemplates:
    """Row with deduplicated templates and reindexed nodes."""

    row: dict[str, str]
    nodes: tuple[EtymologyNode, ...]


@dataclass(slots=True)
class CleanedTemplate:
    """Cleaned values, nodes and bad columns of one template."""

    values: dict[str, object]
    nodes: list[EtymologyNode]
    bad_columns: list[str]


@dataclass(slots=True)
class CleanedEtymologyRow:
    """Updated row, extracted nodes and bad columns of one row."""

    row: dict[str, str]
    nodes: tuple[EtymologyNode, ...]
    bad_columns: tuple[str, ...]
