"""Functions of the ``relation_partition`` stage."""

from collections import Counter
from typing import TYPE_CHECKING

from polmorfex.core.morphology import (
    POLISH_VOWELS,
    group_pairs_by_word,
    lcp_len,
)
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.constants import (
    LEMMA_POS_FLAGS,
    NON_DICT_SOURCES,
)
from polmorfex.pipeline.relation_partition.named_tuples import (
    ContemporaryInflSplit,
    DeferredRow,
    DerivationPartition,
    DerivMeta,
    KorbaArchaicSplit,
    LemmaCountSplit,
    MultiLemmaPromotion,
    ParticipleChainResolution,
    ProperNameSplit,
    SourceConflictResolution,
)
from polmorfex.pipeline.relation_partition.partitioned_relations import (
    PartitionedRelations,
)
from polmorfex.pipeline.relation_partition.qualified_split import (
    QualifiedSplit,
)
from polmorfex.readers import InflectionMeta

if TYPE_CHECKING:
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import Derivations, PairMasks


def has_conflicting_morpheme(metas: set[DerivMeta]) -> bool:
    """Return True if ``metas`` disagree on morpheme or affix type."""
    morphemes = {meta.morpheme for meta in metas}
    affix_types = {meta.affix_type for meta in metas}
    return len(morphemes) > 1 or len(affix_types) > 1


def is_inflectional_tail(tail: str, source_poses: set[str]) -> bool:
    """Return True if dropped base tail drops no stem consonants."""
    if not tail or all(ch in POLISH_VOWELS for ch in tail):
        return True
    return (
        source_poses == {"V"}
        and tail.endswith("ć")
        and all(ch in POLISH_VOWELS for ch in tail[:-1])
    )


def suffix_resolution_safe(
    word: str,
    base: str,
    chosen: str,
    chosen_metas: set[DerivMeta],
) -> bool:
    """Reject suffix cuts eating stem consonants from base."""
    stem = word.removesuffix(chosen)
    if not base.startswith(stem):
        return True
    tail = base[len(stem) :]
    source_poses = {meta.source_pos for meta in chosen_metas}
    if len(stem) < lcp_len(word, base):
        return is_inflectional_tail(tail, source_poses)
    return not (
        len(tail) == 1 and tail not in POLISH_VOWELS and source_poses != {"V"}
    )


def narrow_clean_suffixes(
    word: str,
    base: str,
    clean: list[str],
    metas: set[DerivMeta],
) -> list[str]:
    """Narrow ``clean`` suffixes by the tails left in ``base``."""
    if len(clean) <= 1:
        return clean
    narrowed = [
        morph
        for morph in clean
        if is_inflectional_tail(
            base[len(word.removesuffix(morph)) :],
            {meta.source_pos for meta in metas if meta.morpheme == morph},
        )
    ]
    return narrowed if len(narrowed) == 1 else clean


def pick_cautious_affix(matching: list[str], clean: list[str]) -> str | None:
    """Pick one affix from ``matching`` or ``clean``."""
    if len(matching) == 1:
        return matching[0]
    if len(clean) == 1:
        return clean[0]
    if not clean and matching:
        max_len = max(len(m) for m in matching)
        longest = [m for m in matching if len(m) == max_len]
        if len(longest) == 1:
            return longest[0]
    return None


def resolve_morpheme_conflict(
    pair: Pair, metas: set[DerivMeta]
) -> set[DerivMeta]:
    """Cautiously narrow conflicting morphemes of one affix type.

    Keep only candidates matching ``word``. Resolve automatically when:
    - exactly one candidate matches ``word``,
    - exactly one matching candidate aligns cleanly with ``base_lemma``
      (narrowing multiple clean suffix candidates to the unique one
      preserving all stem consonants, if any),
    - none align cleanly (stem alternation) and one matching candidate
      is strictly longest.

    For clean suffix splits, cuts shorter than ``lcp(word, base)`` are
    allowed only when the dropped tail is vowel-only (or verb ``-Vć``),
    and dropping a single consonant from a non-``V`` base is rejected.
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
        clean = narrow_clean_suffixes(
            word,
            base,
            [m for m in matching if base.startswith(word.removesuffix(m))],
            metas,
        )
    elif affix_type == "prefix":
        matching = [
            m for m in candidates if word.startswith(m) and len(m) < len(word)
        ]
        clean = [m for m in matching if word == m + base]
    else:
        return metas

    chosen = pick_cautious_affix(matching, clean)
    if chosen is None:
        return metas
    chosen_metas = {meta for meta in metas if meta.morpheme == chosen}
    if affix_type == "suffix" and not suffix_resolution_safe(
        word, base, chosen, chosen_metas
    ):
        return metas
    return chosen_metas


def has_conflicting_pos(metas: set[DerivMeta]) -> bool:
    """Return True if ``metas`` disagree on a part of speech."""
    source_poses = {meta.source_pos for meta in metas}
    target_poses = {meta.target_pos for meta in metas}
    return len(source_poses) > 1 or len(target_poses) > 1


def collect_common_lemma_pos(
    meta_by_pair: dict[Pair, int],
    needed: set[str],
) -> dict[str, set[str]]:
    """Map the ``needed`` lemmas to the parts of speech they have."""
    if not needed or not meta_by_pair:
        return {}
    masks: dict[str, int] = {}
    for (_, lemma), meta in meta_by_pair.items():
        if lemma in needed:
            masks[lemma] = masks.get(lemma, 0) | meta
    return {
        lemma: {code for flag, code in LEMMA_POS_FLAGS if mask & flag}
        for lemma, mask in masks.items()
    }


def narrow_pos_values(
    values: set[str],
    dict_pos: set[str],
) -> set[str]:
    """Narrow ``values`` using the dictionary parts of speech."""
    narrowed = values - {"U"} if len(values) > 1 else values
    if len(narrowed) > 1 and dict_pos:
        matched = narrowed & dict_pos
        if len(matched) == 1:
            return matched
    return narrowed


def resolve_pos_conflict(
    pair: Pair,
    metas: set[DerivMeta],
    lemma_pos: dict[str, set[str]],
) -> set[DerivMeta]:
    """Narrow conflicting POS via MorphyNet U-drop and SGJP POS."""
    word, base = pair
    source_poses = narrow_pos_values(
        {meta.source_pos for meta in metas},
        lemma_pos.get(base, set()),
    )
    target_poses = narrow_pos_values(
        {meta.target_pos for meta in metas},
        lemma_pos.get(word, set()),
    )
    if len(source_poses) != 1 or len(target_poses) != 1:
        return metas
    source_pos = next(iter(source_poses))
    target_pos = next(iter(target_poses))
    return {
        DerivMeta(meta.morpheme, meta.affix_type, source_pos, target_pos)
        for meta in metas
    }


def is_proper_name_only(meta: int) -> bool:
    """Return True if Morfeusz only tagged this pair as proper name."""
    return bool(meta & InflectionMeta.HAS_PROPER) and not bool(
        meta & InflectionMeta.HAS_COMMON
    )


def is_abbreviation_only(meta: int) -> bool:
    """Return True if every POS-tagged observation of pair is brev."""
    return bool(meta & InflectionMeta.HAS_BREV) and not bool(
        meta & InflectionMeta.HAS_NON_BREV
    )


def is_participle_gerund_only(meta: int) -> bool:
    """Return True if ``meta`` marks only participles and gerunds."""
    return bool(meta & InflectionMeta.HAS_PARTICIPLE_GERUND) and not bool(
        meta & InflectionMeta.HAS_NON_PARTICIPLE_GERUND
    )


def is_nominal_modifier_only(meta: int) -> bool:
    """Return True if ``meta`` is a nominal modifier only."""
    return bool(meta & InflectionMeta.HAS_NOMINAL_MODIFIER) and not bool(
        meta & InflectionMeta.HAS_PARTICIPLE_GERUND
    )


def is_base_participle_gerund(meta: int) -> bool:
    """Return True if the base of ``meta`` is a participle or gerund."""
    return bool(meta & InflectionMeta.HAS_BASE_PARTICIPLE_GERUND)


def format_identity_pos(meta: int) -> str:
    """Format coarse SGJP/PoliMorf POS (or proper) for identity form."""
    if is_proper_name_only(meta):
        return "proper"
    codes = sorted(code for flag, code in LEMMA_POS_FLAGS if meta & flag)
    return ",".join(codes)


def resolve_qualified_multi_lemma(
    multi_lemma_infl: dict[Pair, int],
    meta_by_pair: dict[Pair, int],
) -> QualifiedSplit:
    """Defer archaic/dialect/rare pairs conflicting with modern ones."""
    return QualifiedSplit.resolve(multi_lemma_infl, meta_by_pair)


def resolve_source_conflicts(
    common_infl: PairMasks,
) -> SourceConflictResolution:
    """Drop NKJP1M-only and PoliMorf-only pairs on multi-lemma words."""
    by_word = group_pairs_by_word(common_infl)

    remaining: PairMasks = {}
    removed_nkjp: PairMasks = {}
    removed_polimorf: PairMasks = {}

    for entries in by_word.values():
        if len(entries) == 1:
            pair, mask = entries[0]
            remaining[pair] = mask
            continue

        has_dict = any(mask & ~NON_DICT_SOURCES for _, mask in entries)
        after_nkjp: list[tuple[Pair, int]] = []
        for pair, mask in entries:
            if has_dict and (mask & ~SourceFlag.KORBA) == SourceFlag.NKJP1M:
                removed_nkjp[pair] = mask
            else:
                after_nkjp.append((pair, mask))

        if len(after_nkjp) > 1 and any(
            mask & SourceFlag.SGJP for _, mask in after_nkjp
        ):
            for pair, mask in after_nkjp:
                if (mask & ~SourceFlag.KORBA) == SourceFlag.POLIMORF:
                    removed_polimorf[pair] = mask
                else:
                    remaining[pair] = mask
        else:
            remaining.update(after_nkjp)

    return SourceConflictResolution(
        remaining=remaining,
        removed_nkjp=removed_nkjp,
        removed_polimorf=removed_polimorf,
    )


def partition_derivations(
    clean_infl: PairMasks,
    raw_deriv: Derivations,
    overlap: set[Pair],
    meta_by_pair: PairMasks,
) -> DerivationPartition:
    """Split the derivations into kept, ambiguous and deferred rows."""
    only_deriv: Derivations = {}
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]] = {}
    deferred_morph: list[DeferredRow] = []
    deferred_pos: list[DeferredRow] = []

    resolved_morph: list[tuple[Pair, str, int, int, set[DerivMeta]]] = []
    pos_conflict_lemmas: set[str] = set()
    for pair, (deriv_mask, raw_metas) in raw_deriv.items():
        origin = "ambiguous" if pair in overlap else "derivations"
        infl_mask = clean_infl[pair] if pair in overlap else 0
        metas = (
            resolve_morpheme_conflict(pair, raw_metas)
            if has_conflicting_morpheme(raw_metas)
            else raw_metas
        )
        if has_conflicting_morpheme(metas):
            deferred_morph.append(
                DeferredRow(pair, origin, infl_mask, deriv_mask, metas)
            )
            continue
        if has_conflicting_pos(metas):
            pos_conflict_lemmas.update(pair)
        resolved_morph.append((pair, origin, infl_mask, deriv_mask, metas))

    lemma_pos = collect_common_lemma_pos(meta_by_pair, pos_conflict_lemmas)
    for pair, origin, infl_mask, deriv_mask, raw_metas in resolved_morph:
        metas = (
            resolve_pos_conflict(pair, raw_metas, lemma_pos)
            if has_conflicting_pos(raw_metas)
            else raw_metas
        )
        if has_conflicting_pos(metas):
            deferred_pos.append(
                DeferredRow(pair, origin, infl_mask, deriv_mask, metas)
            )
        elif pair in overlap:
            ambiguous[pair] = (infl_mask, deriv_mask, metas)
        else:
            only_deriv[pair] = (deriv_mask, metas)
    return DerivationPartition(
        only_derivations=only_deriv,
        ambiguous=ambiguous,
        deferred_morph=deferred_morph,
        deferred_pos=deferred_pos,
    )


def participle_shortcuts_for_word(
    entries: list[tuple[Pair, int]],
    active_links: set[Pair],
    meta_by_pair: dict[Pair, int],
) -> set[Pair]:
    """Find the participle shortcut links of one word."""
    intermediates = [
        pair[1]
        for pair, _ in entries
        if is_nominal_modifier_only(meta_by_pair.get(pair, 0))
    ]
    if not intermediates:
        return set()

    shortcuts: set[Pair] = set()
    for pair, _ in entries:
        if not is_participle_gerund_only(meta_by_pair.get(pair, 0)):
            continue
        verb = pair[1]
        if any(
            (inter, verb) in active_links
            and is_base_participle_gerund(meta_by_pair.get((inter, verb), 0))
            for inter in intermediates
            if inter != verb
        ):
            shortcuts.add(pair)
    return shortcuts


def resolve_participle_gerund_chains(
    multi_lemma_infl: PairMasks,
    active_links: set[Pair],
    meta_by_pair: PairMasks,
) -> ParticipleChainResolution:
    """Promote unambiguous verb -> participle/gerund -> word chains."""
    by_word = group_pairs_by_word(multi_lemma_infl)

    promoted: PairMasks = {}
    remaining: PairMasks = {}
    removed_shortcuts: PairMasks = {}

    for entries in by_word.values():
        shortcuts = participle_shortcuts_for_word(
            entries, active_links, meta_by_pair
        )
        kept = [
            (pair, mask) for pair, mask in entries if pair not in shortcuts
        ]
        if shortcuts and len(kept) == 1:
            kept_pair, kept_mask = kept[0]
            promoted[kept_pair] = kept_mask
            removed_shortcuts.update(
                (pair, mask) for pair, mask in entries if pair in shortcuts
            )
        else:
            remaining.update(entries)

    return ParticipleChainResolution(
        promoted=promoted,
        remaining=remaining,
        removed_shortcuts=removed_shortcuts,
    )


def split_korba_archaic(
    clean_infl: PairMasks,
) -> KorbaArchaicSplit:
    """Split off the pairs that only KORBA lists, as archaic."""
    contemporary: PairMasks = {}
    korba_only: PairMasks = {}
    for pair, mask in clean_infl.items():
        if mask == SourceFlag.KORBA:
            korba_only[pair] = mask
        else:
            contemporary[pair] = mask
    return KorbaArchaicSplit(contemporary=contemporary, korba_only=korba_only)


def split_contemporary_infl(
    contemporary_infl: PairMasks,
    overlap: set[Pair],
    meta_by_pair: PairMasks,
) -> ContemporaryInflSplit:
    """Split pairs into common, proper-name and identity relations."""
    common_infl: PairMasks = {}
    proper_name_infl: PairMasks = {}
    identity_forms: dict[str, int] = {}
    identity_pos: dict[str, str] = {}
    for pair, mask in contemporary_infl.items():
        if pair in overlap:
            continue
        word, lemma = pair
        if word == lemma:
            identity_forms[word] = mask
            identity_pos[word] = format_identity_pos(meta_by_pair.get(pair, 0))
        elif is_proper_name_only(meta_by_pair.get(pair, 0)):
            proper_name_infl[pair] = mask
        else:
            common_infl[pair] = mask
    return ContemporaryInflSplit(
        common=common_infl,
        proper_name=proper_name_infl,
        identity_forms=identity_forms,
        identity_pos=identity_pos,
    )


def split_by_lemma_count(
    resolved_infl: PairMasks,
) -> LemmaCountSplit:
    """Split pairs into those of one lemma and of several."""
    # Identity pairs deliberately do not count as a second lemma:
    # "rad" -> "rada" stays unambiguous next to "rad" -> "rad".
    word_counts = Counter(word for word, _ in resolved_infl)
    only_infl: PairMasks = {}
    multi_lemma_infl: PairMasks = {}
    for pair, mask in resolved_infl.items():
        if word_counts[pair[0]] > 1:
            multi_lemma_infl[pair] = mask
        else:
            only_infl[pair] = mask
    return LemmaCountSplit(
        single_lemma=only_infl, multi_lemma=multi_lemma_infl
    )


def promote_multi_lemma_infl(
    only_infl: PairMasks,
    multi_lemma_infl: PairMasks,
    active_links: set[Pair],
    meta_by_pair: PairMasks,
) -> MultiLemmaPromotion:
    """Move the pairs of several lemmas that resolve to ``only_infl``.

    Return the qualifier split, the pairs that stay of several lemmas
    and the participle and gerund shortcuts that were removed.
    """
    chains = resolve_participle_gerund_chains(
        multi_lemma_infl, active_links, meta_by_pair
    )
    only_infl.update(chains.promoted)
    multi_lemma_infl = chains.remaining
    removed_shortcuts = chains.removed_shortcuts

    qual = QualifiedSplit.resolve(multi_lemma_infl, meta_by_pair)
    only_infl.update(qual.promoted)
    multi_lemma_infl = qual.remaining

    if qual.promoted:
        active_links.update(chains.promoted)
        active_links.update(qual.promoted)
        cascaded = resolve_participle_gerund_chains(
            multi_lemma_infl, active_links, meta_by_pair
        )
        only_infl.update(cascaded.promoted)
        multi_lemma_infl = cascaded.remaining
        removed_shortcuts.update(cascaded.removed_shortcuts)
    return MultiLemmaPromotion(
        qualifier=qual,
        multi_lemma=multi_lemma_infl,
        removed_shortcuts=removed_shortcuts,
    )


def split_proper_names(
    proper_name_infl: PairMasks,
    only_infl: PairMasks,
) -> ProperNameSplit:
    """Split proper-name pairs into the active and the deferred."""
    proper_word_counts = Counter(word for word, _ in proper_name_infl)
    active_common_words = {word for word, _ in only_infl}
    active_proper_infl: PairMasks = {}
    deferred_proper_infl: PairMasks = {}
    for pair, mask in proper_name_infl.items():
        if (
            proper_word_counts[pair[0]] == 1
            and pair[0] not in active_common_words
        ):
            active_proper_infl[pair] = mask
        else:
            deferred_proper_infl[pair] = mask
    return ProperNameSplit(
        active=active_proper_infl,
        deferred=deferred_proper_infl,
    )


def partition_word_relations(
    clean_infl: dict[Pair, int],
    raw_deriv: Derivations,
    infl_meta: dict[Pair, int] | None = None,
) -> PartitionedRelations:
    """Split pairs into the Stage 02 tables and queues."""
    return PartitionedRelations.build(clean_infl, raw_deriv, infl_meta)


def collect_related_words(part: PartitionedRelations) -> set[str]:
    """Return words taking part in any non-identity relation."""
    return part.related_words()
