"""Export of the plWordNet companion tables and links."""

from typing import TYPE_CHECKING

from polmorfex.source_modules.plwordnet.cleanup.constants import (
    PLWN_ENTRY_SOURCE_COLUMNS,
    PLWN_SOURCE,
    PLWN_SYNSET_SOURCE_COLUMNS,
)
from polmorfex.source_modules.plwordnet.cleanup.functions import (
    write_plwn_links,
)
from polmorfex.source_modules.plwordnet.cleanup.plwn_entry_writer import (
    PlWordNetEntryWriter,
)
from polmorfex.source_modules.plwordnet.cleanup.plwn_state import PlwnState
from polmorfex.source_modules.plwordnet.cleanup.plwn_synset_writer import (
    PlWordNetSynsetWriter,
)

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any

    from polmorfex.pipeline.source_words.hooks import TableEncoder


class PlWordNetExport:
    """Hold the export state of the plWordNet source."""

    def __init__(self) -> None:
        """Start with an empty export state."""
        self.state = PlwnState()

    def encoder(
        self,
        location: tuple[Path, Path],
        table: str,
        columns: list[str],
        *,
        public: bool,
    ) -> TableEncoder | None:
        """Create a plWordNet synset or entry writer when applicable."""
        root, directory = location
        col_set = set(columns)
        if table == "synsets" and col_set >= PLWN_SYNSET_SOURCE_COLUMNS:
            return PlWordNetSynsetWriter(
                root=root,
                directory=directory,
                state=self.state,
                public=public,
            )
        if table == "lexical_entries" and col_set >= PLWN_ENTRY_SOURCE_COLUMNS:
            return PlWordNetEntryWriter(
                root=root,
                directory=directory,
                state=self.state,
                public=public,
            )
        return None

    def finish(
        self,
        root: Path,
        tables: dict[str, dict[str, dict[str, Any]]],
        *,
        public: bool,
    ) -> None:
        """Write the plWordNet tables of all rows and link them.

        Each main table also gets the path of the other one.
        """
        entries = write_plwn_links(
            root, root / PLWN_SOURCE, self.state, public=public
        )
        for file_tables in tables.values():
            for table in file_tables.values():
                for key in table.keys() & entries.keys():
                    links, deferred = entries[key]
                    table[key] |= links | {
                        f"{name}_file": {"path": other["path"]}
                        for name, other in file_tables.items()
                        if other is not table
                    }
                    table.update(deferred)
