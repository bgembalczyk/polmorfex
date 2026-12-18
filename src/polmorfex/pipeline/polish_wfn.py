"""Turn Polish Word-Formation Network links into derivation pairs.

The network names no affix, so a link is used only when one word is
the other plus a prefix or suffix that MorphyNet already knows or that
the English or Polish Wiktionary lists. A short affix that only the
Polish one lists, and an entry that is only an inflected form of a
suffix, are not trusted unless MorphyNet has them.
MorphyNet annotations always win. Everything else is deferred.
"""

import io
import zipfile
from collections import Counter
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import SampledTsvWriter, read_columns
from polmorfex.core.morphology import Pair, is_word
from polmorfex.core.sampling import in_pair_sample
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.relation_partition import DerivMeta
from polmorfex.readers import declared_files
from polmorfex.sources import find_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

_AFFIX_LISTS = (
    ("wiktionary_prefixes", "prefix"),
    ("wiktionary_suffixes", "suffix"),
)
_MEMBER = "polish-wfn-0.5/polish-wfn.tsv"
_COLUMNS = 5
_NEGATION = "nie"
_UNKNOWN_POS = "U"
_MIN_PL_ONLY_LENGTH = 4
_SAMPLE_MODULUS = 100

type Derivations = dict[Pair, tuple[int, set[DerivMeta]]]


def _read_affixes(
    sources_dir: Path,
    source_ids: frozenset[str] | None = None,
) -> tuple[set[tuple[str, str]], dict[tuple[str, str], str]]:
    """Return trusted affixes, and why the other ones are not."""
    trusted: set[tuple[str, str]] = set()
    untrusted: dict[tuple[str, str], str] = {}
    for source_id, affix_type in _AFFIX_LISTS:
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
            elif len(name) < _MIN_PL_ONLY_LENGTH and listed_in == "pl":
                untrusted[affix] = "pl_only_short_affix"
            else:
                trusted.add(affix)
    return trusted, untrusted


def _read_links(path: Path) -> Iterator[Pair]:
    """Yield ``(word, base_lemma)`` for every node with a parent."""
    words: dict[str, str] = {}
    links: list[tuple[str, str]] = []
    with zipfile.ZipFile(path) as archive, archive.open(_MEMBER) as raw:
        lines = io.TextIOWrapper(raw, encoding="utf-8")
        for number, line in enumerate(lines, start=1):
            parts = split_tsv_line(line)
            if parts == [""]:
                continue
            if len(parts) != _COLUMNS:
                msg = f"Malformed row at {path}:{number}"
                raise ValueError(msg)
            node, word, parent = parts[0], parts[1].lower(), parts[4]
            words[node] = word
            if parent:
                links.append((word, parent))
    for word, parent in links:
        yield word, words[parent]


def _affix_of(word: str, base: str) -> tuple[str, str] | None:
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
) -> list[tuple[Pair, str]]:
    """Add usable links to ``derivations``; return the deferred ones."""
    if links is None:
        manifest = find_manifest(sources_dir, SourceFlag.POLISH_WFN.source_id)
        (path,) = declared_files(manifest, downloads_dir, ".zip")
        links = _read_links(path)
    known = {
        (meta.morpheme, meta.affix_type)
        for _, metas in derivations.values()
        for meta in metas
    }
    trusted, untrusted = _read_affixes(sources_dir, source_ids)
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
        affix = _affix_of(word, base)
        if not (is_word(word) and is_word(base)):
            reason = "not_a_word"
        elif word not in allowed or base not in allowed:
            reason = "lemma_not_in_stage01"
        elif affix is None:
            reason = "no_concatenation"
        elif affix == (_NEGATION, "prefix"):
            reason = "negation"
        elif affix not in known:
            reason = untrusted.get(affix, "unknown_affix")
        elif (word, affix[1]) in taken:
            reason = "morphynet_priority"
        else:
            meta = DerivMeta(*affix, _UNKNOWN_POS, _UNKNOWN_POS)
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
                sampled=in_pair_sample(word, base, _SAMPLE_MODULUS),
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
