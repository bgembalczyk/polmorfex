"""Stage 00b normalization and streaming mergers for plWordNet."""

import json
import re
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, cast

from polmorfex.core.io import (
    SampledTsvWriter,
    escape,
    json_text,
    read_tsv_batches_arrow,
    str_column,
    unescape,
)
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.plwordnet_relations import (
    PLWN_RELATION_KEYS,
    PlwnRelation,
    RelationType,
)
from polmorfex.pipeline.plwordnet_writer_base import (
    MALFORMED_DEFINITION_REASON,
    PLWN_SOURCE,
    PlWordNetWriterBase,
    open_sampled_tsv,
    strip_prefix,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path
PLWN_SYNSET_PREFIX = "plwn-syn-"
PLWN_UNIT_PREFIX = "plwn-unt-"
# A definition cut to "og.", with the rest of a tag, or with a stray
# mark before its text.
_MALFORMED_DEFINITION = re.compile(r"^og\.$|<as[0-9A-F]{3}>|^[$.:] ")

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
        *(
            f"record.children.children.attributes.{key}"
            for key in PLWN_RELATION_KEYS
        ),
        "record.children.children.text",
    }
)
PLWN_SENSE_COLUMNS: tuple[str, ...] = ("entry_row", "sense_id", "synset_id")
PLWN_SENSE_REL_COLUMNS: tuple[str, ...] = (
    "sense_row",
    "rel_type",
    "target_sense_id",
    "number",
)
PLWN_SENSE_EX_COLUMNS: tuple[str, ...] = ("sense_row", "text")
PLWN_SYNSET_SOURCE_COLUMNS: frozenset[str] = frozenset(
    {
        "record.attributes.ili",
        "record.attributes.partOfSpeech",
        "record.children.tag",
        *(f"record.children.attributes.{key}" for key in PLWN_RELATION_KEYS),
        "record.children.text",
    }
)
PLWN_SYNSET_REL_COLUMNS: tuple[str, ...] = (
    "synset_row",
    "rel_type",
    "target_synset_id",
    "number",
)
PLWN_SYNSET_EX_COLUMNS: tuple[str, ...] = ("synset_row", "text")
PLWN_REL_TYPE_COLUMNS: tuple[str, ...] = ("number", *RelationType._fields)


def _is_malformed_definition(definition: str) -> bool:
    """Return whether a definition is cut or has a stray mark."""
    return _MALFORMED_DEFINITION.search(definition) is not None


def _relation_columns(row: Mapping[str, str], prefix: str) -> list[list[Any]]:
    """Load the columns of the relation attributes below ``prefix``."""
    return [
        cast("list[Any]", json.loads(row[f"{prefix}.attributes.{key}"]))
        for key in PLWN_RELATION_KEYS
    ]


def extract_plwn_synset(
    row: Mapping[str, str],
) -> tuple[tuple[str, str, str, str, str], list[PlwnRelation], list[str]]:
    """Flatten one plWordNet synset row to normalized tuples."""
    raw_id = row["id"]
    short_id = strip_prefix(raw_id, PLWN_SYNSET_PREFIX, "synset id")
    ili = str(json.loads(row["record.attributes.ili"]))
    pos = str(json.loads(row["record.attributes.partOfSpeech"]))
    definition = ""
    relations: list[PlwnRelation] = []
    examples: list[str] = []

    raw_tags = row.get("record.children.tag", "")
    if raw_tags:
        tags = cast("list[str]", json.loads(raw_tags))
        attributes = _relation_columns(row, "record.children")
        texts = cast(
            "list[str | None]", json.loads(row["record.children.text"])
        )
        for idx, tag in enumerate(tags):
            if tag == "Definition":
                if idx != 0:
                    msg = f"Definition at index {idx} in {raw_id!r}"
                    raise ValueError(msg)
                definition = str(texts[idx])
            elif tag == "SynsetRelation":
                if examples:
                    msg = f"SynsetRelation after Example in {raw_id!r}"
                    raise ValueError(msg)
                relations.append(
                    PlwnRelation.of((col[idx] for col in attributes), raw_id)
                )
            elif tag == "Example":
                examples.append(str(texts[idx]))
            else:
                msg = f"Unexpected synset child tag {tag!r} in {raw_id!r}"
                raise ValueError(msg)
    return (
        (row["position"], short_id, ili, pos, definition),
        relations,
        examples,
    )


def load_relation_types(path: Path) -> dict[str, RelationType]:
    """Load the ``dc`` attributes of each relation number."""
    lookup: dict[str, RelationType] = {}
    for batch in read_tsv_batches_arrow(path, list(PLWN_REL_TYPE_COLUMNS)):
        columns = [str_column(batch, col) for col in PLWN_REL_TYPE_COLUMNS]
        for number, *cells in zip(*columns, strict=True):
            lookup[number] = RelationType(*(unescape(c) for c in cells))
    return lookup


class PlWordNetSynsetMerger:
    """Stream normalized plWordNet synset companions into ``record``."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open iterators for synset relations and examples."""
        meta: Mapping[str, Any] | None = summary.get(PLWN_SYNSETS_KEY)
        self._active = meta is not None
        self._prefix = PLWN_SYNSET_PREFIX
        self._rel_types: dict[str, RelationType] = {}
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
            self._rel_stream = _iter_keyed_relations(
                rel_path, PLWN_SYNSET_REL_COLUMNS
            )
            self._rel_head = next(self._rel_stream, None)
        if ex_meta := meta.get("examples_file"):
            ex_path = resolve_dictionary_path(
                table_path, table_rel, str(ex_meta["path"])
            )
            self._ex_stream = _iter_keyed_examples(
                ex_path, PLWN_SYNSET_EX_COLUMNS
            )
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
            for rel_type, target, number in self._rel_head[1]:
                attrs: dict[str, str] = {
                    "target": f"{self._prefix}{target}",
                    "relType": rel_type,
                }
                if number:
                    attrs |= self._rel_types[number].attributes()
                children.append({"tag": "SynsetRelation", "attributes": attrs})
            self._rel_head = next(self._rel_stream, None)
        if self._ex_head is not None and self._ex_head[0] == row_num:
            examples: list[dict[str, object]] = [
                {"tag": "Example", "text": text} for text in self._ex_head[1]
            ]
            children.extend(examples)
            self._ex_head = next(self._ex_stream, None)

        node: dict[str, object] = {
            "attributes": {"ili": ili, "partOfSpeech": pos}
        }
        if children:
            node["children"] = children
        cells["record"] = json_text(node)


def extract_plwn_entry(
    row: Mapping[str, str],
) -> tuple[
    tuple[str, str, str],
    list[tuple[str, str, list[PlwnRelation], list[str]]],
]:
    """Flatten one plWordNet lexical entry to normalized rows."""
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
    attributes = _relation_columns(row, "record.children.children")
    ctexts = cast(
        "list[list[str | None] | None]",
        json.loads(row["record.children.children.text"]),
    )
    senses: list[tuple[str, str, list[PlwnRelation], list[str]]] = []
    for k in range(1, len(tags)):
        raw_id = str(sids[k])
        sense_id = strip_prefix(raw_id, PLWN_UNIT_PREFIX, "sense id")
        synset_id = strip_prefix(
            str(ssyns[k]), PLWN_SYNSET_PREFIX, "sense synset"
        )
        rels: list[PlwnRelation] = []
        exs: list[str] = []
        texts = ctexts[k] or []
        for j, kt in enumerate(ctags[k] or []):
            if kt == "SenseRelation":
                if exs:
                    msg = f"SenseRelation after Example in sense {raw_id!r}"
                    raise ValueError(msg)
                rels.append(
                    PlwnRelation.of((col[k][j] for col in attributes), raw_id)
                )
            elif kt == "Example":
                exs.append(str(texts[j]))
            else:
                msg = f"Unexpected sense child tag {kt!r} in {raw_id!r}"
                raise ValueError(msg)
        senses.append((sense_id, synset_id, rels, exs))
    return (pos_num, row["written_form"], row["part_of_speech"]), senses


def _iter_senses(path: Path) -> Iterator[tuple[int, list[tuple[str, str]]]]:
    """Stream ``(entry_row, [(sense_id, synset_id), ...])``."""
    current: int | None = None
    items: list[tuple[str, str]] = []
    for batch in read_tsv_batches_arrow(path, list(PLWN_SENSE_COLUMNS)):
        rows = str_column(batch, "entry_row")
        sids = str_column(batch, "sense_id")
        syns = str_column(batch, "synset_id")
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
        rows = str_column(batch, key_col)
        rtypes = str_column(batch, r_col)
        tgts = str_column(batch, t_col)
        dtypes = str_column(batch, d_col)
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
        rows = str_column(batch, key_col)
        texts = str_column(batch, t_col)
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
        self._rel_types: dict[str, RelationType] = {}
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
            for rel_type, target, number in self._rel_head[1]:
                attrs: dict[str, str] = {
                    "target": f"{self._unit_prefix}{target}",
                    "relType": rel_type,
                }
                if number:
                    attrs |= self._rel_types[number].attributes()
                kids.append({"tag": "SenseRelation", "attributes": attrs})
            self._rel_head = next(self._rel_stream, None)
        if self._ex_head is not None and self._ex_head[0] == s_row:
            examples: list[dict[str, object]] = [
                {"tag": "Example", "text": text} for text in self._ex_head[1]
            ]
            kids.extend(examples)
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


def write_plwn_relation_types(
    root: Path,
    directory: Path,
    rel_types: Mapping[str, RelationType],
    *,
    public: bool = True,
) -> dict[str, Any] | None:
    """Write shared ``relation_types.tsv`` and return its summary."""
    if not rel_types:
        return None
    target = directory / "relation_types.tsv"
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_REL_TYPE_COLUMNS)
        for number, found in sorted(rel_types.items()):
            cells = (number, *(escape(cell) for cell in found))
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=True,
                key=number,
            )
    entry = writer.summary(root)
    entry["columns"] = list(PLWN_REL_TYPE_COLUMNS)
    entry["json_columns"] = []
    return entry


@dataclass(slots=True)
class PlWordNetSynsetWriter(PlWordNetWriterBase):
    """Write normalized plWordNet synset companion tables."""

    rel_rows: int = 0
    ex_rows: int = 0
    stripped_defs: int = 0
    stripped_examples: int = 0
    rel_table: ClassVar[str] = "synset_relations.tsv"
    id_prefix: ClassVar[str] = PLWN_SYNSET_PREFIX
    rel_columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_REL_COLUMNS
    ex_table: ClassVar[str] = "synset_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SYNSET_EX_COLUMNS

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
        flat, relations, examples = extract_plwn_synset(row)
        position, short_id, ili, pos, definition = flat
        if _is_malformed_definition(definition):
            self._defer(
                stack,
                "synset_definitions",
                (row["id"], escape(definition), MALFORMED_DEFINITION_REASON),
                sampled=sampled,
                key=key,
            )
            definition = ""
        relations = self._defer_noted(
            stack, row["id"], relations, sampled=sampled, key=key
        )
        if relations:
            self.rel_rows += 1
            self._stream_relations(
                stack, row_num, relations, sampled=sampled, key=key
            )
        if examples:
            self.ex_rows += 1
            self._stream_examples(
                stack, row_num, examples, sampled=sampled, key=key
            )
        return (position, short_id, escape(ili), pos, escape(definition))

    def summary(
        self, rel_types_summary: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Build ``plwordnet_synsets`` SUMMARY metadata."""
        entry: dict[str, Any] = {
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
            **self._companion_entries(self.rel_rows, self.ex_rows),
        }
        if rel_types_summary is not None and self._seen_types:
            entry["relation_types_file"] = rel_types_summary
        return entry


@dataclass(slots=True)
class PlWordNetEntryWriter(PlWordNetWriterBase):
    """Write normalized plWordNet lexical entry companion tables."""

    sense_writer: SampledTsvWriter | None = None
    sense_count: int = 0
    sense_affected: int = 0
    rel_affected: int = 0
    ex_affected: int = 0
    rel_table: ClassVar[str] = "sense_relations.tsv"
    id_prefix: ClassVar[str] = PLWN_UNIT_PREFIX
    rel_columns: ClassVar[tuple[str, ...]] = PLWN_SENSE_REL_COLUMNS
    ex_table: ClassVar[str] = "sense_examples.tsv"
    ex_columns: ClassVar[tuple[str, ...]] = PLWN_SENSE_EX_COLUMNS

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
        flat, senses = extract_plwn_entry(row)
        if not senses:
            return flat
        if self.sense_writer is None:
            self.sense_writer = open_sampled_tsv(
                stack, self.directory / "senses.tsv", PLWN_SENSE_COLUMNS
            )
        self.sense_affected += 1
        for sense_id, synset_id, found, exs in senses:
            rels = self._defer_noted(
                stack,
                f"{PLWN_UNIT_PREFIX}{sense_id}",
                found,
                sampled=sampled,
                key=key,
            )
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
        children: tuple[list[PlwnRelation], list[str]],
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Stream relations and examples for one 1-based ``s_row``."""
        rels, exs = children
        if rels:
            self.rel_affected += 1
            self._stream_relations(
                stack, s_row, rels, sampled=sampled, key=key
            )
        if exs:
            self.ex_affected += 1
            self._stream_examples(stack, s_row, exs, sampled=sampled, key=key)

    def summary(
        self, rel_types_summary: dict[str, Any] | None
    ) -> dict[str, Any]:
        """Build ``plwordnet_entries`` SUMMARY metadata."""
        entry: dict[str, Any] = {
            "unit_id_prefix": PLWN_UNIT_PREFIX,
            "synset_id_prefix": PLWN_SYNSET_PREFIX,
        }
        if self.sense_writer is not None:
            entry["senses_file"] = self._file_meta(
                self.sense_writer, PLWN_SENSE_COLUMNS, self.sense_affected
            )
        entry.update(
            self._companion_entries(self.rel_affected, self.ex_affected)
        )
        if rel_types_summary is not None and self._seen_types:
            entry["relation_types_file"] = rel_types_summary
        return entry
