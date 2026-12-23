"""The ``LIFTS`` registry of the ``lifted_tables`` stage."""

from pathlib import PurePath
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline.lifted_tables.constants import (
    KORBA_ATTRIBUTES,
    KORBA_CHILDREN,
    OBSERVATORIUM_LABELS,
    OBSERVATORIUM_SKIP,
    PLWN_RELATION_ATTRIBUTES,
    PLWN_SENSE_ATTRIBUTES,
    UD_FEATURES,
)
from polmorfex.pipeline.lifted_tables.functions import kept_keys
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_DEPTHS,
    KAIKKI_EN_DROP,
    KAIKKI_EN_LISTS,
    KAIKKI_EN_SKIP,
    KAIKKI_PL_DEPTHS,
    KAIKKI_PL_DROP,
    KAIKKI_PL_LISTS,
    KAIKKI_PL_SKIP,
)
from polmorfex.pipeline.lifted_tables.lift import Lift

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Splitter

LIFTS = SourceRegistry(
    "LIFTS",
    {
        "kaikki_enwiktionary": Lift(
            KAIKKI_EN_DROP,
            kept_keys(KAIKKI_EN_LISTS, KAIKKI_EN_SKIP, KAIKKI_EN_DROP),
            skip=KAIKKI_EN_SKIP,
            depths=KAIKKI_EN_DEPTHS,
        ),
        "kaikki_plwiktionary": Lift(
            KAIKKI_PL_DROP,
            kept_keys(KAIKKI_PL_LISTS, KAIKKI_PL_SKIP, KAIKKI_PL_DROP),
            skip=KAIKKI_PL_SKIP,
            depths=KAIKKI_PL_DEPTHS,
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
        "plwordnet": Lift(
            tables={
                # The lemma is in ``written_form`` and
                # ``part_of_speech``; the senses and their relations
                # are in the children.
                "lexical_entries": Lift(
                    drop=frozenset({"lexicon"}),
                    lists={
                        "record.children": ("tag", "attributes", "children"),
                        "record.children.attributes": PLWN_SENSE_ATTRIBUTES,
                        "record.children.children": (
                            "tag",
                            "attributes",
                            "text",
                        ),
                        "record.children.children.attributes": (
                            PLWN_RELATION_ATTRIBUTES
                        ),
                    },
                    objects={"record": ("children",)},
                    skip={
                        "record": ("tag", "attributes", "text", "tail"),
                        "record.children": ("text", "tail"),
                        "record.children.attributes": (
                            "writtenForm",
                            "partOfSpeech",
                        ),
                        "record.children.children": ("tail",),
                    },
                    depths={
                        "record.children.children": 2,
                        "record.children.children.attributes": 2,
                    },
                    nullable=frozenset(
                        {
                            "record.children.attributes",
                            "record.children.children.attributes",
                        }
                    ),
                ),
                # The definitions, examples and relations of a synset.
                "synsets": Lift(
                    drop=frozenset({"lexicon"}),
                    lists={
                        "record.children": ("tag", "attributes", "text"),
                        "record.children.attributes": PLWN_RELATION_ATTRIBUTES,
                    },
                    objects={
                        "record": ("attributes", "children"),
                        "record.attributes": ("ili", "partOfSpeech"),
                    },
                    skip={
                        "record": ("tag", "text", "tail"),
                        "record.attributes": ("id",),
                        "record.children": ("tail",),
                    },
                    nullable=frozenset({"record.children.attributes"}),
                ),
            }
        ),
        "polish_wfn": Lift(frozenset({"field_3", "field_4"})),
        "wiktionary_prefixes": Lift(frozenset({"revid_en", "revid_pl"})),
        "wiktionary_suffixes": Lift(frozenset({"revid_en", "revid_pl"})),
        "unisegments_metamorphosis": Lift(
            lists={"annotation_json.segmentation": ("span",)},
            objects={"annotation_json": ("UD_feats", "segmentation")},
            escaped=frozenset({"annotation_json"}),
            skip={"annotation_json": ("PPM", "annot_name")},
            features={"annotation_json.UD_feats": UD_FEATURES},
        ),
        "nkjp1m": Lift(
            frozenset(
                {"nkjp_ids", "nkjp_par", "nkjp_sent", "nkjp_text", "split"}
            )
        ),
        "obserwatorium_uw": Lift(
            frozenset({"id", "lookup_url", "url", "headword_source"}),
            {
                "senses": ("tags", "fields"),
                "senses.fields": ("label", "text", "html"),
                "senses.tags": ("label",),
                "tags": ("label",),
            },
            skip={"fields": OBSERVATORIUM_SKIP},
            labelled={"fields": OBSERVATORIUM_LABELS},
            depths={"senses.fields": 2, "senses.tags": 2},
        ),
    },
)


def lift_of(source: str, path: str = "") -> Lift:
    """Return the lift of the table at ``path`` of ``source``."""
    lift = LIFTS[source]
    return lift.tables.get(PurePath(path).stem, lift)


def splitter(source: str, path: str = "") -> Splitter:
    """Return the function that splits the rows of a table."""
    return lift_of(source, path).split_cells
