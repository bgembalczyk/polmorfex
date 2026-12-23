"""Functions of the ``polish_wfn`` stage."""

import io
import zipfile
from collections import Counter
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import SampledTsvWriter, read_columns
from polmorfex.core.morphology import canonical_word, is_word
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.polish_wfn.constants import WFN_MEMBER
from polmorfex.pipeline.relation_partition import DerivMeta
from polmorfex.readers import declared_files
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import Derivations
    from polmorfex.readers import Entry
from polmorfex.pipeline.polish_wfn.constants import (
    AFFIX_LISTS,
    COLUMNS,
    MIN_PL_ONLY_LENGTH,
    NEGATION,
    UNKNOWN_POS,
)


def read_affixes(
    sources_dir: Path,
    source_ids: frozenset[str] | None = None,
) -> tuple[set[tuple[str, str]], dict[tuple[str, str], str]]:
    """Return trusted affixes, and why the other ones are not."""
    trusted: set[tuple[str, str]] = set()
    untrusted: dict[tuple[str, str], str] = {}
    for source_id, affix_type in AFFIX_LISTS.items():
        if source_ids is not None and source_id not in source_ids:
            continue
        manifest = find_manifest(sources_dir, source_id)
        (path,) = declared_files(manifest, sources_dir, ".tsv")
        # Only the suffix table says what kind of entry a row is.
        kind = ("kind",) if affix_type == "suffix" else ()
        columns = (affix_type, "sources", *kind)
        for name, listed_in, *kinds in read_columns(path, columns):
            affix = (name, affix_type)
            if kinds == ["suffix_form"]:
                untrusted[affix] = "suffix_form_only"
            elif len(name) < MIN_PL_ONLY_LENGTH and listed_in == "pl":
                untrusted[affix] = "pl_only_short_affix"
            else:
                trusted.add(affix)
    return trusted, untrusted


def parsed_affixes(
    entries: Iterable[Entry],
) -> tuple[set[tuple[str, str]], dict[tuple[str, str], str]]:
    """Return trusted affixes, and why the other ones are not.

    The affixes are the rows of the Wiktionary lists of Stage 00c. The
    variants of a trusted affix are trusted with it, as the forms it
    takes before some sounds.
    """
    trusted: set[tuple[str, str]] = set()
    untrusted: dict[tuple[str, str], str] = {}
    for entry in entries:
        info = entry.affix_info
        if info is None:
            continue
        affix_type = entry.affix.rpartition(":")[2]
        affix = (info.name, affix_type)
        if info.kind == "suffix_form":
            untrusted[affix] = "suffix_form_only"
        elif len(info.name) < MIN_PL_ONLY_LENGTH and info.editions == ("pl",):
            untrusted[affix] = "pl_only_short_affix"
        else:
            trusted.add(affix)
            trusted.update((variant, affix_type) for variant in info.variants)
    return trusted, untrusted


def read_links(path: Path) -> Iterator[Pair]:
    """Yield ``(word, base_lemma)`` for every node with a parent."""
    words: dict[str, str] = {}
    links: list[tuple[str, str]] = []
    with zipfile.ZipFile(path) as archive, archive.open(WFN_MEMBER) as raw:
        lines = io.TextIOWrapper(raw, encoding="utf-8")
        for number, line in enumerate(lines, start=1):
            parts = split_tsv_line(line)
            if parts == [""]:
                continue
            if len(parts) != COLUMNS:
                msg = f"Malformed row at {path}:{number}"
                raise ValueError(msg)
            node, word, parent = parts[0], canonical_word(parts[1]), parts[4]
            words[node] = word
            if parent:
                links.append((word, parent))
    for word, parent in links:
        yield word, words[parent]


def affix_of(word: str, base: str) -> tuple[str, str] | None:
    """Return ``(affix, affix_type)`` if the words differ by one."""
    if len(word) <= len(base):
        return None
    if word.endswith(base):
        return word.removesuffix(base), "prefix"
    if word.startswith(base):
        return word.removeprefix(base), "suffix"
    return None


def merge_polish_wfn(  # noqa: PLR0913
    derivations: Derivations,
    sources_dir: Path,
    downloads_dir: Path,
    allowed: frozenset[str],
    *,
    links: Iterable[Pair] | None = None,
    source_ids: frozenset[str] | None = None,
    affixes: tuple[set[tuple[str, str]], dict[tuple[str, str], str]]
    | None = None,
) -> list[tuple[Pair, str]]:
    """Add usable links to ``derivations``; return the deferred ones."""
    if links is None:
        manifest = find_manifest(sources_dir, SourceFlag.POLISH_WFN.source_id)
        (path,) = declared_files(manifest, downloads_dir, ".zip")
        links = read_links(path)
    known = {
        (meta.morpheme, meta.affix_type)
        for _, metas in derivations.values()
        for meta in metas
    }
    trusted, untrusted = (
        read_affixes(sources_dir, source_ids) if affixes is None else affixes
    )
    known |= trusted
    # A second cut of the same type would spoil MorphyNet's one.
    taken = {
        (word, meta.affix_type)
        for (word, _), (_, metas) in derivations.items()
        for meta in metas
    }
    deferred: list[tuple[Pair, str]] = []
    for word, base in links:
        pair = (word, base)
        if pair in derivations:
            mask, metas = derivations[pair]
            derivations[pair] = (mask | SourceFlag.POLISH_WFN, metas)
            continue
        affix = affix_of(word, base)
        if not (is_word(word) and is_word(base)):
            reason = "not_a_word"
        elif word not in allowed or base not in allowed:
            reason = "lemma_not_in_stage01"
        elif affix is None:
            reason = "no_concatenation"
        elif affix == (NEGATION, "prefix"):
            reason = "negation"
        elif affix not in known:
            reason = untrusted.get(affix, "unknown_affix")
        elif (word, affix[1]) in taken:
            reason = "morphynet_priority"
        else:
            meta = DerivMeta(*affix, UNKNOWN_POS, UNKNOWN_POS)
            derivations[pair] = (SourceFlag.POLISH_WFN, {meta})
            continue
        deferred.append((pair, reason))
    deferred.sort()
    return deferred


def write_wfn_deferred(
    output_dir: Path, deferred: list[tuple[Pair, str]], public_sources: int
) -> dict[str, object]:
    """Write ``deferred/polish_wfn.tsv`` and return its summary."""
    deferred_dir = output_dir / "deferred"
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (
                deferred_dir / "polish_wfn.tsv",
                deferred_dir / "sample_polish_wfn.tsv",
            ),
            ["word", "base_lemma", "reason"],
            public_sources=public_sources,
        )
        for (word, base), reason in deferred:
            table.write(
                (word, base, reason),
                sampled=in_canary_sample(word, SAMPLE_MODULUS),
                sources=SourceFlag.POLISH_WFN,
            )
    reasons = Counter(reason for _, reason in deferred)
    return {
        "name": "polish_wfn",
        "description": (
            "Polish WFN links without a usable known affix, set aside "
            "for later review."
        ),
        "deferred_count": len(deferred),
        "by_reason": dict(sorted(reasons.items())),
        **table.summary(output_dir),
    }
