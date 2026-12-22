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
PLWN_ENTRIES_KEY = "plwordnet_entries"
PLWN_SYNSET_COLUMNS: tuple[str, ...] = (
    "position",
    "id",
    "ili",
    "part_of_speech",
    "definition",
)
PLWN_ENTRY_COLUMNS: tuple[str, ...] = (
    "position",
    "written_form",
    "part_of_speech",
)
PLWN_ENTRY_SOURCE_COLUMNS: frozenset[str] = frozenset(
    {
        "record.children.tag",
        "record.children.attributes.id",
        "record.children.attributes.synset",
        "record.children.children.tag",
        "record.children.children.attributes.target",
        "record.children.children.attributes.relType",
        f"record.children.children.attributes.{PLWN_DC_DESC_KEY}",
        f"record.children.children.attributes.{PLWN_DC_TYPE_KEY}",
        "record.children.children.text",
    }
)
PLWN_SENSE_COLUMNS: tuple[str, ...] = ("entry_row", "sense_id", "synset_id")
PLWN_SENSE_REL_COLUMNS: tuple[str, ...] = (
    "sense_row",
    "rel_type",
    "target_sense_id",
    "dc_type",
)
PLWN_SENSE_EX_COLUMNS: tuple[str, ...] = ("sense_row", "text")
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


def extract_plwn_entry(
    row: Mapping[str, str], rel_types: dict[str, str]
) -> tuple[
    tuple[str, str, str],
    list[
        tuple[
            str,
            str,
            list[tuple[str, str, str]],
            list[str],
        ]
    ],
]:
    """Flatten one active plWordNet lexical entry to normalized rows."""
    pos_num = row["position"]
    tags = cast("list[str]", json.loads(row["record.children.tag"]))
    if not tags or tags[0] != "Lemma" or any(t != "Sense" for t in tags[1:]):
        msg = f"Unexpected lexical entry child tags in {pos_num}: {tags!r}"
        raise ValueError(msg)
    sids = cast(
        "list[str | None]", json.loads(row["record.children.attributes.id"])
    )
    ssyns = cast(
        "list[str | None]",
        json.loads(row["record.children.attributes.synset"]),
    )
    ctags = cast(
        "list[list[str] | None]",
        json.loads(row["record.children.children.tag"]),
    )
    if sids[0] is not None or ssyns[0] is not None or ctags[0] is not None:
        msg = f"Unexpected Lemma attributes/children in {pos_num}"
        raise ValueError(msg)
    ctgts = cast(
        "list[list[str | None] | None]",
        json.loads(row["record.children.children.attributes.target"]),
    )
    crels = cast(
        "list[list[str | None] | None]",
        json.loads(row["record.children.children.attributes.relType"]),
    )
    cdescs = cast(
        "list[list[str | None] | None]",
        json.loads(
            row[f"record.children.children.attributes.{PLWN_DC_DESC_KEY}"]
        ),
    )
    ctypes = cast(
        "list[list[str | None] | None]",
        json.loads(
            row[f"record.children.children.attributes.{PLWN_DC_TYPE_KEY}"]
        ),
    )
    ctexts = cast(
        "list[list[str | None] | None]",
        json.loads(row["record.children.children.text"]),
    )
    senses: list[tuple[str, str, list[tuple[str, str, str]], list[str]]] = []
    for k in range(1, len(tags)):
        sense_id = _strip_prefix(str(sids[k]), PLWN_UNIT_PREFIX, "sense id")
        synset_id = _strip_prefix(
            str(ssyns[k]), PLWN_SYNSET_PREFIX, "sense synset"
        )
        rels: list[tuple[str, str, str]] = []
        exs: list[str] = []
        kids = ctags[k] or []
        t_list = ctgts[k] or []
        r_list = crels[k] or []
        d_list = cdescs[k] or []
        y_list = ctypes[k] or []
        x_list = ctexts[k] or []
        seen_ex = False
        for j, kt in enumerate(kids):
            if kt == "SenseRelation":
                if seen_ex:
                    msg = f"SenseRelation after Example in sense {sense_id!r}"
                    raise ValueError(msg)
                tgt = _strip_prefix(
                    str(t_list[j]), PLWN_UNIT_PREFIX, "SenseRelation"
                )
                dc_type = _record_dc_pair(rel_types, y_list[j], d_list[j])
                rels.append((str(r_list[j]), tgt, dc_type))
            elif kt == "Example":
                seen_ex = True
                exs.append(str(x_list[j]))
            else:
                msg = f"Unexpected sense child tag {kt!r} in {sense_id!r}"
                raise ValueError(msg)
        senses.append((sense_id, synset_id, rels, exs))
    return (pos_num, row["written_form"], row["part_of_speech"]), senses


def _iter_senses(path: Path) -> Iterator[tuple[int, list[tuple[str, str]]]]:
    """Stream ``(entry_row, [(sense_id, synset_id), ...])``."""
    current: int | None = None
    items: list[tuple[str, str]] = []
    for batch in read_tsv_batches_arrow(path, list(PLWN_SENSE_COLUMNS)):
        rows = cast("list[str]", batch.column("entry_row").to_pylist())
        sids = cast("list[str]", batch.column("sense_id").to_pylist())
        syns = cast("list[str]", batch.column("synset_id").to_pylist())
        for r_s, sid, syn in zip(rows, sids, syns, strict=True):
            r_num = int(r_s)
            if current is not None and r_num != current:
                yield current, items
                items = []
            current = r_num
            items.append((unescape(sid), unescape(syn)))
    if current is not None:
        yield current, items


def _iter_keyed_relations(
    path: Path, columns: tuple[str, ...]
) -> Iterator[tuple[int, list[tuple[str, str, str]]]]:
    """Stream ``(row_num, [(rel_type, target, dc_type), ...])``."""
    key_col, r_col, t_col, d_col = columns
    current: int | None = None
    items: list[tuple[str, str, str]] = []
    for batch in read_tsv_batches_arrow(path, list(columns)):
        rows = cast("list[str]", batch.column(key_col).to_pylist())
        rtypes = cast("list[str]", batch.column(r_col).to_pylist())
        tgts = cast("list[str]", batch.column(t_col).to_pylist())
        dtypes = cast("list[str]", batch.column(d_col).to_pylist())
        for r_s, rt, tg, dt in zip(rows, rtypes, tgts, dtypes, strict=True):
            r_num = int(r_s)
            if current is not None and r_num != current:
                yield current, items
                items = []
            current = r_num
            items.append((unescape(rt), unescape(tg), unescape(dt)))
    if current is not None:
        yield current, items


def _iter_keyed_examples(
    path: Path, columns: tuple[str, ...]
) -> Iterator[tuple[int, list[str]]]:
    """Stream grouped ``(row_num, [text, ...])``."""
    key_col, t_col = columns
    current: int | None = None
    items: list[str] = []
    for batch in read_tsv_batches_arrow(path, list(columns)):
        rows = cast("list[str]", batch.column(key_col).to_pylist())
        texts = cast("list[str]", batch.column(t_col).to_pylist())
        for r_s, tx in zip(rows, texts, strict=True):
            r_num = int(r_s)
            if current is not None and r_num != current:
                yield current, items
                items = []
            current = r_num
            items.append(unescape(tx))
    if current is not None:
        yield current, items


class PlWordNetEntryMerger:
    """Stream normalized plWordNet entries, senses, and children."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open O(1)-memory streaming iterators for lexical entries."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_ENTRIES_KEY)
        self._active = meta is not None
        self._unit_prefix = PLWN_UNIT_PREFIX
        self._syn_prefix = PLWN_SYNSET_PREFIX
        self._rel_types: dict[str, str] = {}
        self._sense_row = 0
        self._sense_stream: Iterator[tuple[int, list[tuple[str, str]]]] = iter(
            ()
        )
        self._sense_head: tuple[int, list[tuple[str, str]]] | None = None
        self._rel_stream: Iterator[tuple[int, list[tuple[str, str, str]]]] = (
            iter(())
        )
        self._rel_head: tuple[int, list[tuple[str, str, str]]] | None = None
        self._ex_stream: Iterator[tuple[int, list[str]]] = iter(())
        self._ex_head: tuple[int, list[str]] | None = None
        if meta is None:
            return
        self._unit_prefix = str(meta.get("unit_id_prefix", PLWN_UNIT_PREFIX))
        self._syn_prefix = str(
            meta.get("synset_id_prefix", PLWN_SYNSET_PREFIX)
        )
        table_rel = str(summary["path"])
        if rt_meta := meta.get("relation_types_file"):
            self._rel_types = load_relation_types(
                resolve_dictionary_path(
                    table_path, table_rel, str(rt_meta["path"])
                )
            )
        if s_meta := meta.get("senses_file"):
            self._sense_stream = _iter_senses(
                resolve_dictionary_path(
                    table_path, table_rel, str(s_meta["path"])
                )
            )
            self._sense_head = next(self._sense_stream, None)
        if r_meta := meta.get("relations_file"):
            self._rel_stream = _iter_keyed_relations(
                resolve_dictionary_path(
                    table_path, table_rel, str(r_meta["path"])
                ),
                PLWN_SENSE_REL_COLUMNS,
            )
            self._rel_head = next(self._rel_stream, None)
        if e_meta := meta.get("examples_file"):
            self._ex_stream = _iter_keyed_examples(
                resolve_dictionary_path(
                    table_path, table_rel, str(e_meta["path"])
                ),
                PLWN_SENSE_EX_COLUMNS,
            )
            self._ex_head = next(self._ex_stream, None)

    @property
    def active(self) -> bool:
        """Return whether entry reconstruction is active."""
        return self._active

    def _build_sense(self, sense_id: str, synset_id: str) -> dict[str, object]:
        """Reconstruct one ``Sense`` node from its child streams."""
        self._sense_row += 1
        s_row = self._sense_row
        kids: list[dict[str, object]] = []
        if self._rel_head is not None and self._rel_head[0] == s_row:
            for rel_type, target, dc_type in self._rel_head[1]:
                attrs: dict[str, str] = {
                    "target": f"{self._unit_prefix}{target}",
                    "relType": rel_type,
                }
                if dc_type:
                    attrs[PLWN_DC_DESC_KEY] = self._rel_types[dc_type]
                    attrs[PLWN_DC_TYPE_KEY] = dc_type
                kids.append({"tag": "SenseRelation", "attributes": attrs})
            self._rel_head = next(self._rel_stream, None)
        if self._ex_head is not None and self._ex_head[0] == s_row:
            kids.extend(
                {"tag": "Example", "text": text} for text in self._ex_head[1]
            )
            self._ex_head = next(self._ex_stream, None)
        node: dict[str, object] = {
            "tag": "Sense",
            "attributes": {
                "id": f"{self._unit_prefix}{sense_id}",
                "synset": f"{self._syn_prefix}{synset_id}",
            },
        }
        if kids:
            node["children"] = kids
        return node

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Rebuild ``record`` JSON for 1-based entry ``row_num``."""
        if not self._active:
            return
        children: list[dict[str, object]] = [{"tag": "Lemma"}]
        if self._sense_head is not None and self._sense_head[0] == row_num:
            for sense_id, synset_id in self._sense_head[1]:
                children.append(self._build_sense(sense_id, synset_id))
            self._sense_head = next(self._sense_stream, None)
        cells["record"] = json_text({"children": children})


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


@dataclass(slots=True)
class PlWordNetEntryWriter:
    """Write normalized plWordNet lexical entry companion tables."""

    root: Path
    directory: Path
    rel_types: dict[str, str]
    public: bool = True
    sense_writer: SampledTsvWriter | None = None
    rel_writer: SampledTsvWriter | None = None
    ex_writer: SampledTsvWriter | None = None
    sense_count: int = 0
    sense_affected: int = 0
    rel_affected: int = 0
    ex_affected: int = 0
    _seen_types: set[str] = field(default_factory=set)

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, str, str]:
        """Extract one entry and stream senses, relations, examples."""
        flat, senses = extract_plwn_entry(row, self.rel_types)
        if not senses:
            return flat
        if self.sense_writer is None:
            self.sense_writer = _open_sampled_tsv(
                stack, self.directory / "senses.tsv", PLWN_SENSE_COLUMNS
            )
        self.sense_affected += 1
        for sense_id, synset_id, rels, exs in senses:
            self.sense_count += 1
            s_row = self.sense_count
            svals = (str(row_num), escape(sense_id), escape(synset_id))
            self.sense_writer.write_public(
                svals,
                [*svals, PLWN_SOURCE] if self.public else None,
                sampled=sampled,
                key=key,
            )
            self._write_sense_children(
                stack,
                s_row,
                (rels, exs),
                sampled=sampled,
                key=key,
            )
        return flat

    def _write_sense_children(
        self,
        stack: ExitStack,
        s_row: int,
        children: tuple[list[tuple[str, str, str]], list[str]],
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Stream relations and examples for one 1-based ``s_row``."""
        rels, exs = children
        if rels:
            if self.rel_writer is None:
                self.rel_writer = _open_sampled_tsv(
                    stack,
                    self.directory / "sense_relations.tsv",
                    PLWN_SENSE_REL_COLUMNS,
                )
            self.rel_affected += 1
            for rel_type, target, dc_type in rels:
                if dc_type:
                    self._seen_types.add(dc_type)
                rvals = (
                    str(s_row),
                    escape(rel_type),
                    escape(target),
                    escape(dc_type),
                )
                self.rel_writer.write_public(
                    rvals,
                    [*rvals, PLWN_SOURCE] if self.public else None,
                    sampled=sampled,
                    key=key,
                )
        if exs:
            if self.ex_writer is None:
                self.ex_writer = _open_sampled_tsv(
                    stack,
                    self.directory / "sense_examples.tsv",
                    PLWN_SENSE_EX_COLUMNS,
                )
            self.ex_affected += 1
            for text in exs:
                evals = (str(s_row), escape(text))
                self.ex_writer.write_public(
                    evals,
                    [*evals, PLWN_SOURCE] if self.public else None,
                    sampled=sampled,
                    key=key,
                )

    def summary(
        self, rel_types_summary: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Build ``plwordnet_entries`` SUMMARY metadata."""
        entry: dict[str, Any] = {
            "unit_id_prefix": PLWN_UNIT_PREFIX,
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
        }
        if self.sense_writer is not None:
            smeta = self.sense_writer.summary(self.root)
            smeta["columns"] = list(PLWN_SENSE_COLUMNS)
            smeta["json_columns"] = []
            smeta["affected_rows"] = self.sense_affected
            entry["senses_file"] = smeta
        if self.rel_writer is not None:
            rmeta = self.rel_writer.summary(self.root)
            rmeta["columns"] = list(PLWN_SENSE_REL_COLUMNS)
            rmeta["json_columns"] = []
            rmeta["affected_rows"] = self.rel_affected
            entry["relations_file"] = rmeta
        if self.ex_writer is not None:
            emeta = self.ex_writer.summary(self.root)
            emeta["columns"] = list(PLWN_SENSE_EX_COLUMNS)
            emeta["json_columns"] = []
            emeta["affected_rows"] = self.ex_affected
            entry["examples_file"] = emeta
        if rel_types_summary is not None and self._seen_types:
            entry["relation_types_file"] = rel_types_summary
        return entry
