"""Dataclasses of the ``word_relations`` stage."""

from dataclasses import dataclass, field
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.morphology import canonical_word, clean
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DEFAULT_WORDS_DIR,
)
from polmorfex.pipeline.word_relations.constants import (
    DEFAULT_AMBIGUOUS_MODULUS,
    DEFAULT_ARCHAIC_MODULUS,
    DEFAULT_DERIVATION_MODULUS,
    DEFAULT_DIALECT_MODULUS,
    DEFAULT_IDENTITY_MODULUS,
    DEFAULT_INFLECTION_MODULUS,
    DEFAULT_MULTI_LEMMA_MODULUS,
    DEFAULT_POLIMORF_CONFLICT_MODULUS,
    DEFAULT_PROPER_NAME_MODULUS,
    DEFAULT_RARE_MODULUS,
    DEFAULT_RELATION_MODULUS,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from polmorfex.core.io import TableInfo
    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_tables.data_classes import (
        WrittenRelationTables,
    )
    from polmorfex.pipeline.relations import Relations
    from polmorfex.pipeline.types import WorkerOutput
    from polmorfex.readers import Entry, RichRecord


@dataclass(frozen=True, slots=True)
class WordRelationsOptions:
    """Paths and sampling parameters for the word relations."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    inflection_sample_modulus: int = DEFAULT_INFLECTION_MODULUS
    identity_sample_modulus: int = DEFAULT_IDENTITY_MODULUS
    proper_name_sample_modulus: int = DEFAULT_PROPER_NAME_MODULUS
    archaic_sample_modulus: int = DEFAULT_ARCHAIC_MODULUS
    dialect_sample_modulus: int = DEFAULT_DIALECT_MODULUS
    rare_sample_modulus: int = DEFAULT_RARE_MODULUS
    polimorf_conflict_sample_modulus: int = DEFAULT_POLIMORF_CONFLICT_MODULUS
    multi_lemma_sample_modulus: int = DEFAULT_MULTI_LEMMA_MODULUS
    derivation_sample_modulus: int = DEFAULT_DERIVATION_MODULUS
    ambiguous_sample_modulus: int = DEFAULT_AMBIGUOUS_MODULUS
    relation_sample_modulus: int = DEFAULT_RELATION_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path = DEFAULT_PARSED_SOURCES_DIR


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


@dataclass(frozen=True, slots=True)
class WordRelationsResult:
    """Summary of a completed word-relations build."""

    inflections: TableInfo
    proper_name_inflections: TableInfo
    identity_forms: TableInfo
    derivations: TableInfo
    ambiguous: TableInfo
    linguistic_morphemes: TableInfo
    linguistic_pos: TableInfo
    linguistic_multi_lemma: TableInfo
    deferred_proper_names: TableInfo
    deferred_archaic: TableInfo
    deferred_dialect: TableInfo
    deferred_rare: TableInfo
    deferred_polimorf_conflicts: TableInfo
    summary_path: Path
    removed_by_rule: dict[str, int]
    relations: dict[str, object]
    elapsed_seconds: float
    workers: int

    @classmethod
    def from_run(
        cls,
        written: WrittenRelationTables,
        run: RunSummary,
    ) -> WordRelationsResult:
        """Collect table handles and the run summary into a result."""
        return cls(
            inflections=written.inflections[0],
            proper_name_inflections=written.proper_name_inflections[0],
            identity_forms=written.identity_forms[0],
            derivations=written.derivations[0],
            ambiguous=written.ambiguous[0],
            linguistic_morphemes=written.linguistic_morphemes[0],
            linguistic_pos=written.linguistic_pos[0],
            linguistic_multi_lemma=written.linguistic_multi_lemma[0],
            deferred_proper_names=written.deferred_proper_names[0],
            deferred_archaic=written.deferred_archaic[0],
            deferred_dialect=written.deferred_dialect[0],
            deferred_rare=written.deferred_rare[0],
            deferred_polimorf_conflicts=written.deferred_polimorf_conflicts[0],
            summary_path=run.summary_path,
            removed_by_rule=run.removed_by_rule,
            relations=run.relations,
            elapsed_seconds=run.elapsed_seconds,
            workers=run.workers,
        )


@dataclass(frozen=True, slots=True)
class RunSummary:
    """What a run of the stage reports apart from its tables."""

    summary_path: Path
    removed_by_rule: dict[str, int]
    relations: dict[str, object]
    elapsed_seconds: float
    workers: int

    @classmethod
    def from_run(
        cls,
        summary_path: Path,
        removed_by_rule: dict[str, int],
        relations: Relations,
        elapsed_seconds: float,
        workers: int,
    ) -> RunSummary:
        """Assemble the summary from the results of a stage run."""
        return cls(
            summary_path=summary_path,
            removed_by_rule=removed_by_rule,
            relations=relations.stats,
            elapsed_seconds=elapsed_seconds,
            workers=workers,
        )


@dataclass(frozen=True, slots=True)
class UnifiedWorkerChunk:
    """Outputs produced by one worker in the unified Stage 02 scan."""

    source_id: str
    inflection_spill: Path | None
    morphynet_rows: list[tuple[str, ...]]
    wfn_links: list[Pair]
    affix_entries: list[Entry]
