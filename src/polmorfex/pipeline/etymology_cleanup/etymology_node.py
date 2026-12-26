"""Structured node of an extracted etymology tree."""

from dataclasses import dataclass

from polmorfex.core.io import (
    json_text,
)


@dataclass(frozen=True, slots=True)
class EtymologyNode:
    """One structured node in an extracted etymology tree."""

    template_index: int
    template_name: str
    arg_index: int
    node_id: int
    parent_node_id: int | None
    relation: str
    lang: str
    term: str
    sense_id: str
    alt: str
    gloss: str
    uncertain: bool

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this node as a TSV row tuple."""
        return (
            str(record_row),
            str(self.template_index),
            json_text(self.template_name),
            str(self.arg_index),
            str(self.node_id),
            str(self.parent_node_id)
            if self.parent_node_id is not None
            else "",
            json_text(self.relation) if self.relation else "",
            json_text(self.lang) if self.lang else "",
            json_text(self.term) if self.term else "",
            "true" if self.uncertain else "false",
        )
