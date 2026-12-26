"""Constants of the UniSegments stage 00b compaction."""

INCONSISTENT_ANIMACY_REASON = "inconsistent_animacy"
SEGMENTATION_MISMATCH_REASON = "segmentation_span_mismatch"
UNRESTORABLE_FEATURES_REASON = "unrestorable_features"

UD_FEATURES = (
    "AdpType",
    "Animacy",
    "Aspect",
    "Case",
    "Clitic",
    "ConjType",
    "Degree",
    "Gender",
    "Mood",
    "Number",
    "Number[psor]",
    "NumForm",
    "NumType",
    "Person",
    "Poss",
    "PrepCase",
    "PronType",
    "Tense",
    "Variant",
    "VerbForm",
    "VerbType",
    "Voice",
)

_KEPT_COLUMNS = ("form", "lemma", "upos", "segmentation")
# Table columns holding one UD feature each.
_OWN_COLUMNS = {
    "aspect": "Aspect",
    "case": "Case",
    "degree": "Degree",
    "number": "Number",
    "person": "Person",
    "pron_type": "PronType",
}
COMPACT_COLUMNS: tuple[str, ...] = (
    *_KEPT_COLUMNS,
    "gender",
    *_OWN_COLUMNS,
    "other_feats",
)
# ``Gender`` and ``Animacy`` share the ``gender`` column.
_STORED_FEATURES = {"Gender", "Animacy", *_OWN_COLUMNS.values()}
