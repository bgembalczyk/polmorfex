"""The ``DerivationalSplits`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DerivationalSplits:
    """Active derivational segmentation maps for span construction."""

    prefix: dict[str, str]
    suffix: dict[str, str]
    prefix_suffix: dict[str, str]
