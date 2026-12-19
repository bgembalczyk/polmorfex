"""Type aliases of the pipeline stages."""

type Chain = tuple[int, int, tuple[str, ...]]  # start, end, stems+interfixes


type ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type


# Inflectional segmentation types
type SlotKey = tuple[str, str, str, str]


type VerbBuckets = dict[str, dict[SlotKey, set[str]]]
