"""Leave out the usual value of a column where another column allows it.

For the rows of some classes (the leading part of ``from_column``) an
empty cell means the default value, and a marker means that the source
has no value. In the other rows an empty cell is just an empty cell.

Re-exports the public API of the
:mod:`polmorfex.pipeline.conditional_defaults` package.
"""

from polmorfex.pipeline.conditional_defaults.conditional_default import (
    ConditionalDefault,
)
from polmorfex.pipeline.conditional_defaults.constants import (
    CONDITIONAL_DEFAULTS_KEY,
)
from polmorfex.pipeline.conditional_defaults.functions import (
    conditional_defaults_for,
    encode_defaults,
)
from polmorfex.pipeline.conditional_defaults.registry import (
    CONDITIONAL_DEFAULTS,
)

__all__ = [
    "CONDITIONAL_DEFAULTS",
    "CONDITIONAL_DEFAULTS_KEY",
    "ConditionalDefault",
    "conditional_defaults_for",
    "encode_defaults",
]
