"""Type aliases of the ``compound_detection`` stage."""

type Chain = tuple[int, int, tuple[str, ...]]  # start, end, stems+interfixes


type ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type
