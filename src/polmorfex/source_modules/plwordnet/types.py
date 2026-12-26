"""Type aliases of the plWordNet source module."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

    from polmorfex.pipeline.lifted_tables.row import Row

# A plWordNet sense relation: source id, target id, the
# <SenseRelation> element, the relation kind, and the origin row.
type SenseRelation = tuple[str, str, Element, str, Row]
