"""The rows derived from a tag, worked out once for each tag."""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.derived_rows.named_tuples import (
        BaseRule,
        DerivedRow,
    )


class TagRules:
    """The rows derived from a tag, worked out once for each tag."""

    def __init__(self, rules: Iterable[BaseRule]) -> None:
        """Compile the patterns of the ``rules``."""
        self._rules = tuple(
            (re.compile(rule.pattern), rule.rows) for rule in rules
        )
        self._known: dict[str, tuple[DerivedRow, ...]] = {}

    def rows_of(self, tag: str) -> tuple[DerivedRow, ...]:
        """Return the rows derived from a row with ``tag``."""
        known = self._known.get(tag)
        if known is None:
            known = self._known[tag] = tuple(self._derive(tag))
        return known

    def _derive(self, tag: str) -> Iterator[DerivedRow]:
        for pattern, rows in self._rules:
            match = pattern.fullmatch(tag)
            if match is None:
                continue
            for row in rows:
                derived = match.expand(row.tag)
                if any(base.fullmatch(derived) for base, _ in self._rules):
                    msg = f"Derived tag {derived!r} is itself a base tag"
                    raise ValueError(msg)
                yield row._replace(tag=derived)
