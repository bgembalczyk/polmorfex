"""Values of ``unisegments_metamorphosis`` annotated wrongly.

The source is frozen, so each value is listed as it stands in the
table. Nothing is repaired; the values go to ``deferred``.
"""

from polmorfex.pipeline.item_deferral import BrokenItem, ItemDeferralSpec

_WRONG_ANNOTATION = "wrong_annotation"

BROKEN_ITEMS = ItemDeferralSpec(
    key_column="form",
    items=tuple(
        BrokenItem(form, column, value, _WRONG_ANNOTATION)
        for form, column, value in (
            # Forms of the second person.
            ("wami", "person", "1"),
            ("wasze", "person", "1"),
            ("byle", "upos", "AUX"),
            # ``jesteś`` is ``AUX``.
            ("jesteśmy", "upos", "VERB"),
        )
    ),
)
