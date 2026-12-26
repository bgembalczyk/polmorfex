"""Attributes shared by the relation types of plWordNet."""

from typing import NamedTuple

from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_DC_DESC_KEY,
    PLWN_DC_ID_KEY,
    PLWN_DC_TYPE_KEY,
)


class RelationType(NamedTuple):
    """The attributes shared by the relations of one key."""

    rel_type: str
    dc_type: str
    dc_identifier: str
    dc_description: str
    inverse: str

    def attributes(self) -> dict[str, str]:
        """Return the attributes as the source writes them."""
        pairs = (
            ("relType", self.rel_type),
            (PLWN_DC_DESC_KEY, self.dc_description),
            (PLWN_DC_ID_KEY, self.dc_identifier),
            (PLWN_DC_TYPE_KEY, self.dc_type),
        )
        return {key: value for key, value in pairs if value}
