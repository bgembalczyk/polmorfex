"""Functions of the ``morph_stats`` stage."""

from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.morphology import (
    MORPH_SEPARATOR,
)

if TYPE_CHECKING:
    from collections import Counter

    from polmorfex.pipeline.morph_stats.derivational_splits import (
        DerivationalSplits,
    )
    from polmorfex.pipeline.morph_stats.types import ExampleKey
from polmorfex.pipeline.morph_stats.constants import ROLE_ORDER
from polmorfex.pipeline.morph_stats.morph_piece import MorphPiece
from polmorfex.pipeline.morph_stats.typed_span import TypedSpan


def suffix_cut_for_word(
    word: str,
    splits: DerivationalSplits,
) -> tuple[int, str] | None:
    """Return the suffix cut of ``word`` and its suffix, if any."""
    suff_morphs = splits.suffix.get(word)
    if suff_morphs is not None:
        stem_part, suffix_part = suff_morphs.split(MORPH_SEPARATOR, 1)
        return len(stem_part), suffix_part
    ps_morphs = splits.prefix_suffix.get(word)
    if ps_morphs is not None:
        pref_part, stem_part, suffix_part = ps_morphs.split(MORPH_SEPARATOR)
        return len(pref_part) + len(stem_part), suffix_part
    return None


def compound_spans(
    compound: tuple[str, str, str],
    suffix_cut: tuple[int, str] | None,
) -> tuple[TypedSpan, ...]:
    """Build the typed spans of a compound split."""
    before, chain, after = compound
    spans: list[TypedSpan] = []
    pos = 0
    if before:
        spans.append(TypedSpan(pos, pos + len(before), "prefix", before))
        pos += len(before)
    for idx, part in enumerate(chain.split(MORPH_SEPARATOR)):
        role = "stem" if idx % 2 == 0 else "interfix"
        spans.append(TypedSpan(pos, pos + len(part), role))
        pos += len(part)
    if after:
        spans.append(TypedSpan(pos, pos + len(after), "suffix", after))
    if suffix_cut is not None:
        cut, suffix_part = suffix_cut
        refined: list[TypedSpan] = []
        for span in spans:
            if span.start < cut < span.end:
                refined.append(
                    TypedSpan(span.start, cut, span.role, span.canonical)
                )
                refined.append(TypedSpan(cut, span.end, "suffix", suffix_part))
            else:
                refined.append(span)
        spans = refined
    return tuple(spans)


def build_lemma_spans(
    word: str,
    deriv_splits: DerivationalSplits,
    compounds: dict[str, tuple[str, str, str]],
) -> tuple[TypedSpan, ...]:
    """Build character-level typed spans for a derived/compound word."""
    if word in compounds:
        return compound_spans(
            compounds[word],
            suffix_cut_for_word(word, deriv_splits),
        )
    ps_morphs = deriv_splits.prefix_suffix.get(word)
    if ps_morphs is not None:
        pref_part, stem_part, suff_part = ps_morphs.split(MORPH_SEPARATOR)
        p_end = len(pref_part)
        s_start = p_end + len(stem_part)
        return (
            TypedSpan(0, p_end, "prefix", pref_part),
            TypedSpan(p_end, s_start, "stem"),
            TypedSpan(s_start, len(word), "suffix", suff_part),
        )
    pref_morphs = deriv_splits.prefix.get(word)
    if pref_morphs is not None:
        prefix_part, _ = pref_morphs.split(MORPH_SEPARATOR, 1)
        cut = len(prefix_part)
        return (
            TypedSpan(0, cut, "prefix", prefix_part),
            TypedSpan(cut, len(word), "stem"),
        )
    suff_morphs = deriv_splits.suffix.get(word)
    if suff_morphs is not None:
        stem_part, suffix_part = suff_morphs.split(MORPH_SEPARATOR, 1)
        cut = len(stem_part)
        return (
            TypedSpan(0, cut, "stem"),
            TypedSpan(cut, len(word), "suffix", suffix_part),
        )
    return (TypedSpan(0, len(word), "stem"),)


def clip_spans(
    text: str,
    spans: tuple[TypedSpan, ...],
    *,
    propagated: bool,
) -> list[MorphPiece]:
    """Clip a lemma's typed spans to ``text`` (an inflectional stem)."""
    limit = len(text)
    pieces: list[MorphPiece] = []
    for span in spans:
        if span.start >= limit:
            break
        end = min(span.end, limit)
        surface = text[span.start : end]
        if span.role == "suffix":
            is_clipped = end < span.end
            origin = (
                "derivational_clipped"
                if is_clipped
                else ("propagated" if propagated else "derivational")
            )
            pieces.append(
                MorphPiece(
                    morph=surface,
                    role="suffix",
                    origin=origin,
                    canonical=span.canonical or surface,
                )
            )
        elif span.role == "prefix":
            origin = "propagated" if propagated else "derivational"
            pieces.append(
                MorphPiece(
                    morph=surface,
                    role="prefix",
                    origin=origin,
                    canonical=span.canonical or surface,
                )
            )
        else:
            pieces.append(MorphPiece(morph=surface, role=span.role))
    return pieces


def add_example(
    examples: list[ExampleKey],
    candidate: ExampleKey,
    limit: int,
) -> None:
    """Add ``candidate`` to ``examples``, keeping at most ``limit``."""
    for index, item in enumerate(examples):
        if item[3] == candidate[3]:
            examples[index] = (*item[:4], item[4] | candidate[4])
            return
    if len(examples) < limit:
        examples.append(candidate)
        examples.sort()
        return
    if candidate < examples[-1]:
        examples[-1] = candidate
        examples.sort()


def format_counter(counts: Counter[str]) -> str:
    """Format ``counts`` as ``key:count`` pairs, most frequent first."""
    if not counts:
        return EMPTY_CELL
    items = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return ",".join(f"{key}:{count}" for key, count in items)


def format_examples(examples: list[ExampleKey]) -> str:
    """Format the example words as a comma-separated cell."""
    if not examples:
        return EMPTY_CELL
    return ",".join(item[3] for item in examples)


def add_pos(counter: Counter[str], pos: str) -> None:
    """Count each tag of the comma-separated ``pos``."""
    if not pos or pos == EMPTY_CELL:
        return
    for tag in pos.split(","):
        if tag:
            counter[intern(tag)] += 1


def add_gram_classes(counter: Counter[str], tags: str) -> None:
    """Count the grammatical classes of the ``|``-separated ``tags``."""
    if not tags or tags == EMPTY_CELL:
        return
    seen: set[str] = set()
    for tag in tags.split("|"):
        head = tag.split(":", 1)[0]
        if head and head not in seen:
            seen.add(head)
            counter[intern(head)] += 1


def other_roles(
    morph: str,
    own_role: str,
    role_sets: dict[str, set[str]],
) -> str:
    """List the other roles ``morph`` plays, as a cell."""
    others = [
        role
        for role in ROLE_ORDER
        if role != own_role and morph in role_sets[role]
    ]
    return ",".join(others) if others else EMPTY_CELL


def ending_stem(idx: int, pieces: tuple[MorphPiece, ...]) -> str | None:
    """Return the morph before the ending at ``idx``, if any."""
    if idx <= 0:
        return None
    prev = idx - 1
    if prev > 0 and pieces[prev].role == "separator":
        prev -= 1
    return pieces[prev].morph
