"""The ``LIFTS`` registry of the ``lifted_tables`` stage."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.constants import (
    KORBA_ATTRIBUTES,
    KORBA_CHILDREN,
    OBSERVATORIUM_LABELS,
    OBSERVATORIUM_SKIP,
    UD_FEATURES,
)
from polmorfex.pipeline.lifted_tables.functions import kept_keys
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_DROP,
    KAIKKI_EN_LISTS,
    KAIKKI_EN_SKIP,
    KAIKKI_PL_DROP,
    KAIKKI_PL_LISTS,
    KAIKKI_PL_SKIP,
)
from polmorfex.pipeline.lifted_tables.lift import Lift

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Splitter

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
