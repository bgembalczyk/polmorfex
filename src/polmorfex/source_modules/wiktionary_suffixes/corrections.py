"""Explicit fixes of cells whose templates the wiki import lost.

The importer is not in the repository, so the cells are fixed here,
against the Kaikki dumps of the same Wiktionaries.
"""

from polmorfex.pipeline.text_cleanup import CellCorrection

_EN = "kaikki_enwiktionary"
_PL = "kaikki_plwiktionary"

# Suffix and ``meaning_en`` of the cells which are empty.
_EMPTY_MEANINGS = (
    ("ida", "alternative form of -id (“-ide”)"),
    ("iec", "alternative form of -ec"),
    ("iwać", "alternative form of -ywać"),
    ("iś", "alternative form of -ś"),
    ("morfa", "alternative form of -morf"),
    ("osmia", "-osmia (smell; odour)"),
    ("owiszcze", "alternative form of -iszcze"),
    ("ych", "alternative form of -ich"),
    ("yczka", "alternative form of -iczka"),
    ("yczny", "alternative form of -iczny"),
    ("ynka", "alternative form of -inka"),
    ("yszcze", "alternative form of -iszcze"),
    ("ywo", "alternative form of -iwo"),
    ("yzować", "alternative form of -izować"),
    ("yć", "alternative form of -ić"),
    ("ztwo", "alternative spelling of -stwo"),
)

# Suffix, cut ``meaning_en`` and its full text.
_CUT_MEANINGS = (
    (
        "or",
        "forms; noun form of -ora",
        "forms augmentatives; noun form of -ora",
    ),
    (
        "em",
        (
            "forms the of nouns of declension types: masculine I, II, III,"
            " IV, V; neuter I, II, III, IV, V; noun form of -mo"
        ),
        (
            "forms the instrumental singular of nouns of declension types:"
            " masculine I, II, III, IV, V; neuter I, II, III, IV, V;"
            " noun form of -mo"
        ),
    ),
    (
        "sia",
        ": forms feminine diminutives, especially from clipped names",
        (
            "female equivalent of -ś: forms feminine diminutives,"
            " especially from clipped names"
        ),
    ),
    (
        "ariusz",
        "forms masculine agent nouns: compare",
        "forms masculine agent nouns: compare English -er",
    ),
    (
        "ci",
        "(Middle Polish, dialectal); noun form of -cia; adjective form of -ty",
        (
            "(Middle Polish, dialectal) alternative form of -ć;"
            " noun form of -cia; adjective form of -ty"
        ),
    ),
    (
        "yn",
        "(chemistry); noun form of -yna; noun form of -yny",
        (
            "(chemistry) alternative form of -in; noun form of -yna;"
            " noun form of -yny"
        ),
    ),
    (
        "yt",
        "(mineralogy, inorganic chemistry)",
        "(mineralogy, inorganic chemistry) alternative form of -it",
    ),
    ("ynier", "(rare)", "(rare) alternative form of -inier"),
)

_OSC_START = (
    "prasł *-ostь por białor -асць, czes -ost, ros -ость, scs -ость,"
    " słc -osť, słń -ost i "
)
_IN_START = (
    "prasł *-inъ Przyrostek ten posłużył do utworzenia pierwotnych form nazw "
)

# Suffix, broken ``etymology_pl`` and its full text.
_ETYMOLOGIES = (
    (
        "alny",
        "pol -al -ny etym2n łac -alis -ālis, ~e + pol -ny",
        "pol -al -ny; łac -ālis, ~e + pol -ny",
    ),
    ("ość", f"{_OSC_START}etym2n ukr -ість -ість", f"{_OSC_START}ukr -ість"),
    (
        "in",
        f"{_IN_START}źródło dla pl Będzin , źródło dla pl Połczyn .",
        f"{_IN_START}pol Będzin, pol Połczyn.",
    ),
    ("yna", "zob -ina#pl -ina", "zob -ina"),
)

CORRECTIONS = (
    *(
        CellCorrection(suffix, "meaning_en", "", new, _EN)
        for suffix, new in _EMPTY_MEANINGS
    ),
    *(
        CellCorrection(suffix, "meaning_en", old, new, _EN)
        for suffix, old, new in _CUT_MEANINGS
    ),
    *(
        CellCorrection(suffix, "etymology_pl", old, new, _PL)
        for suffix, old, new in _ETYMOLOGIES
    ),
)
