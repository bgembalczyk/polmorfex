"""Holds a loaded lookup dictionary for stage 00b form cleanup."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LoadedDictionary:
    """Loaded lookup dictionary and reconstruction options."""

    lookup: dict[str, str]
    element_wise: bool = False
    implicit_tag: str = ""
    sorted_list: bool = False
