"""Etymology sidecars of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.etymology_cleanup import (
    DEFERRED_LINK_COLUMNS,
    DEFERRED_LINK_JSON_COLUMNS,
    DEFERRED_LINKS_KEY,
    ETYMOLOGY_LINK_COLUMNS,
    ETYMOLOGY_LINKS_KEY,
    ETYMOLOGY_NODE_COLUMNS,
    ETYMOLOGY_NODE_DEFAULTS,
    GLOSSARY_LINKS,
    LINK_WITHOUT_LANGUAGE_REASON,
    EtymologyLinkRow,
    EtymologyNode,
    extract_etymology_links,
    strip_tsv_column,
)
from polmorfex.pipeline.kaikki_deferral import (
    LINK_WITH_SENSE_REASON,
    LINK_WITH_TARGET_PAGE_REASON,
    NODE_TABLE,
    DeferredCells,
    node_reason,
)
from polmorfex.pipeline.kaikki_en_cleanup import KAIKKI_EN_SOURCE, link_reasons
from polmorfex.pipeline.singleton_lists import (
    DEFER_METADATA_COLUMNS,
    DEFERRED_DIRNAME,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class EtymologySidecars:
    """Etymology sidecar writers: nodes, links and deferred links."""

    files: TableFiles
    layout: ColumnLayout
    etymology_nodes: dict[str, TableTsvWriter] = field(default_factory=dict)
    etymology_nodes_rows: dict[str, int] = field(default_factory=dict)
    etymology_nodes_paths: dict[str, Path] = field(default_factory=dict)
    etymology_nodes_varying: dict[str, set[str]] = field(default_factory=dict)
    etymology_links: dict[str, TableTsvWriter] = field(default_factory=dict)
    etymology_links_rows: dict[str, int] = field(default_factory=dict)
    deferred_links: dict[str, TableTsvWriter] = field(default_factory=dict)
    deferred_link_reasons: dict[str, dict[str, int]] = field(
        default_factory=dict
    )

    def write_etymology_nodes(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, tuple[EtymologyNode, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream structured etymology nodes to ``etymology_nodes``."""
        part, active_target = location
        record_row, nodes = payload
        if part not in self.etymology_nodes:
            fname = self.layout.sidecar_name(
                part, f"etymology_nodes{TSV_SUFFIX}"
            )
            target = active_target.with_name(fname)
            self.etymology_nodes[part] = TableTsvWriter.open(
                stack,
                target,
                list(ETYMOLOGY_NODE_COLUMNS),
                self.files.dropped(target),
            )
            self.etymology_nodes_paths[part] = target
        writer = self.etymology_nodes[part]
        self.etymology_nodes_rows[part] = (
            self.etymology_nodes_rows.get(part, 0) + 1
        )
        varying = self.etymology_nodes_varying.setdefault(part, set())
        for node in nodes:
            values = node.to_cells(record_row)
            cells = dict(zip(ETYMOLOGY_NODE_COLUMNS, values, strict=True))
            varying.update(
                column
                for column, default in ETYMOLOGY_NODE_DEFAULTS.items()
                if cells[column] != default
            )
            self.files.write_row(writer, values, sampling)

    def split_nodes(
        self, record_row: int, nodes: tuple[EtymologyNode, ...]
    ) -> tuple[tuple[EtymologyNode, ...], list[DeferredCells]]:
        """Split ``nodes`` into kept ones and the listed ones."""
        kept: list[EtymologyNode] = []
        items: list[DeferredCells] = []
        terms = self.layout.listed.terms if self.layout.listed else set()
        for node in nodes:
            reason, column = node_reason(node, len(nodes), terms)
            if reason:
                cells = node.to_cells(record_row)[1:]
                items.append(DeferredCells(NODE_TABLE, cells, reason, column))
            else:
                kept.append(node)
        return tuple(kept), items

    def _split_links(
        self, row: dict[str, str], links: tuple[EtymologyLinkRow, ...]
    ) -> tuple[list[EtymologyLinkRow], list[tuple[EtymologyLinkRow, str]]]:
        """Split ``links`` into kept ones and deferred ones."""
        named = [link for link in links if not link.without_language]
        reasons = (
            link_reasons(
                row,
                [link.display for link in named],
                GLOSSARY_LINKS.get(self.files.source, frozenset()),
            )
            if self.files.source == KAIKKI_EN_SOURCE
            else [""] * len(named)
        )
        found = dict(
            zip((link.link_index for link in named), reasons, strict=True)
        )
        kept: list[EtymologyLinkRow] = []
        deferred: list[tuple[EtymologyLinkRow, str]] = []
        for link in links:
            reason = found.get(link.link_index, LINK_WITHOUT_LANGUAGE_REASON)
            if not reason and self.layout.listed is not None:
                _, _, _, page, _, sense = link.to_cells(0)
                if page:
                    reason = LINK_WITH_TARGET_PAGE_REASON
                elif sense:
                    reason = LINK_WITH_SENSE_REASON
            if reason:
                deferred.append((link, reason))
            else:
                kept.append(link)
        return kept, deferred

    def write_etymology_links(
        self,
        stack: ExitStack,
        location: tuple[str, str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream extracted ``etymology_links`` to relational TSV."""
        _main_part, part, active_target = location
        if not (
            self.layout.clean_etymology
            and self.layout.part_has_col(part, "etymology_links")
        ):
            return
        record_row, row = record
        links = extract_etymology_links(row.get("etymology_links", ""))
        link_rows, deferred = self._split_links(row, links)
        if deferred:
            self.write_deferred_links(
                stack, (part, active_target), (record_row, deferred), sampling
            )
        if not link_rows:
            return
        writer = self.files.sidecar_writer(
            stack,
            self.etymology_links,
            (part, active_target),
            ("etymology_links", ETYMOLOGY_LINK_COLUMNS),
        )
        self.etymology_links_rows[part] = (
            self.etymology_links_rows.get(part, 0) + 1
        )
        for link in link_rows:
            values = link.to_cells(record_row)
            self.files.write_row(writer, values, sampling)

    def write_deferred_links(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, list[tuple[EtymologyLinkRow, str]]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream the deferred links to their TSV."""
        part, active_target = location
        record_row, links = payload
        deferred_target = (
            self.files.root
            / DEFERRED_DIRNAME
            / active_target.relative_to(self.files.root)
        )
        writer = self.files.sidecar_writer(
            stack,
            self.deferred_links,
            (part, deferred_target),
            (
                "etymology_links",
                (*DEFERRED_LINK_COLUMNS, *DEFER_METADATA_COLUMNS),
            ),
        )
        counts = self.deferred_link_reasons.setdefault(part, {})
        columns = {
            LINK_WITHOUT_LANGUAGE_REASON: "anchor",
            LINK_WITH_TARGET_PAGE_REASON: "target_page",
            LINK_WITH_SENSE_REASON: "anchor",
        }
        for link, reason in links:
            values = (
                *link.to_deferred_cells(record_row),
                reason,
                columns.get(reason, "display"),
            )
            self.files.write_row(writer, values, sampling)
            counts[reason] = counts.get(reason, 0) + 1

    def apply_etymology_links_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach ``etymology_links.tsv`` summary metadata."""
        if part in self.etymology_links:
            summary[ETYMOLOGY_LINKS_KEY] = self.etymology_links[
                part
            ].etymology_links_summary(
                self.files.root,
                self.etymology_links_rows[part],
            )
        if writer := self.deferred_links.get(part):
            entry = writer.summary(self.files.root)
            entry["columns"] = [
                *DEFERRED_LINK_COLUMNS,
                *DEFER_METADATA_COLUMNS,
            ]
            entry["json_columns"] = list(DEFERRED_LINK_JSON_COLUMNS)
            entry["reasons"] = dict(
                sorted(self.deferred_link_reasons[part].items())
            )
            summary[DEFERRED_LINKS_KEY] = entry

    def constant_node_columns(self, part: str) -> tuple[str, ...]:
        """Return node columns holding only their default cell."""
        varying = self.etymology_nodes_varying.get(part, set())
        return tuple(c for c in ETYMOLOGY_NODE_DEFAULTS if c not in varying)

    def finalize_etymology_nodes(self) -> None:
        """Strip constant node columns after writers close."""
        for part, node_path in self.etymology_nodes_paths.items():
            for column in self.constant_node_columns(part):
                strip_tsv_column(node_path, column)
                strip_tsv_column(
                    node_path.with_name(f"sample_{node_path.name}"), column
                )
