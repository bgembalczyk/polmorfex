"""Stage 00b tables whose JSON keys are columns of their own.

A source listed in ``LIFTS`` has other columns in Stage 00b than in
Stage 00a: some columns are dropped, and the keys of the JSON in others
become columns named ``column.key``. Two kinds of columns are lifted:

* a list of objects, such as ``forms``: ``[{"form": "kota"}, ...]``.
  Each key gets a column with the list of its values, one for each
  object (``null`` where the object has no such key).
* an object, such as the KORBA ``record``, which every row has. Each
  key gets a column with its value (an empty cell where the object has
  no such key, so ``{}`` has only empty cells). Such a column of Stage
  00a may hold the JSON as escaped text (``escaped``).

* a feature string, such as the UD features ``Case=Nom|Number=Sing``,
  whose groups (one for each token) are told apart by ``||``. Each
  feature gets a column with the list of its values, one for each group
  (``null`` where the group lacks it). The features must come in the
  order of the listed keys, so that the string can be put back.

* a list of labelled objects, such as the fields of an entry of the
  Observatory dictionary: ``[{"label": "Wymowa", "text": ..., "html":
  ...}]``. Each listed label gets the columns ``column.label.text`` and
  ``column.label.html``, empty where the entry has no such label. The
  order of the objects is not kept, a label occurs once, and a label
  that is not listed is refused.

A key column may be lifted again when its name is listed too (KORBA:
``record`` gives ``record.attributes``, which gives
``record.attributes.corresp``). Anything below a listed level stays
JSON. The order of the keys inside an object is not kept. A key that is
neither listed nor in ``skip`` (keys of an object or of the objects of
a list that are accepted but not kept), or a ``null`` value, is
refused. ``describe`` gives what Stage 00c needs to
join the columns back, innermost first.
"""

from polmorfex.pipeline.lifted_tables.constants import (
    ESCAPED_KEY,
    FEATURE_SEPARATOR,
    FEATURES_KEY,
    GROUP_SEPARATOR,
    KORBA_ATTRIBUTES,
    KORBA_CHILDREN,
    LABEL_VALUES,
    LABELLED_KEY,
    LISTS_KEY,
    NKJP_NS,
    OBSERVATORIUM_LABELS,
    OBSERVATORIUM_SKIP,
    SEPARATOR,
    UD_FEATURES,
    XML_NS,
)
from polmorfex.pipeline.lifted_tables.functions import (
    KAIKKI_EN_DROP,
    KAIKKI_EN_LISTS,
    KAIKKI_EN_SKIP,
    KAIKKI_PL_DROP,
    KAIKKI_PL_LISTS,
    KAIKKI_PL_SKIP,
    LIFTS,
    Lift,
    check_labelled,
    escape,
    join_cells,
    join_column,
    join_features,
    join_labelled,
    join_list,
    join_object,
    json_text,
    kept_keys,
    lifted_columns,
    original_columns,
    part,
    refuse,
    splitter,
    spread_features,
    spread_labelled,
    spread_list,
    spread_object,
    unescape,
)

__all__ = [
    "ESCAPED_KEY",
    "FEATURES_KEY",
    "FEATURE_SEPARATOR",
    "GROUP_SEPARATOR",
    "KAIKKI_EN_DROP",
    "KAIKKI_EN_LISTS",
    "KAIKKI_EN_SKIP",
    "KAIKKI_PL_DROP",
    "KAIKKI_PL_LISTS",
    "KAIKKI_PL_SKIP",
    "KORBA_ATTRIBUTES",
    "KORBA_CHILDREN",
    "LABELLED_KEY",
    "LABEL_VALUES",
    "LIFTS",
    "LISTS_KEY",
    "NKJP_NS",
    "OBSERVATORIUM_LABELS",
    "OBSERVATORIUM_SKIP",
    "SEPARATOR",
    "UD_FEATURES",
    "XML_NS",
    "Lift",
    "check_labelled",
    "escape",
    "join_cells",
    "join_column",
    "join_features",
    "join_labelled",
    "join_list",
    "join_object",
    "json_text",
    "kept_keys",
    "lifted_columns",
    "original_columns",
    "part",
    "refuse",
    "splitter",
    "spread_features",
    "spread_labelled",
    "spread_list",
    "spread_object",
    "unescape",
]
