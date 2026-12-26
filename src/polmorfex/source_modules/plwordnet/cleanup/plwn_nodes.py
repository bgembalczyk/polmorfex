"""The plWordNet nodes by row, with their relations."""

from dataclasses import dataclass, field


@dataclass(slots=True)
class PlwnNodes:
    """The senses or synsets by row, and their active relations."""

    # The 1-based row of each full identifier.
    rows: dict[str, int] = field(default_factory=dict)
    # Whether the row may be in a sample, and its sample key.
    sampling: list[tuple[bool, str]] = field(default_factory=list)
    # The source row, the relation key and the full target identifier.
    relations: list[tuple[int, str, str]] = field(default_factory=list)
    # The source row and the deferred cells of each other relation.
    deferred: list[tuple[int, tuple[str, ...]]] = field(default_factory=list)
    # The full identifiers of the nodes which left with their record.
    aside: set[str] = field(default_factory=set)

    def add(self, node_id: str, sampling: tuple[bool, str]) -> int:
        """Give the next row to a node and return the row."""
        row = len(self.rows) + 1
        self._check_new(node_id)
        self.rows[node_id] = row
        self.sampling.append(sampling)
        return row

    def add_aside(self, node_id: str) -> None:
        """Remember a node which has no row."""
        self._check_new(node_id)
        self.aside.add(node_id)

    def _check_new(self, node_id: str) -> None:
        if node_id in self.rows or node_id in self.aside:
            msg = f"Repeated plWordNet identifier {node_id!r}"
            raise ValueError(msg)
