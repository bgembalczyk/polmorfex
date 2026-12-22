"""Stage 00b normalization and streaming mergers for plWordNet."""

import json
from contextlib import ExitStack
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    SampledTsvWriter,
    escape,
    read_tsv_batches_arrow,
    unescape,
)
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.lifted_tables.constants import PLWN_DC
from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

PLWN_SOURCE = "plwordnet"
PLWN_SYNSET_PREFIX = "plwn-syn-"
PLWN_UNIT_PREFIX = "plwn-unt-"
PLWN_DC_TYPE_KEY = f"{PLWN_DC}type"
PLWN_DC_DESC_KEY = f"{PLWN_DC}description"

PLWN_SYNSETS_KEY = "plwordnet_synsets"
PLWN_SYNSET_COLUMNS: tuple[str, ...] = (
    "position",
    "id",
    "ili",
    "part_of_speech",
    "definition",
)
PLWN_SYNSET_SOURCE_COLUMNS: frozenset[str] = frozenset(
    {
        "record.attributes.ili",
        "record.attributes.partOfSpeech",
        "record.children.tag",
        "record.children.attributes.target",
        "record.children.attributes.relType",
        f"record.children.attributes.{PLWN_DC_DESC_KEY}",
        f"record.children.attributes.{PLWN_DC_TYPE_KEY}",
        "record.children.text",
    }
)
PLWN_SYNSET_REL_COLUMNS: tuple[str, ...] = (
    "synset_row",
    "rel_type",
    "target_synset_id",
    "dc_type",
)
PLWN_SYNSET_EX_COLUMNS: tuple[str, ...] = ("synset_row", "text")
PLWN_REL_TYPE_COLUMNS: tuple[str, ...] = ("dc_type", "dc_description")


def _strip_prefix(value: str, prefix: str, label: str) -> str:
    """Strip expected ``prefix`` from ``value`` or raise."""
    if not value.startswith(prefix):
        msg = f"Expected {label} with prefix {prefix!r}, got {value!r}"
        raise ValueError(msg)
    return value.removeprefix(prefix)


def _record_dc_pair(
    rel_types: dict[str, str], dc_type: str | None, dc_desc: str | None
) -> str:
    """Validate and record a ``dc:type -> dc:description`` pair."""
    if dc_type is None:
        if dc_desc is not None:
            msg = f"Unexpected dc:description without dc:type: {dc_desc!r}"
            raise ValueError(msg)
        return ""
    desc = dc_desc or ""
    prev = rel_types.get(dc_type)
    if prev is not None and prev != desc:
        msg = (
            f"Conflicting dc:description for {dc_type!r}: {prev!r} vs {desc!r}"
        )
        raise ValueError(msg)
    rel_types[dc_type] = desc
    return dc_type


def extract_plwn_synset(
    row: Mapping[str, str], rel_types: dict[str, str]
) -> tuple[
    tuple[str, str, str, str, str],
    list[tuple[str, str, str]],
    list[str],
]:
    """Flatten one active plWordNet synset row to normalized tuples."""
    raw_id = row["id"]
    short_id = _strip_prefix(raw_id, PLWN_SYNSET_PREFIX, "synset id")
    ili = str(json.loads(row["record.attributes.ili"]))
    pos = str(json.loads(row["record.attributes.partOfSpeech"]))
    definition = ""
    relations: list[tuple[str, str, str]] = []
    examples: list[str] = []

    raw_tags = row.get("record.children.tag", "")
    if raw_tags:
        tags = cast("list[str]", json.loads(raw_tags))
        targets = cast(
            "list[str | None]",
            json.loads(row["record.children.attributes.target"]),
        )
        rels = cast(
            "list[str | None]",
            json.loads(row["record.children.attributes.relType"]),
        )
        descs = cast(
            "list[str | None]",
            json.loads(row[f"record.children.attributes.{PLWN_DC_DESC_KEY}"]),
        )
        types = cast(
            "list[str | None]",
            json.loads(row[f"record.children.attributes.{PLWN_DC_TYPE_KEY}"]),
        )
        texts = cast(
            "list[str | None]", json.loads(row["record.children.text"])
        )
        seen_ex = False
        for idx, tag in enumerate(tags):
            if tag == "Definition":
                if idx != 0:
                    msg = f"Definition at index {idx} in {raw_id!r}"
                    raise ValueError(msg)
                definition = str(texts[idx])
            elif tag == "SynsetRelation":
                if seen_ex:
                    msg = f"SynsetRelation after Example in {raw_id!r}"
                    raise ValueError(msg)
                tgt = _strip_prefix(
                    str(targets[idx]), PLWN_SYNSET_PREFIX, "SynsetRelation"
                )
                rel_type = str(rels[idx])
                dc_type = _record_dc_pair(rel_types, types[idx], descs[idx])
                relations.append((rel_type, tgt, dc_type))
            elif tag == "Example":
                seen_ex = True
                examples.append(str(texts[idx]))
            else:
                msg = f"Unexpected synset child tag {tag!r} in {raw_id!r}"
                raise ValueError(msg)
    return (
        (row["position"], short_id, escape(ili), pos, escape(definition)),
        relations,
        examples,
    )


def load_relation_types(path: Path) -> dict[str, str]:
    """Load ``dc_type -> dc_description`` lookup dictionary."""
    lookup: dict[str, str] = {}
    for batch in read_tsv_batches_arrow(path, list(PLWN_REL_TYPE_COLUMNS)):
        types = cast("list[str]", batch.column("dc_type").to_pylist())
        descs = cast("list[str]", batch.column("dc_description").to_pylist())
        for dc_type, dc_desc in zip(types, descs, strict=True):
            lookup[unescape(dc_type)] = unescape(dc_desc)
    return lookup


def _iter_synset_relations(
    path: Path,
) -> Iterator[tuple[int, list[tuple[str, str, str]]]]:
    """Stream ``(synset_row, [(rel_type, target, dc_type), ...])``."""
    current: int | None = None
    items: list[tuple[str, str, str]] = []
    for batch in read_tsv_batches_arrow(path, list(PLWN_SYNSET_REL_COLUMNS)):
        rows = cast("list[str]", batch.column("synset_row").to_pylist())
        rtypes = cast("list[str]", batch.column("rel_type").to_pylist())
        tgts = cast("list[str]", batch.column("target_synset_id").to_pylist())
        dtypes = cast("list[str]", batch.column("dc_type").to_pylist())
        for r_s, rt, tg, dt in zip(rows, rtypes, tgts, dtypes, strict=True):
            r_num = int(r_s)
            if current is not None and r_num != current:
                yield current, items
                items = []
            current = r_num
            items.append((unescape(rt), unescape(tg), unescape(dt)))
    if current is not None:
        yield current, items


def _iter_synset_examples(path: Path) -> Iterator[tuple[int, list[str]]]:
    """Stream ``(synset_row, [example_text, ...])``."""
    current: int | None = None
    items: list[str] = []
    for batch in read_tsv_batches_arrow(path, list(PLWN_SYNSET_EX_COLUMNS)):
        rows = cast("list[str]", batch.column("synset_row").to_pylist())
        texts = cast("list[str]", batch.column("text").to_pylist())
        for r_s, tx in zip(rows, texts, strict=True):
            r_num = int(r_s)
            if current is not None and r_num != current:
                yield current, items
                items = []
            current = r_num
            items.append(unescape(tx))
    if current is not None:
        yield current, items


class PlWordNetSynsetMerger:
    """Stream normalized plWordNet synset companions into ``record``."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open iterators for synset relations and examples."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_SYNSETS_KEY)
        self._active = meta is not None
        self._prefix = PLWN_SYNSET_PREFIX
        self._rel_types: dict[str, str] = {}
        self._rel_stream: Iterator[tuple[int, list[tuple[str, str, str]]]] = (
            iter(())
        )
        self._rel_head: tuple[int, list[tuple[str, str, str]]] | None = None
        self._ex_stream: Iterator[tuple[int, list[str]]] = iter(())
        self._ex_head: tuple[int, list[str]] | None = None
        if meta is None:
            return
        self._prefix = str(meta.get("synset_id_prefix", PLWN_SYNSET_PREFIX))
        table_rel = str(summary["path"])
        if rt_meta := meta.get("relation_types_file"):
            rt_path = resolve_dictionary_path(
                table_path, table_rel, str(rt_meta["path"])
            )
            self._rel_types = load_relation_types(rt_path)
        if rel_meta := meta.get("relations_file"):
            rel_path = resolve_dictionary_path(
                table_path, table_rel, str(rel_meta["path"])
            )
            self._rel_stream = _iter_synset_relations(rel_path)
            self._rel_head = next(self._rel_stream, None)
        if ex_meta := meta.get("examples_file"):
            ex_path = resolve_dictionary_path(
                table_path, table_rel, str(ex_meta["path"])
            )
            self._ex_stream = _iter_synset_examples(ex_path)
            self._ex_head = next(self._ex_stream, None)

    @property
    def active(self) -> bool:
        """Return whether synset reconstruction is active."""
        return self._active

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild ``id`` and ``record`` for 1-based ``row_num``."""
        if not self._active:
            return
        ili = unescape(cells.pop("ili", ""))
        pos = cells.pop("part_of_speech", "")
        definition = unescape(cells.pop("definition", ""))
        cells["id"] = f"{self._prefix}{cells['id']}"

        children: list[dict[str, object]] = []
        if definition:
            children.append({"tag": "Definition", "text": definition})
        if self._rel_head is not None and self._rel_head[0] == row_num:
            for rel_type, target, dc_type in self._rel_head[1]:
                attrs: dict[str, str] = {
                    "target": f"{self._prefix}{target}",
                    "relType": rel_type,
                }
                if dc_type:
                    attrs[PLWN_DC_DESC_KEY] = self._rel_types[dc_type]
                    attrs[PLWN_DC_TYPE_KEY] = dc_type
                children.append({"tag": "SynsetRelation", "attributes": attrs})
            self._rel_head = next(self._rel_stream, None)
        if self._ex_head is not None and self._ex_head[0] == row_num:
            children.extend(
                {"tag": "Example", "text": text} for text in self._ex_head[1]
            )
            self._ex_head = next(self._ex_stream, None)

        node: dict[str, object] = {
            "attributes": {"ili": ili, "partOfSpeech": pos}
        }
        if children:
            node["children"] = children
        cells["record"] = json_text(node)


def _open_sampled_tsv(
    stack: ExitStack, target: Path, columns: tuple[str, ...]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for a plWordNet companion TSV."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        list(columns),
        public_sources=0,
    )


def write_plwn_relation_types(
    root: Path,
    directory: Path,
    rel_types: Mapping[str, str],
    *,
    public: bool = True,
) -> dict[str, Any] | None:
    """Write shared ``relation_types.tsv`` and return its summary."""
    if not rel_types:
        return None
    target = directory / "relation_types.tsv"
    with ExitStack() as stack:
        writer = _open_sampled_tsv(stack, target, PLWN_REL_TYPE_COLUMNS)
        for dc_type, dc_desc in sorted(rel_types.items()):
            pair = (escape(dc_type), escape(dc_desc))
            writer.write_public(
                pair,
                [*pair, PLWN_SOURCE] if public else None,
                sampled=True,
                key=dc_type,
            )
    entry = writer.summary(root)
    entry["columns"] = list(PLWN_REL_TYPE_COLUMNS)
    entry["json_columns"] = []
    return entry


@dataclass(slots=True)
class PlWordNetSynsetWriter:
    """Write normalized plWordNet synset companion tables."""

    root: Path
    directory: Path
    rel_types: dict[str, str]
    public: bool = True
    rel_writer: SampledTsvWriter | None = None
    ex_writer: SampledTsvWriter | None = None
    rel_rows: int = 0
    ex_rows: int = 0
    stripped_defs: int = 0
    stripped_examples: int = 0
    _seen_types: set[str] = field(default_factory=set)

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, str, str, str, str]:
        """Extract one synset row and stream relations/examples."""
        flat, relations, examples = extract_plwn_synset(row, self.rel_types)
        if relations:
            if self.rel_writer is None:
                self.rel_writer = _open_sampled_tsv(
                    stack,
                    self.directory / "synset_relations.tsv",
                    PLWN_SYNSET_REL_COLUMNS,
                )
            self.rel_rows += 1
            for rel_type, target, dc_type in relations:
                if dc_type:
                    self._seen_types.add(dc_type)
                vals = (
                    str(row_num),
                    escape(rel_type),
                    escape(target),
                    escape(dc_type),
                )
                self.rel_writer.write_public(
                    vals,
                    [*vals, PLWN_SOURCE] if self.public else None,
                    sampled=sampled,
                    key=key,
                )
        if examples:
            if self.ex_writer is None:
                self.ex_writer = _open_sampled_tsv(
                    stack,
                    self.directory / "synset_examples.tsv",
                    PLWN_SYNSET_EX_COLUMNS,
                )
            self.ex_rows += 1
            for text in examples:
                vals_ex = (str(row_num), escape(text))
                self.ex_writer.write_public(
                    vals_ex,
                    [*vals_ex, PLWN_SOURCE] if self.public else None,
                    sampled=sampled,
                    key=key,
                )
        return flat

    def summary(
        self, rel_types_summary: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Build ``plwordnet_synsets`` SUMMARY metadata."""
        entry: dict[str, Any] = {"synset_id_prefix": PLWN_SYNSET_PREFIX}
        if self.rel_writer is not None:
            rmeta = self.rel_writer.summary(self.root)
            rmeta["columns"] = list(PLWN_SYNSET_REL_COLUMNS)
            rmeta["json_columns"] = []
            rmeta["affected_rows"] = self.rel_rows
            entry["relations_file"] = rmeta
        if self.ex_writer is not None:
            emeta = self.ex_writer.summary(self.root)
            emeta["columns"] = list(PLWN_SYNSET_EX_COLUMNS)
            emeta["json_columns"] = []
            emeta["affected_rows"] = self.ex_rows
            entry["examples_file"] = emeta
        if rel_types_summary is not None and self._seen_types:
            entry["relation_types_file"] = rel_types_summary
        return entry
