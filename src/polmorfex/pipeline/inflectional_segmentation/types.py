"""Type aliases of the ``inflectional_segmentation`` stage."""

type SlotKey = tuple[str, str, str, str]


type VerbBuckets = dict[str, dict[SlotKey, set[str]]]
