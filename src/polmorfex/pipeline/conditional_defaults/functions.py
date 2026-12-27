"""Functions of the conditional-defaults package."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.conditional_defaults.registry import (
    CONDITIONAL_DEFAULTS,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.conditional_defaults.conditional_default import (
        ConditionalDefault,
    )


def conditional_defaults_for(
    source: str, columns: Sequence[str]
) -> tuple[ConditionalDefault, ...]:
    """Return the rules of ``source`` whose columns are present."""
    return tuple(
        rule
        for rule in CONDITIONAL_DEFAULTS.get(source, ())
        if {rule.column, rule.from_column} <= set(columns)
    )


def encode_defaults(
    rules: Sequence[ConditionalDefault], row: dict[str, str]
) -> None:
    """Leave out the default values of ``row``."""
    for rule in rules:
        rule.encode_into(row)


__all__ = ["conditional_defaults_for", "encode_defaults"]
