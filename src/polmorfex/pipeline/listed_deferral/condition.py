"""One condition of the user's lists."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Condition:
    """Defer a record whose ``column`` passes ``test``."""

    reason: str
    column: str
    test: Literal["filled", "empty", "repeated"] = "filled"

    def holds(self, cell: str, repeated: frozenset[str]) -> bool:
        """Tell whether ``cell`` meets the condition."""
        if self.test == "empty":
            return not cell
        return bool(cell) and (self.test == "filled" or cell in repeated)
