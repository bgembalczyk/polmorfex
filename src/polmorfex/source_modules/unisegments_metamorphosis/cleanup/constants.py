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

KEPT_COLUMNS = ("form", "lemma", "upos", "segmentation")
# Table columns holding one UD feature each.
OWN_COLUMNS = {
    "aspect": "Aspect",
    "case": "Case",
    "degree": "Degree",
    "number": "Number",
    "person": "Person",
    "pron_type": "PronType",
}
COMPACT_COLUMNS: tuple[str, ...] = (
    *KEPT_COLUMNS,
    "gender",
    *OWN_COLUMNS,
    "other_feats",
)
# ``Gender`` and ``Animacy`` share the ``gender`` column.
STORED_FEATURES = {"Gender", "Animacy", *OWN_COLUMNS.values()}

__all__ = [
    "COMPACT_COLUMNS",
    "INCONSISTENT_ANIMACY_REASON",
    "KEPT_COLUMNS",
    "OWN_COLUMNS",
    "SEGMENTATION_MISMATCH_REASON",
    "STORED_FEATURES",
    "UD_FEATURES",
    "UNRESTORABLE_FEATURES_REASON",
]
