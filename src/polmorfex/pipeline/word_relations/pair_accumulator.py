"""The ``_PairAccumulator`` class."""

from dataclasses import dataclass, field
from sys import intern

from polmorfex.core.morphology import Pair, is_word


@dataclass(slots=True)
class PairAccumulator:
    """Per-worker accumulator of kept and rejected word-lemma pairs."""

    count_freq: bool = False
    kept: dict[Pair, int] = field(default_factory=dict)
    freq: dict[Pair, int] = field(default_factory=dict)
    tags: dict[Pair, set[str]] = field(default_factory=dict)
    rejected: set[Pair] = field(default_factory=set)

    def record(
        self,
        raw_form: str,
        lemmas: list[str],
        meta_and_tag: tuple[int, str],
        *,
        lemma_allowed: bool,
    ) -> None:
        """Record one form with its lemmas, meta and tag."""
        token = raw_form.strip()
        if not token or not is_word(token):
            return
        lower = token.lower()
        meta, raw_tag = meta_and_tag
        tag = intern(raw_tag) if raw_tag else ""
        if lemma_allowed:
            for lemma in lemmas:
                if not lemma:
                    continue
                pair = (lower, lemma)
                self.kept[pair] = self.kept.get(pair, 0) | meta
                if self.count_freq:
                    self.freq[pair] = self.freq.get(pair, 0) + 1
                if tag:
                    existing = self.tags.get(pair)
                    if existing is None:
                        self.tags[pair] = {tag}
                    else:
                        existing.add(tag)
        else:
            for lemma in lemmas:
                if lemma:
                    self.rejected.add((lower, lemma))
