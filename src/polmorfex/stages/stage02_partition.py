"""Split Stage 02 pairs into disjoint tables and queues."""

from collections import Counter
from dataclasses import dataclass
from itertools import chain
from typing import NamedTuple

type Pair = tuple[str, str]


class DerivMeta(NamedTuple):
    """One derivational annotation of a pair."""

    morpheme: str
    affix_type: str
    source_pos: str
    target_pos: str


class DeferredRow(NamedTuple):
    """A pair set aside because its annotations conflict."""

    pair: Pair
    origin: str
    inflection_mask: int
    derivation_mask: int
    metas: set[DerivMeta]


def _has_conflicting_morpheme(metas: set[DerivMeta]) -> bool:
    morphemes = {meta.morpheme for meta in metas}
    affix_types = {meta.affix_type for meta in metas}
    return len(morphemes) > 1 or len(affix_types) > 1


def _resolve_morpheme_conflict(
    pair: Pair, metas: set[DerivMeta]
) -> set[DerivMeta]:
    """Cautiously narrow conflicting morphemes of one affix type.

    Keep only candidates matching ``word``. Resolve automatically when:
    - exactly one candidate matches ``word``,
    - exactly one matching candidate aligns cleanly with ``base_lemma``,
    - none align cleanly (stem alternation) and one matching candidate
      is strictly longest.

    Leave ambiguous multi-clean pairs (e.g. ``biernik <- bierny`` with
    ``ik,nik``) unchanged so they stay deferred.
    """
    affix_types = {meta.affix_type for meta in metas}
    if len(affix_types) != 1:
        return metas
    affix_type = next(iter(affix_types))
    word, base = pair
    candidates = sorted({meta.morpheme for meta in metas})

    if affix_type == "suffix":
        matching = [
            m for m in candidates if word.endswith(m) and len(m) < len(word)
        ]
        clean = [m for m in matching if base.startswith(word.removesuffix(m))]
    elif affix_type == "prefix":
        matching = [
            m for m in candidates if word.startswith(m) and len(m) < len(word)
        ]
        clean = [m for m in matching if word == m + base]
    else:
        return metas

    chosen: str | None = None
    if len(matching) == 1:
        chosen = matching[0]
    elif len(clean) == 1:
        chosen = clean[0]
    elif not clean and matching:
        max_len = max(len(m) for m in matching)
        longest = [m for m in matching if len(m) == max_len]
        if len(longest) == 1:
            chosen = longest[0]

    if chosen is None:
        return metas
    return {meta for meta in metas if meta.morpheme == chosen}


def _has_conflicting_pos(metas: set[DerivMeta]) -> bool:
    source_poses = {meta.source_pos for meta in metas}
    target_poses = {meta.target_pos for meta in metas}
    return len(source_poses) > 1 or len(target_poses) > 1


@dataclass(slots=True)
class PartitionedRelations:
    """Disjoint Stage 02 tables and deferred queues."""

    inflections: dict[Pair, int]
    identity_forms: dict[str, int]
    derivations: dict[Pair, tuple[int, set[DerivMeta]]]
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]]
    deferred_morph: list[DeferredRow]
    deferred_pos: list[DeferredRow]
    deferred_multi_lemma_infl: dict[Pair, int]


def partition_relations(
    clean_infl: dict[Pair, int],
    raw_deriv: dict[Pair, tuple[int, set[DerivMeta]]],
) -> PartitionedRelations:
    """Split pairs into the Stage 02 tables and queues."""
    overlap = set(clean_infl) & set(raw_deriv)
    non_identity_infl: dict[Pair, int] = {}
    identity_forms: dict[str, int] = {}
    for pair, mask in clean_infl.items():
        if pair in overlap:
            continue
        word, lemma = pair
        if word == lemma:
            identity_forms[word] = mask
        else:
            non_identity_infl[pair] = mask

    # Identity pairs deliberately do not count as a second lemma:
    # "rad" -> "rada" stays unambiguous next to "rad" -> "rad".
    word_counts = Counter(word for word, _ in non_identity_infl)
    only_infl: dict[Pair, int] = {}
    multi_lemma_infl: dict[Pair, int] = {}
    for pair, mask in non_identity_infl.items():
        if word_counts[pair[0]] > 1:
            multi_lemma_infl[pair] = mask
        else:
            only_infl[pair] = mask

    only_deriv: dict[Pair, tuple[int, set[DerivMeta]]] = {}
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]] = {}
    deferred_morph: list[DeferredRow] = []
    deferred_pos: list[DeferredRow] = []

    for pair, (deriv_mask, raw_metas) in raw_deriv.items():
        origin = "ambiguous" if pair in overlap else "derivations"
        infl_mask = clean_infl[pair] if pair in overlap else 0
        metas = (
            _resolve_morpheme_conflict(pair, raw_metas)
            if _has_conflicting_morpheme(raw_metas)
            else raw_metas
        )
        if _has_conflicting_morpheme(metas):
            deferred_morph.append(
                DeferredRow(pair, origin, infl_mask, deriv_mask, metas)
            )
        elif _has_conflicting_pos(metas):
            deferred_pos.append(
                DeferredRow(pair, origin, infl_mask, deriv_mask, metas)
            )
        elif pair in overlap:
            ambiguous[pair] = (infl_mask, deriv_mask, metas)
        else:
            only_deriv[pair] = (deriv_mask, metas)

    return PartitionedRelations(
        inflections=only_infl,
        identity_forms=identity_forms,
        derivations=only_deriv,
        ambiguous=ambiguous,
        deferred_morph=deferred_morph,
        deferred_pos=deferred_pos,
        deferred_multi_lemma_infl=multi_lemma_infl,
    )


def collect_related_words(part: PartitionedRelations) -> set[str]:
    """Return words taking part in any non-identity relation."""
    pairs = chain(
        part.inflections,
        part.deferred_multi_lemma_infl,
        part.derivations,
        part.ambiguous,
        (row.pair for row in part.deferred_morph),
        (row.pair for row in part.deferred_pos),
    )
    return set(chain.from_iterable(pairs))
