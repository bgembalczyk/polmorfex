"""Registry of built-in local source fetchers."""

from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher
from polmorfex.sources.local_fetchers.obserwatorium_uw import (
    fetch_obserwatorium_uw,
)
from polmorfex.sources.local_fetchers.ojikm import (
    fetch_ojikm_korpus,
    fetch_ojikm_slownik,
)
from polmorfex.sources.local_fetchers.pdf_extractors import (
    fetch_klauze_names_tsv,
    fetch_mtg_slownik_txt,
)
from polmorfex.sources.local_fetchers.slangu import fetch_slangu_pl

LOCAL_FETCHERS: dict[tuple[str, str], LocalFetcher] = {
    ("mtg_sociolect_wojcik", "slownik.txt"): LocalFetcher(
        build=fetch_mtg_slownik_txt, ratchet=False
    ),
    ("klauze_dog_names", "names.tsv"): LocalFetcher(
        build=fetch_klauze_names_tsv, ratchet=False
    ),
    ("obserwatorium_uw", "entries.jsonl"): LocalFetcher(
        build=fetch_obserwatorium_uw, ratchet=True
    ),
    ("ojikm_slownik", "entries.jsonl"): LocalFetcher(
        build=fetch_ojikm_slownik, ratchet=True
    ),
    ("ojikm_korpus", "units.jsonl"): LocalFetcher(
        build=fetch_ojikm_korpus, ratchet=True
    ),
    ("slangu_pl", "entries.jsonl"): LocalFetcher(
        build=fetch_slangu_pl, ratchet=True
    ),
}


def local_fetcher_for(source_id: str, item_path: str) -> LocalFetcher | None:
    """Return the built-in fetcher for ``(source_id, item_path)``."""
    return LOCAL_FETCHERS.get((source_id, item_path))
