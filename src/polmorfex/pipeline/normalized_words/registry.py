"""Registry of the Stage 00c word adapters."""

from functools import partial
from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.normalized_words.adapters import (
    affix,
    borrowings,
    ccpl,
    dog,
    kaikki,
    korba,
    morfeusz,
    morphynet,
    mtg,
    nkjp,
    psych,
    slang,
    token,
    uw,
    vulgar,
    wfn,
    youth,
    zabawa,
)
from polmorfex.pipeline.normalized_words.functions import adapt, tabular
from polmorfex.pipeline.normalized_words.plwn import plwn
from polmorfex.readers.lexical import (
    KaikkiEnWiktionaryReader,
    KaikkiPlWiktionaryReader,
    UnisegmentsMetamorphosisReader,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import Adapter, Normalized

ADAPTERS: dict[str, Adapter] = {
    "morphynet": morphynet,
    "sgjp": partial(adapt, adapter=morfeusz, once=False),
    "polimorf": partial(adapt, adapter=morfeusz, once=False),
    "unisegments_metamorphosis": partial(
        adapt,
        adapter=partial(
            tabular,
            columns=(
                "form",
                "lemma",
                "upos",
                "segmentation",
                "annotation_json",
            ),
            parser=UnisegmentsMetamorphosisReader.parse_entries,
        ),
    ),
    "nkjp1m": partial(adapt, adapter=nkjp, once=False),
    "korba": partial(adapt, adapter=korba, once=False),
    "polish_wfn": partial(adapt, adapter=wfn),
    "wiktionary_prefixes": partial(
        adapt, adapter=partial(affix, kind="prefix"), field="examples"
    ),
    "wiktionary_suffixes": partial(
        adapt, adapter=partial(affix, kind="suffix"), field="examples"
    ),
    "kaikki_plwiktionary": partial(kaikki, reader=KaikkiPlWiktionaryReader),
    "kaikki_enwiktionary": partial(kaikki, reader=KaikkiEnWiktionaryReader),
    "plwordnet": plwn,
    "zabawa_english_loans": partial(adapt, adapter=zabawa),
    "it_english_borrowings": borrowings,
    "klauze_dog_names": partial(adapt, adapter=dog),
    "obserwatorium_uw": partial(adapt, adapter=uw),
    "ojikm_slownik": partial(adapt, adapter=slang),
    "slangu_pl": partial(adapt, adapter=slang),
    "ban_pl_vulgarisms": partial(adapt, adapter=vulgar),
    "8tags": partial(adapt, adapter=token, once=False),
    "ban_pl": partial(adapt, adapter=token, once=False),
    "ojikm_korpus": partial(adapt, adapter=token, once=False),
    "polish_youth_slang_classification": partial(
        adapt, adapter=youth, once=False
    ),
    "mtg_sociolect_wojcik": partial(adapt, adapter=mtg),
    "psychatog_mtg_slang": partial(adapt, adapter=psych, once=False),
    "ccpl": ccpl,
}


def normalize_words(source: str, path: Path) -> Iterator[Normalized]:
    """Yield entries and their record provenance from Stage 00b."""
    if source not in ADAPTERS:
        msg = f"No Stage 00c adapter for {source}"
        raise ValueError(msg)
    with path.open(encoding="utf-8") as handle:
        header = split_tsv_line(next(handle))
        rows = (
            dict(zip(header, split_tsv_line(line), strict=True))
            for line in handle
        )
        yield from ADAPTERS[source](rows)
