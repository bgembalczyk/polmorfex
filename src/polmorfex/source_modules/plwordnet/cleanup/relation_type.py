"""Attributes shared by the relation types of plWordNet."""

from typing import NamedTuple


class RelationType(NamedTuple):
    """The attributes shared by the relations of one key."""

    rel_type: str
    dc_type: str
    dc_identifier: str
    dc_description: str
    inverse: str
