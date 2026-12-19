"""Constants of the ``manual_segmentations`` step of Stage 04."""

MANUAL_SEGMENTATIONS_FILENAME = "manual_segmentations.tsv"
# A lemma family is held out for evaluation when its hash falls here.
EVAL_MODULUS = 5
EVAL = "eval"
TRAIN = "train"
# What the table says of an annotation.
AGREES = "agrees"
DIFFERS = "differs"
NO_HEURISTIC = "no_heuristic"
DEFERRED = "deferred"
STATUSES = (AGREES, DIFFERS, NO_HEURISTIC, DEFERRED)
# Why an annotation is not carried, or does not match.
INVALID_JSON = "invalid_annotation_json"
NO_SPANS = "no_spans"
NOT_A_PARTITION = "spans_not_a_partition"
TEXT_DIFFERS = "text_differs_from_spans"
NOT_IN_STAGE_04 = "word_not_in_stage_04"
HEURISTIC_DIFFERS = "heuristic_differs"
MANUAL_COLUMNS = [
    "word",
    "lemmas",
    "pos",
    "segments",
    "spans",
    "labels",
    "morph_count",
    "sources",
    "annotation",
    "annotator",
    "confidence",
    "alternatives",
    "split",
    "status",
    "reason",
    "heuristic",
]
NATIVE_COLUMNS = (
    "source_row",
    "form",
    "lemma",
    "upos",
    "segmentation",
    "annotation_json",
)
LEMMA_SEPARATOR = "|"
ALTERNATIVE_SEPARATOR = "|"
