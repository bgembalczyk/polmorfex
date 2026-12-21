"""The ``TsvSampling`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import DEFAULT_SAMPLE_MODULUS
from polmorfex.core.sampling import in_canary_sample

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True, slots=True)
class TsvSampling:
    """Open-source mask and stable selection parameters for a table."""

    public_sources: int
    modulus: int = DEFAULT_SAMPLE_MODULUS
    key_columns: int = 1
    constants: bool = False

    def includes(self, values: Sequence[str]) -> bool:
        """Return True if the row's key belongs to the stable sample.

        The key joins the first ``key_columns`` cells. Only the
        initial selection happens here; thinning an oversized sample
        stays with the writer.
        """
        key = "\t".join(values[: self.key_columns])
        return in_canary_sample(key, self.modulus)
