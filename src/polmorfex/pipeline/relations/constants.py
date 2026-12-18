"""Constants of the ``relations`` stage."""

RELATIONS_FILENAME = "relations.tsv"


RELATION_COLUMNS = ("word", "other", "relation", "sources")


# The sources whose relations are read so far.
RELATION_SOURCES = frozenset(
    {
        "morphynet",
        "obserwatorium_uw",
        "polish_wfn",
        "sgjp",
        "polimorf",
        "nkjp1m",
        "korba",
        "ccpl",
        "kaikki_enwiktionary",
        "it_english_borrowings",
        "kaikki_plwiktionary",
        "klauze_dog_names",
        "plwordnet",
        "unisegments_metamorphosis",
    }
)


# Relations without a direction are stored once, in sorted order.
SYMMETRIC = frozenset({"family", "synonym", "antonym", "variant", "see_also"})


PART_SEPARATOR = "\x1e"


FLUSH_PAIRS = 200_000
