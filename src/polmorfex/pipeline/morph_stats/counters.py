"""Counting and formatting helpers of the ``morph_stats`` stage."""

from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL

if TYPE_CHECKING:
    from collections import Counter

    from polmorfex.pipeline.types import ExampleKey


def add_example(
    examples: list[ExampleKey],
    candidate: ExampleKey,
    limit: int,
) -> None:
    """Add ``candidate`` to ``examples``, keeping at most ``limit``."""
    for index, item in enumerate(examples):
        if item[3] == candidate[3]:
            examples[index] = (*item[:4], item[4] | candidate[4])
            return
    if len(examples) < limit:
        examples.append(candidate)
        examples.sort()
        return
    if candidate < examples[-1]:
        examples[-1] = candidate
        examples.sort()


def format_counter(counts: Counter[str]) -> str:
    """Format ``counts`` as ``key:count`` pairs, most frequent first."""
    if not counts:
        return EMPTY_CELL
    items = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return ",".join(f"{key}:{count}" for key, count in items)


def format_examples(examples: list[ExampleKey]) -> str:
    """Format the example words as a comma-separated cell."""
    if not examples:
        return EMPTY_CELL
    return ",".join(item[3] for item in examples)


def add_pos(counter: Counter[str], pos: str) -> None:
    """Count each tag of the comma-separated ``pos``."""
    if not pos or pos == EMPTY_CELL:
        return
    for tag in pos.split(","):
        if tag:
            counter[intern(tag)] += 1


def add_gram_classes(counter: Counter[str], tags: str) -> None:
    """Count the grammatical classes of the ``|``-separated ``tags``."""
    if not tags or tags == EMPTY_CELL:
        return
    seen: set[str] = set()
    for tag in tags.split("|"):
        head = tag.split(":", 1)[0]
        if head and head not in seen:
            seen.add(head)
            counter[intern(head)] += 1
