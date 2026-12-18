"""The ``TsvSampling`` dataclass."""

from dataclasses import dataclass

from polmorfex.core.sampling.constants import DEFAULT_SAMPLE_MODULUS


@dataclass(frozen=True, slots=True)
class TsvSampling:
    """Open-source mask and stable selection parameters for a table."""

    public_sources: int
    modulus: int = DEFAULT_SAMPLE_MODULUS
    key_columns: int = 1
    constants: bool = False
