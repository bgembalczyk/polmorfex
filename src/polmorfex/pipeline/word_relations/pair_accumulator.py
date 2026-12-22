"""The per-worker pair accumulator of the ``word_relations`` stage."""

from dataclasses import dataclass, field
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.morphology import canonical_word, clean

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.types import WorkerOutput
    from polmorfex.readers import RichRecord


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
        lower = canonical_word(raw_form)
        if not lower:
            return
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

    @classmethod
    def collect(
        cls,
        reader: Callable[[], Iterator[RichRecord]],
        allowed: frozenset[str],
        *,
        count_freq: bool = False,
    ) -> PairAccumulator:
        """Collect inflection pairs from ``reader``."""
        acc = cls(count_freq=count_freq)
        for form, raw_lemmas, meta, raw_tag in reader():
            # A lemma that is not a word makes the pair unallowed, and
            # the report of rejections still names it.
            named = [lemma for lemma in raw_lemmas if lemma.strip()]
            keys = [canonical_word(lemma) for lemma in named]
            pairs = zip(keys, named, strict=True)
            lemmas = [key or clean(lemma).lower() for key, lemma in pairs]
            lemma_allowed = bool(keys) and all(key in allowed for key in keys)
            acc.record(
                form,
                lemmas,
                (meta, raw_tag),
                lemma_allowed=lemma_allowed,
            )
        return acc

    def worker_output(self, source: SourceFlag) -> WorkerOutput:
        """Pack accumulated pairs and interned tags for ``source``."""
        packed_tags = {
            pair: intern("|".join(sorted(tag_set)))
            for pair, tag_set in self.tags.items()
        }
        return source, self.kept, self.freq, packed_tags, self.rejected
