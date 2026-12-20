"""Functions of the ``lifted_tables`` stage."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NoReturn

from polmorfex.pipeline.lifted_tables.constants import (
    ESCAPED_KEY,
    FEATURES_KEY,
    KORBA_ATTRIBUTES,
    KORBA_CHILDREN,
    LABEL_VALUES,
    LABELLED_KEY,
    LISTS_KEY,
    OBJECTS_KEY,
    OBSERVATORIUM_LABELS,
    OBSERVATORIUM_SKIP,
    SEPARATOR,
    UD_FEATURES,
)
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_DROP,
    KAIKKI_EN_LISTS,
    KAIKKI_EN_SKIP,
    KAIKKI_PL_DROP,
    KAIKKI_PL_LISTS,
    KAIKKI_PL_SKIP,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.types import Keys, Splitter


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def refuse(value: object) -> NoReturn:
    """Refuse a value that the columns would not keep."""
    msg = f"JSON value has content outside the columns: {value}"
    raise ValueError(msg)


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def part(name: str, key: str) -> str:
    """Return the name of the column of ``key`` of ``name``."""
    return f"{name}{SEPARATOR}{key}"


# Late import to break the cycle with ``spread.py``, which imports the
# helpers above from this module; temporary until REF-103 moves ``Lift``
# to ``lift.py``, where ``functions.py`` will import it instead.
from polmorfex.pipeline.lifted_tables.spread import (  # noqa: E402
    spread_features,
    spread_labelled,
    spread_list,
    spread_object,
)


@dataclass(frozen=True, slots=True)
class Lift:
    """The dropped columns and the lifted keys of one source."""

    drop: frozenset[str] = frozenset()
    lists: Keys = field(default_factory=dict)
    objects: Keys = field(default_factory=dict)
    escaped: frozenset[str] = frozenset()
    skip: Keys = field(default_factory=dict)
    features: Keys = field(default_factory=dict)
    labelled: Keys = field(default_factory=dict)

    def keys_of(self, name: str) -> tuple[str, ...] | None:
        """Return the keys lifted from the column ``name``, if any."""
        return (
            self.lists.get(name)
            or self.objects.get(name)
            or self.features.get(name)
            or self.labelled.get(name)
        )

    def leaves_of(self, name: str) -> list[str]:
        """Return the columns that ``name`` ends up as."""
        keys = self.keys_of(name)
        if keys is None:
            return [name]
        if name in self.labelled:
            skipped = self.skip.get(name, ())
            return [
                part(part(name, label), value)
                for label in keys
                for value in LABEL_VALUES
                if f"{label}{SEPARATOR}{value}" not in skipped
            ]
        return [
            leaf for key in keys for leaf in self.leaves_of(part(name, key))
        ]

    def columns_of(self, original: Sequence[str]) -> list[str]:
        """Return the columns of the table made from ``original``."""
        return [
            leaf
            for name in original
            if name not in self.drop
            for leaf in self.leaves_of(name)
        ]

    def json_columns_of(
        self, original: Sequence[str], json_columns: Sequence[str]
    ) -> list[str]:
        """Return the columns of the table whose cells are JSON."""
        lifted = (
            self.lists.keys()
            | self.objects.keys()
            | self.features.keys()
            | self.labelled.keys()
        )
        keep = {name for name in json_columns if name not in lifted}
        keep.update(
            leaf
            for name in original
            if name not in self.drop and self.keys_of(name)
            for leaf in self.leaves_of(name)
        )
        return [name for name in self.columns_of(original) if name in keep]

    def describe(self, original: Sequence[str]) -> dict[str, Any]:
        """Return the lifted columns of a table, for Stage 00c."""

        def present(name: str) -> bool:
            return name.partition(SEPARATOR)[0] in original

        found: dict[str, Any] = {
            LISTS_KEY: {k: v for k, v in self.lists.items() if present(k)},
            OBJECTS_KEY: {k: v for k, v in self.objects.items() if present(k)},
            FEATURES_KEY: {
                k: v for k, v in self.features.items() if present(k)
            },
            LABELLED_KEY: {
                k: v for k, v in self.labelled.items() if present(k)
            },
            ESCAPED_KEY: sorted(self.escaped & set(original)),
        }
        return {key: value for key, value in found.items() if value}

    def split_cells(self, cells: dict[str, str]) -> dict[str, str]:
        """Return the cells of a Stage 00a row as the columns of 00b."""
        row: dict[str, str] = {}
        for name, cell in cells.items():
            if name not in self.drop:
                self.spread(name, cell, row)
        return row

    def spread(
        self,
        name: str,
        cell: str,
        row: dict[str, str],
        *,
        nested: bool = False,
    ) -> None:
        """Put the cell of ``name`` in ``row``, lifting its keys.

        A ``nested`` object (itself a key of a lifted column) may be
        missing, which leaves its key columns empty.
        """
        found: dict[str, str] = {}
        if name in self.lists:
            skipped = self.skip.get(name, ())
            spread_list(name, cell, self.lists[name], skipped, found)
        elif name in self.labelled:
            skipped = self.skip.get(name, ())
            spread_labelled(name, cell, self.labelled[name], skipped, found)
        elif name in self.features:
            keys = self.features[name]
            if nested and not cell:
                found = dict.fromkeys((part(name, key) for key in keys), "")
            else:
                spread_features(name, cell, keys, found)
        elif name in self.objects:
            keys = self.objects[name]
            if nested and not cell:
                found = dict.fromkeys((part(name, key) for key in keys), "")
            else:
                text = unescape(cell) if name in self.escaped else cell
                skipped = self.skip.get(name, ())
                spread_object(name, text, keys, skipped, found)
        else:
            row[name] = cell
            return
        for column, value in found.items():
            self.spread(column, value, row, nested=True)


def kept_keys(lists: Keys, skip: Keys, drop: frozenset[str]) -> Keys:
    """Return the keys of ``lists`` that stay after skip and drop."""
    return {
        name: tuple(key for key in keys if key not in skip.get(name, ()))
        for name, keys in lists.items()
        if name not in drop
    }


LIFTS = {
    "kaikki_enwiktionary": Lift(
        KAIKKI_EN_DROP,
        kept_keys(KAIKKI_EN_LISTS, KAIKKI_EN_SKIP, KAIKKI_EN_DROP),
        skip=KAIKKI_EN_SKIP,
    ),
    "kaikki_plwiktionary": Lift(
        KAIKKI_PL_DROP,
        kept_keys(KAIKKI_PL_LISTS, KAIKKI_PL_SKIP, KAIKKI_PL_DROP),
        skip=KAIKKI_PL_SKIP,
    ),
    "korba": Lift(
        frozenset({"node_path", "tag"}),
        lists={"record.children": KORBA_CHILDREN},
        objects={
            "record": ("attributes", "children"),
            "record.attributes": KORBA_ATTRIBUTES,
        },
        skip={"record": ("tag", "text", "tail")},
    ),
    "polish_wfn": Lift(frozenset({"field_3", "field_4"})),
    "wiktionary_prefixes": Lift(frozenset({"revid_en", "revid_pl"})),
    "wiktionary_suffixes": Lift(frozenset({"revid_en", "revid_pl"})),
    "unisegments_metamorphosis": Lift(
        objects={"annotation_json": ("UD_feats", "segmentation")},
        escaped=frozenset({"annotation_json"}),
        skip={"annotation_json": ("PPM", "annot_name")},
        features={"annotation_json.UD_feats": UD_FEATURES},
    ),
    "nkjp1m": Lift(
        frozenset({"nkjp_ids", "nkjp_par", "nkjp_sent", "nkjp_text", "split"})
    ),
    "obserwatorium_uw": Lift(
        frozenset({"id", "lookup_url", "url", "headword_source"}),
        {"senses": ("tags", "fields"), "tags": ("label",)},
        skip={"fields": OBSERVATORIUM_SKIP},
        labelled={"fields": OBSERVATORIUM_LABELS},
    ),
}


def splitter(source: str) -> Splitter:
    """Return the function that splits the rows of ``source``."""
    return LIFTS[source].split_cells
