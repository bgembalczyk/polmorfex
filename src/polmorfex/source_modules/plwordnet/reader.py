"""Reader for plWordNet 5.0 (Słowosieć) WN-LMF XML."""

import gzip
from typing import TYPE_CHECKING, ClassVar, override

from defusedxml import ElementTree as DefusedET

from polmorfex.readers.base import Entry, Reader, single_word
from polmorfex.source_modules.plwordnet.constants import (
    PLWN_HYPERNYM,
    PLWN_POS,
    PLWN_SKIP,
)
from polmorfex.source_modules.plwordnet.functions import (
    plwn_links,
    plwn_sense_relation,
)

if TYPE_CHECKING:
    from collections.abc import Iterator


class PlWordNetReader(Reader):
    """Reader for plWordNet 5.0 (Słowosieć) WN-LMF XML."""

    source_id = "plwordnet"
    files: ClassVar[tuple[str, ...]] = (
        "plwordnet-5.0-wn-lmf-1.4.1-2026-10-28.xml.gz",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield single-word lemmas and relations from plWordNet."""
        sense_word: dict[str, str] = {}
        sense_rels: list[tuple[str, str, str]] = []
        synset_words: dict[str, list[str]] = {}
        hypernyms: list[tuple[str, str]] = []
        with gzip.open(self.paths[0], "rb") as handle:
            # Archive integrity is verified by SHA-256.
            for _, elem in DefusedET.iterparse(handle, events=("end",)):
                if elem.tag == "LexicalEntry":
                    lemma = elem.find("Lemma")
                    word = (
                        single_word(lemma.attrib["writtenForm"])
                        if lemma is not None
                        else ""
                    )
                    if word and word not in PLWN_SKIP and lemma is not None:
                        pos = PLWN_POS.get(lemma.attrib["partOfSpeech"], "")
                        diminutive = False
                        for sense in elem.findall("Sense"):
                            sense_id = sense.attrib["id"]
                            sense_word[sense_id] = word
                            synset_words.setdefault(
                                sense.attrib["synset"], []
                            ).append(word)
                            for rel in sense.findall("SenseRelation"):
                                if rel.attrib.get("relType") == "diminutive":
                                    diminutive = True
                                if kind := plwn_sense_relation(rel):
                                    # ``(word, sense ID, relation)``:
                                    # the target stays a plWordNet
                                    # sense identifier until
                                    # ``plwn_links`` resolves it.
                                    sense_rels.append(
                                        (word, rel.attrib["target"], kind)
                                    )
                        yield Entry(
                            word,
                            word,
                            pos,
                            qualifiers="zdrobn." if diminutive else "",
                        )
                    elem.clear()
                elif elem.tag == "Synset":
                    synset_id = elem.attrib["id"]
                    if synset_id in synset_words:
                        hypernyms.extend(
                            (synset_id, rel.attrib["target"])
                            for rel in elem.findall("SynsetRelation")
                            if rel.attrib.get("relType") in PLWN_HYPERNYM
                        )
                    elem.clear()
        yield from plwn_links(sense_word, sense_rels, synset_words, hypernyms)
