"""Functions shared by the plWordNet cleanup code."""

import json
import unicodedata
from collections import Counter, defaultdict
from contextlib import ExitStack
from operator import itemgetter
from typing import TYPE_CHECKING, cast

from polmorfex.core.io import (
    SampledTsvWriter,
    escape,
    read_tsv_batches_arrow,
    str_column,
    unescape,
)
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path
from polmorfex.pipeline.singleton_lists.constants import DEFERRED_DIRNAME
from polmorfex.pipeline.text_cleanup import ZERO_WIDTH_RE
from polmorfex.source_modules.plwordnet.cleanup.constants import (
    CODE_LENGTH,
    DEFERRED_RELATION_COLUMNS,
    DEFERRED_SENSE_COLUMNS,
    DEFERRED_SYNSET_REASON,
    ID_HEAD,
    MALFORMED_DEFINITION,
    PLWN_ALSO,
    PLWN_ENTRIES_KEY,
    PLWN_ID_SUFFIXES,
    PLWN_INVERSES,
    PLWN_ONE_WAY_ALSO,
    PLWN_POS_COLUMNS,
    PLWN_RELATION_KEYS,
    PLWN_SENSE_COLUMNS,
    PLWN_SENSE_REL_COLUMNS,
    PLWN_SOURCE,
    PLWN_SYNSET_PREFIX,
    PLWN_SYNSET_REL_COLUMNS,
    PLWN_SYNSETS_KEY,
    PLWN_UNIT_PREFIX,
    SPACE_RUN,
    TWO_LETTERS,
)
from polmorfex.source_modules.plwordnet.cleanup.plwn_relation import (
    PlwnRelation,
    inverse_of,
)
from polmorfex.source_modules.plwordnet.cleanup.relation_type import (
    RelationType,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from pathlib import Path
    from typing import Any

    from polmorfex.source_modules.plwordnet.cleanup.plwn_nodes import PlwnNodes
    from polmorfex.source_modules.plwordnet.cleanup.plwn_state import PlwnState


def expand_id(cell: str, suffixes: Mapping[str, str]) -> str:
    """Return the identifier that ``shorten_id`` stored as ``cell``."""
    mark = cell[ID_HEAD:]
    if len(cell) < ID_HEAD or mark not in suffixes:
        return cell
    return f"{cell[:ID_HEAD]}{suffixes[mark]}"


def shorten_id(node_id: str) -> str:
    """Return the short form of an identifier without its prefix."""
    cell = node_id
    for mark, suffix in PLWN_ID_SUFFIXES.items():
        if node_id[ID_HEAD:] == suffix:
            cell = f"{node_id[:ID_HEAD]}{mark}"
    if expand_id(cell, PLWN_ID_SUFFIXES) != node_id:
        msg = f"Ambiguous plWordNet identifier {node_id!r}"
        raise ValueError(msg)
    return cell


def synset_parts_of_speech(
    links: Iterable[tuple[int, int]],
    entry_pos: list[str],
    ids: list[str],
    known: Mapping[int, str],
) -> list[str]:
    """Return the part of speech of the entries of each synset.

    ``links`` has the entry row and the synset row of each sense with a
    synset, ``ids`` the identifier of each synset and ``known`` the
    part of speech of the rows which have no sense.
    """
    found: list[str | None] = [
        known.get(row) for row in range(1, len(ids) + 1)
    ]
    for entry_row, synset_row in links:
        pos = entry_pos[entry_row - 1]
        if found[synset_row - 1] not in {None, pos}:
            msg = (
                f"Synset {ids[synset_row - 1]!r} has senses of the parts"
                f" of speech {found[synset_row - 1]!r} and {pos!r}"
            )
            raise ValueError(msg)
        found[synset_row - 1] = pos
    parts = [pos for pos in found if pos is not None]
    if len(parts) != len(ids):
        msg = f"Synset {ids[found.index(None)]!r} has no sense"
        raise ValueError(msg)
    return parts


def without_inverses(nodes: PlwnNodes) -> list[tuple[int, str, int]]:
    """Return ``(row, relation, target row)`` without inverses.

    A relation is left out only if ``with_inverses`` restores it, so
    every inverse must exist and the source order must be the order
    ``with_inverses`` sorts by.
    """
    names = list(nodes.rows)
    numbered: list[tuple[int, str, int]] = []
    previous: tuple[int, str, str, str] = (0, "", "", "")
    for row, relation, target in nodes.relations:
        name = names[row - 1]
        if target not in nodes.rows:
            msg = f"Relation {relation} of {name!r} to unknown {target!r}"
            raise ValueError(msg)
        order = (row, target, relation.partition(":")[0], relation)
        if order <= previous:
            msg = f"Repeated or unsorted relation {relation} of {name!r}"
            raise ValueError(msg)
        previous = order
        numbered.append((row, relation, nodes.rows[target]))
    known = set(numbered)
    kept: list[tuple[int, str, int]] = []
    for row, key, target_row in numbered:
        one_way = key == PLWN_ALSO and (
            row == target_row or (target_row, key, row) not in known
        )
        relation = PLWN_ONE_WAY_ALSO if one_way else key
        inverse = inverse_of(relation)
        symmetric = inverse == relation
        if inverse and (
            (target_row, inverse, row) not in known
            or (symmetric and row == target_row)
        ):
            msg = (
                f"Relation {relation} of {names[row - 1]!r} to"
                f" {names[target_row - 1]!r} has no inverse"
            )
            raise ValueError(msg)
        if relation.partition(":")[0] in PLWN_INVERSES or (
            symmetric and target_row < row
        ):
            continue
        kept.append((row, relation, target_row))
    return kept


def with_inverses(
    relations: Iterable[tuple[int, str, int]],
    types: Mapping[str, RelationType],
    ids: list[str],
) -> dict[int, list[tuple[str, str, str]]]:
    """Return ``(target, relType, relation)`` lists in source order.

    ``ids`` has the identifier of each row.
    """
    found: defaultdict[int, list[tuple[str, str, str]]] = defaultdict(list)
    for row, relation, target_row in relations:
        kind = types[relation]
        found[row].append((ids[target_row - 1], kind.rel_type, relation))
        if kind.inverse:
            found[target_row].append(
                (ids[row - 1], types[kind.inverse].rel_type, kind.inverse)
            )
    for items in found.values():
        items.sort()
    return dict(found)


def strip_prefix(value: str, prefix: str, label: str) -> str:
    """Strip expected ``prefix`` from ``value`` or raise."""
    if not value.startswith(prefix):
        msg = f"Expected {label} with prefix {prefix!r}, got {value!r}"
        raise ValueError(msg)
    return value.removeprefix(prefix)


def open_sampled_tsv(
    stack: ExitStack, target: Path, columns: tuple[str, ...]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for a plWordNet companion TSV."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        list(columns),
    )


def file_meta(
    root: Path, writer: SampledTsvWriter, columns: tuple[str, ...]
) -> dict[str, Any]:
    """Build SUMMARY metadata for one companion table file."""
    meta: dict[str, Any] = writer.summary(root)
    meta["columns"] = list(columns)
    meta["json_columns"] = []
    return meta


PLWN_REL_TYPE_COLUMNS: tuple[str, ...] = ("relation", *RelationType._fields)


def _is_malformed_definition(definition: str) -> bool:
    """Return whether a definition is cut or has a stray mark."""
    return MALFORMED_DEFINITION.search(definition) is not None


def clean_text(text: str) -> str:
    """Return an example, a definition or a headword in clean form."""
    text = SPACE_RUN.sub(" ", ZERO_WIDTH_RE.sub("", text)).strip(" ")
    return unicodedata.normalize("NFC", text)


def _is_placeholder_example(text: str) -> bool:
    """Return whether an example has no words, only a mark or code."""
    code = len(text) <= CODE_LENGTH and text.isalpha() and text.islower()
    return code or not TWO_LETTERS.search(text)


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


def load_relation_types(
    path: Path, dropped: Mapping[str, str]
) -> dict[str, RelationType]:
    """Load the attributes of each relation key.

    ``dropped`` gives the cells of the columns which the file lacks.
    """
    stored = [name for name in PLWN_REL_TYPE_COLUMNS if name not in dropped]
    lookup: dict[str, RelationType] = {}
    for batch in read_tsv_batches_arrow(path, stored):
        columns = [str_column(batch, col) for col in stored]
        for values in zip(*columns, strict=True):
            cells = dict(zip(stored, values, strict=True)) | dict(dropped)
            lookup[unescape(cells["relation"])] = RelationType(
                *(unescape(cells[name]) for name in RelationType._fields)
            )
    return lookup


def _read_columns(
    path: Path, columns: tuple[str, ...]
) -> Iterator[tuple[str, ...]]:
    """Stream the unescaped cells of ``columns``."""
    for batch in read_tsv_batches_arrow(path, list(columns)):
        cells = [str_column(batch, column) for column in columns]
        for values in zip(*cells, strict=True):
            yield tuple(unescape(value) for value in values)


def _companion_paths(
    table_path: Path, summary: Mapping[str, Any], meta: Mapping[str, Any]
) -> dict[str, Path]:
    """Return the path of each ``*_file`` entry of ``meta``."""
    return {
        name: resolve_dictionary_path(
            table_path, str(summary["path"]), str(entry["path"])
        )
        for name, entry in meta.items()
        if name.endswith("_file")
    }


def _read_ids(
    path: Path, column: str, meta: Mapping[str, Any], level: str
) -> list[str]:
    """Return the full identifier of each sense ("unit") or synset."""
    prefix = str(meta[f"{level}_id_prefix"])
    suffixes = cast("Mapping[str, str]", meta["id_suffixes"])
    return [
        f"{prefix}{expand_id(cell, suffixes)}"
        for (cell,) in _read_columns(path, (column,))
    ]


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


def write_plwn_relation_types(
    root: Path,
    directory: Path,
    rel_types: Mapping[str, RelationType],
    *,
    listed: bool,
    public: bool = True,
) -> dict[str, Any] | None:
    """Write shared ``relation_types.tsv`` and return its summary."""
    if not rel_types:
        return None
    target = directory / "relation_types.tsv"
    # The relations of the types with an identifier are all deferred.
    dropped = {"dc_identifier": ""} if listed else {}
    stored = tuple(
        name for name in PLWN_REL_TYPE_COLUMNS if name not in dropped
    )
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, stored)
        for key, found in sorted(rel_types.items()):
            row = dict(zip(PLWN_REL_TYPE_COLUMNS, (key, *found), strict=True))
            if any(row[name] != cell for name, cell in dropped.items()):
                msg = f"Relation type {key!r} has a left out value: {row}"
                raise ValueError(msg)
            cells = tuple(escape(row[name]) for name in stored)
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=True,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_REL_TYPE_COLUMNS)
    if dropped:
        meta[DROPPED_COLUMNS_KEY] = dropped
    return meta


def _write_relations(
    root: Path,
    target: Path,
    columns: tuple[str, ...],
    found: tuple[PlwnNodes, list[tuple[int, str, int]], list[str]],
    *,
    public: bool,
) -> dict[str, Any]:
    """Write one side of the relations of the nodes.

    ``found`` are the nodes, the kept relations and the relation keys
    in the order of ``relation_types.tsv``.
    """
    nodes, relations, keys = found
    type_rows = {key: row for row, key in enumerate(keys, start=1)}
    if not relations:
        return {}
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, columns)
        for row, relation, target_row in relations:
            cells = (str(row), str(type_rows[relation]), str(target_row))
            sampled, key = nodes.sampling[row - 1]
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, columns)
    meta["affected_rows"] = len({row for row, _, _ in relations})
    return {"relations_file": meta}


def _write_senses(
    root: Path, target: Path, state: PlwnState, *, public: bool
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Write ``senses.tsv`` with the rows of the entries and synsets.

    A sense of a synset which left has no synset row, and its link is
    listed in the deferred table. Return the entries of both tables.
    """
    if not state.links:
        return {}, {}
    lost: list[tuple[tuple[str, ...], tuple[bool, str]]] = []
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_SENSE_COLUMNS)
        for sense_id, (entry_row, synset_id), sampling in zip(
            state.senses.rows, state.links, state.senses.sampling, strict=True
        ):
            synset_row = state.synsets.rows.get(synset_id)
            if synset_row is None:
                if synset_id not in state.synsets.aside:
                    msg = f"Sense {sense_id!r} of unknown {synset_id!r}"
                    raise ValueError(msg)
                link = (sense_id, synset_id, DEFERRED_SYNSET_REASON)
                lost.append((tuple(escape(c) for c in link), sampling))
            short_id = shorten_id(sense_id.removeprefix(PLWN_UNIT_PREFIX))
            cells = (
                str(entry_row),
                escape(short_id),
                "" if synset_row is None else str(synset_row),
            )
            sampled, key = sampling
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_SENSE_COLUMNS)
    meta["affected_rows"] = len({entry_row for entry_row, _ in state.links})
    if not lost:
        return {"senses_file": meta}, {}
    path = root / DEFERRED_DIRNAME / target.relative_to(root)
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, path, DEFERRED_SENSE_COLUMNS)
        for values, (sampled, key) in lost:
            writer.write_public(
                values,
                [*values, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    deferred = file_meta(root, writer, DEFERRED_SENSE_COLUMNS)
    deferred["reasons"] = {DEFERRED_SYNSET_REASON: len(lost)}
    return {"senses_file": meta}, {"deferred_senses_file": deferred}


def _check_parts_of_speech(state: PlwnState) -> None:
    """Refuse a synset whose part of speech is not of its entries.

    All synsets and senses are checked, also those which left.
    """
    found: dict[str, str] = {}
    for _, pos, synset_id in state.all_senses.values():
        if found.setdefault(synset_id, pos) != pos:
            msg = (
                f"Synset {synset_id!r} has senses of the parts of speech"
                f" {found[synset_id]!r} and {pos!r}"
            )
            raise ValueError(msg)
    if unknown := found.keys() - state.synset_pos.keys():
        msg = f"Senses of unknown synsets {sorted(unknown)[:3]}"
        raise ValueError(msg)
    for synset_id, pos in state.synset_pos.items():
        if synset_id not in found:
            msg = f"Synset {synset_id!r} has no sense"
            raise ValueError(msg)
        if pos != found[synset_id]:
            msg = (
                f"Synset {synset_id!r} is {pos!r}, but its entries"
                f" {found[synset_id]!r}"
            )
            raise ValueError(msg)


def _write_deferred_relations(
    root: Path, target: Path, nodes: PlwnNodes, *, public: bool
) -> dict[str, Any]:
    """Write the deferred relations of ``nodes`` in source order."""
    if not nodes.deferred:
        return {}
    path = root / DEFERRED_DIRNAME / target.relative_to(root)
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, path, DEFERRED_RELATION_COLUMNS)
        for row, found in sorted(nodes.deferred, key=itemgetter(0)):
            cells = tuple(escape(cell) for cell in found)
            sampled, key = nodes.sampling[row - 1]
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, DEFERRED_RELATION_COLUMNS)
    meta["reasons"] = dict(Counter(found[-1] for _, found in nodes.deferred))
    return {f"deferred_{target.stem}_file": meta}


def _write_pos_exceptions(
    root: Path, directory: Path, state: PlwnState, *, public: bool
) -> dict[str, Any]:
    """Write the part of speech of the synsets without a sense row.

    Reading takes it from the entries of the senses, which these synsets
    lost.
    """
    covered = {synset_id for _, synset_id in state.links}
    lost = [
        (row, synset_id)
        for synset_id, row in state.synsets.rows.items()
        if synset_id not in covered
    ]
    if not lost:
        return {}
    target = directory / "synset_pos_exceptions.tsv"
    with ExitStack() as stack:
        writer = open_sampled_tsv(stack, target, PLWN_POS_COLUMNS)
        for row, synset_id in lost:
            cells = (str(row), escape(state.synset_pos[synset_id]))
            sampled, key = state.synsets.sampling[row - 1]
            writer.write_public(
                cells,
                [*cells, PLWN_SOURCE] if public else None,
                sampled=sampled,
                key=key,
            )
    meta = file_meta(root, writer, PLWN_POS_COLUMNS)
    return {"pos_exceptions_file": meta}


def write_plwn_links(
    root: Path, directory: Path, state: PlwnState, *, public: bool
) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    """Write the tables that need the rows of all other tables.

    Return the SUMMARY entries of each main table by its key: the ones
    below the key and the ones of its deferred relations.
    """
    state.defer_wrong_sense_relations()
    state.defer_listed_relations()
    senses = without_inverses(state.senses)
    synsets = without_inverses(state.synsets)
    if any(key == PLWN_ONE_WAY_ALSO for _, key, _ in senses + synsets):
        state.types[PLWN_ONE_WAY_ALSO] = state.types[PLWN_ALSO]._replace(
            inverse=""
        )
    # Only the types of the stored relations and of their inverses.
    used = {key for _, key, _ in senses + synsets}
    used |= {state.types[key].inverse for key in used} - {""}
    written = {key: state.types[key] for key in used}
    keys = sorted(written)
    types = write_plwn_relation_types(
        root, directory, written, listed=state.listed, public=public
    )
    shared, lost_senses = _write_senses(
        root, directory / "senses.tsv", state, public=public
    )
    _check_parts_of_speech(state)
    exceptions = _write_pos_exceptions(root, directory, state, public=public)
    if types is not None:
        shared["relation_types_file"] = types
    found = {}
    for key, name, columns, nodes, kept in (
        (
            PLWN_ENTRIES_KEY,
            "sense_relations.tsv",
            PLWN_SENSE_REL_COLUMNS,
            state.senses,
            senses,
        ),
        (
            PLWN_SYNSETS_KEY,
            "synset_relations.tsv",
            PLWN_SYNSET_REL_COLUMNS,
            state.synsets,
            synsets,
        ),
    ):
        target = directory / name
        relations = _write_relations(
            root, target, columns, (nodes, kept, keys), public=public
        )
        deferred = _write_deferred_relations(
            root, target, nodes, public=public
        )
        if key == PLWN_SYNSETS_KEY:
            found[key] = (relations | shared | exceptions, deferred)
        else:
            found[key] = (relations | shared, deferred | lost_senses)
    return found
