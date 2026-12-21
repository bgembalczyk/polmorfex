"""Dataclasses of the ``morph_stats`` stage."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.morphology import MORPH_SEPARATOR, ZERO_ENDING
from polmorfex.core.source_flags import SourceFlag, format_short_sources
from polmorfex.pipeline.morph_stats.constants import (
    DEFAULT_EXAMPLE_LIMIT,
    DERIV_ONLY_SOURCES,
    INFL_SOURCES,
    INTERFIX_EXAMPLE_LIMIT,
    ROLE_ORDER,
    TOP_PATTERNS,
)
from polmorfex.pipeline.morph_stats.counters import (
    add_example,
    add_gram_classes,
    add_pos,
    format_counter,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from polmorfex.pipeline.types import CompoundSplit, ExampleKey


@dataclass(slots=True)
class BaseMorphStats:
    """Common usage metrics tracked for every morph role."""

    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[ExampleKey] = field(default_factory=list)
    sources: int = 0

    def record_common(
        self,
        rctx: RecordContext,
        *,
        example_limit: int = DEFAULT_EXAMPLE_LIMIT,
    ) -> None:
        """Accumulate counts, POS, word length, frequency, examples."""
        rec = rctx.rec
        self.total_words += 1
        self.sources |= rctx.example[4]
        self.lemmas.add(rec.base_lemma)
        add_pos(self.word_pos, rec.pos)
        self.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            self.nkjp1m_words += 1
        self.nkjp1m_freq_sum += rec.nkjp1m_freq
        add_example(self.examples, rctx.example, example_limit)

    def usage_columns(self) -> tuple[str, str, str, str]:
        """Format shared trailing usage columns for TSV output."""
        avg_len = f"{self.word_len_sum / self.total_words:.2f}"
        return (
            format_counter(self.word_pos),
            avg_len,
            str(self.nkjp1m_words),
            str(self.nkjp1m_freq_sum),
        )


@dataclass(slots=True)
class CliticStats(BaseMorphStats):
    """Aggregated metadata for an agglutinative clitic morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    gram_classes: Counter[str] = field(default_factory=Counter)

    def record_occurrence(self, rctx: RecordContext) -> None:
        """Accumulate one clitic with the word's stems and endings."""
        rec = rctx.rec
        self.record_common(rctx)
        for piece in rec.pieces:
            if piece.role == "stem":
                self.stems.add(piece.morph)
            elif piece.role == "ending":
                self.endings.add(piece.morph)
        add_gram_classes(self.gram_classes, rec.tags)

    def count_columns(self) -> tuple[str, ...]:
        """Format the clitic counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.stems)),
            str(len(self.endings)),
            format_counter(self.gram_classes),
        )


@dataclass(frozen=True, slots=True)
class DerivPosIndex:
    """Derivational ``source_pos``/``target_pos`` by lemma."""

    source_pos: dict[str, set[str]]
    target_pos: dict[str, set[str]]

    def counts_for(self, lemmas: Iterable[str]) -> tuple[str, str]:
        """Format POS tag counters aggregated over the given lemmas."""
        src: Counter[str] = Counter()
        tgt: Counter[str] = Counter()
        for lemma in lemmas:
            for tag in self.source_pos.get(lemma, ()):
                src[tag] += 1
            for tag in self.target_pos.get(lemma, ()):
                tgt[tag] += 1
        return format_counter(src), format_counter(tgt)


@dataclass(frozen=True, slots=True)
class DerivationalSplits:
    """Active derivational segmentation maps for span construction."""

    prefix: dict[str, str]
    suffix: dict[str, str]
    prefix_suffix: dict[str, str]

    def suffix_cut_for_word(self, word: str) -> tuple[int, str] | None:
        """Return the suffix cut of ``word`` and its suffix, if any."""
        suff_morphs = self.suffix.get(word)
        if suff_morphs is not None:
            stem_part, suffix_part = suff_morphs.split(MORPH_SEPARATOR, 1)
            return len(stem_part), suffix_part
        ps_morphs = self.prefix_suffix.get(word)
        if ps_morphs is not None:
            pref_part, stem_part, suffix_part = ps_morphs.split(
                MORPH_SEPARATOR
            )
            return len(pref_part) + len(stem_part), suffix_part
        return None

    @staticmethod
    def _compound_spans(
        compound: CompoundSplit,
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
                    refined.append(
                        TypedSpan(cut, span.end, "suffix", suffix_part)
                    )
                else:
                    refined.append(span)
            spans = refined
        return tuple(spans)

    def build_lemma_spans(
        self,
        word: str,
        compounds: Mapping[str, CompoundSplit],
    ) -> tuple[TypedSpan, ...]:
        """Build typed character spans for a derived/compound word."""
        if word in compounds:
            return self._compound_spans(
                compounds[word],
                self.suffix_cut_for_word(word),
            )
        ps_morphs = self.prefix_suffix.get(word)
        if ps_morphs is not None:
            pref_part, stem_part, suff_part = ps_morphs.split(MORPH_SEPARATOR)
            p_end = len(pref_part)
            s_start = p_end + len(stem_part)
            return (
                TypedSpan(0, p_end, "prefix", pref_part),
                TypedSpan(p_end, s_start, "stem"),
                TypedSpan(s_start, len(word), "suffix", suff_part),
            )
        pref_morphs = self.prefix.get(word)
        if pref_morphs is not None:
            prefix_part, _ = pref_morphs.split(MORPH_SEPARATOR, 1)
            cut = len(prefix_part)
            return (
                TypedSpan(0, cut, "prefix", prefix_part),
                TypedSpan(cut, len(word), "stem"),
            )
        suff_morphs = self.suffix.get(word)
        if suff_morphs is not None:
            stem_part, suffix_part = suff_morphs.split(MORPH_SEPARATOR, 1)
            cut = len(stem_part)
            return (
                TypedSpan(0, cut, "stem"),
                TypedSpan(cut, len(word), "suffix", suffix_part),
            )
        return (TypedSpan(0, len(word), "stem"),)


@dataclass(slots=True)
class EndingStats(BaseMorphStats):
    """Aggregated metadata for a single inflectional ending morph."""

    citation_words: int = 0
    inflected_words: int = 0
    stems: set[str] = field(default_factory=set)
    prefixed_words: int = 0
    gram_classes: Counter[str] = field(default_factory=Counter)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        stem: str | None,
    ) -> None:
        """Accumulate one ending with citation, stem and classes."""
        rec = rctx.rec
        self.record_common(rctx)
        if rec.is_citation:
            self.citation_words += 1
        else:
            self.inflected_words += 1
        if stem is not None:
            self.stems.add(stem)
        if rec.has_infl_prefix:
            self.prefixed_words += 1
        add_gram_classes(self.gram_classes, rec.tags)

    def count_columns(self) -> tuple[str, ...]:
        """Format the ending counting columns for TSV output."""
        return (
            str(self.total_words),
            str(self.citation_words),
            str(self.inflected_words),
            str(len(self.lemmas)),
            str(len(self.stems)),
            str(self.prefixed_words),
            format_counter(self.gram_classes),
        )


@dataclass(slots=True)
class InterfixStats(BaseMorphStats):
    """Aggregated metadata for a single compound interfix morph."""

    compound_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    left_stems: set[str] = field(default_factory=set)
    right_stems: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        left_morph: str | None,
        right_morph: str | None,
    ) -> None:
        """Accumulate one interfix with its stems and propagation."""
        rec = rctx.rec
        self.record_common(rctx, example_limit=INTERFIX_EXAMPLE_LIMIT)
        self.compound_lemmas.add(rec.base_lemma)
        if rctx.is_infl or rctx.is_adverb:
            self.propagated_words += 1
        if left_morph is not None:
            self.left_stems.add(left_morph)
        if right_morph is not None:
            self.right_stems.add(right_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the interfix counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.compound_lemmas)),
            str(self.propagated_words),
            str(len(self.left_stems)),
            str(len(self.right_stems)),
        )


@dataclass(frozen=True, slots=True)
class MorphPiece:
    """Single typed morph segment in a decomposed word."""

    morph: str
    role: str
    origin: str = ""
    canonical: str = ""


@dataclass(slots=True)
class PrefixStats(BaseMorphStats):
    """Aggregated metadata for a single prefix morph."""

    kinds: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    infl_words: int = 0
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    next_morphs: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        origin: str,
        next_morph: str | None,
    ) -> None:
        """Accumulate one prefix occurrence with kind and adjacency."""
        rec = rctx.rec
        self.record_common(rctx)
        if origin == "inflectional":
            self.kinds.add("inflectional")
            self.infl_words += 1
        else:
            self.kinds.add("derivational")
            self.deriv_lemmas.add(rec.base_lemma)
            if origin == "propagated":
                self.propagated_words += 1
        if rctx.is_adverb:
            self.adverb_words += 1
        if rctx.is_compound:
            self.compound_words += 1
        if next_morph is not None:
            self.next_morphs.add(next_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the prefix counting columns for TSV output."""
        kind = (
            "both"
            if self.kinds == {"derivational", "inflectional"}
            else ",".join(sorted(self.kinds))
        )
        return (
            kind,
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.deriv_lemmas)),
            str(self.infl_words),
            str(self.propagated_words),
            str(self.adverb_words),
            str(self.compound_words),
            str(len(self.next_morphs)),
        )


@dataclass(frozen=True, slots=True)
class RecordContext:
    """Flags and example of the word record being counted."""

    rec: WordRecord
    example: ExampleKey
    in_nkjp: bool
    is_compound: bool
    is_adverb: bool
    is_infl: bool
    is_deriv_only: bool
    is_uninflected: bool
    word_prefixes: list[str]
    word_suffixes: list[str]
    word_endings: list[str]

    @classmethod
    def from_record(
        cls,
        rec: WordRecord,
        public_sources: int,
        *,
        morphs: str | None = None,
        shown_mask: int | None = None,
    ) -> RecordContext:
        """Build the counting context from one word record."""
        in_nkjp = bool(rec.source_mask & SourceFlag.NKJP1M)
        word_prefixes: list[str] = []
        word_suffixes: list[str] = []
        word_endings: list[str] = []
        for piece in rec.pieces:
            if piece.role == "prefix":
                word_prefixes.append(intern(piece.morph))
            elif piece.role == "suffix":
                word_suffixes.append(intern(piece.morph))
            elif piece.role == "ending":
                word_endings.append(intern(piece.morph))
        if rec.zero_ending:
            word_endings.append(ZERO_ENDING)
        return cls(
            rec=rec,
            example=(
                0 if in_nkjp else 1,
                -rec.nkjp1m_freq,
                len(rec.word),
                rec.morphs_str() if morphs is None else morphs,
                rec.shown_mask(public_sources)
                if shown_mask is None
                else shown_mask,
            ),
            in_nkjp=in_nkjp,
            is_compound="compound" in rec.analysis_source,
            is_adverb="adverb" in rec.analysis_source,
            is_infl=rec.analysis_source in INFL_SOURCES,
            is_deriv_only=rec.analysis_source in DERIV_ONLY_SOURCES,
            is_uninflected=rec.analysis_source == "03d_uninflected",
            word_prefixes=word_prefixes,
            word_suffixes=word_suffixes,
            word_endings=word_endings,
        )


@dataclass(slots=True)
class SeparatorStats(BaseMorphStats):
    """Aggregated metadata for an orthographic separator morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        prev_morph: str | None,
        next_morph: str | None,
    ) -> None:
        """Accumulate one separator with adjacent stem and ending."""
        self.record_common(rctx)
        if prev_morph is not None:
            self.stems.add(prev_morph)
        if next_morph is not None:
            self.endings.add(next_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the separator counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.stems)),
            str(len(self.endings)),
        )


@dataclass(slots=True)
class StemStats(BaseMorphStats):
    """Aggregated metadata for a single stem morph."""

    infl_words: int = 0
    deriv_only_words: int = 0
    compound_left_words: int = 0
    compound_right_words: int = 0
    adverb_words: int = 0
    uninflected_words: int = 0
    prefixes: set[str] = field(default_factory=set)
    suffixes: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        prev_role: str | None,
        next_role: str | None,
    ) -> None:
        """Accumulate one stem with role counts and affix sets."""
        self.record_common(rctx)
        if rctx.is_infl:
            self.infl_words += 1
        elif rctx.is_deriv_only:
            self.deriv_only_words += 1
        elif rctx.is_adverb:
            self.adverb_words += 1
        elif rctx.is_uninflected:
            self.uninflected_words += 1
        if next_role == "interfix":
            self.compound_left_words += 1
        if prev_role == "interfix":
            self.compound_right_words += 1
        self.prefixes.update(rctx.word_prefixes)
        self.suffixes.update(rctx.word_suffixes)
        self.endings.update(rctx.word_endings)

    def count_columns(self) -> tuple[str, ...]:
        """Format the stem counting columns for TSV output."""
        return (
            str(self.total_words),
            str(len(self.lemmas)),
            str(self.infl_words),
            str(self.deriv_only_words),
            str(self.compound_left_words),
            str(self.compound_right_words),
            str(self.adverb_words),
            str(self.uninflected_words),
            str(len(self.prefixes)),
            str(len(self.suffixes)),
            str(len(self.endings)),
        )


@dataclass(slots=True)
class SuffixStats(BaseMorphStats):
    """Aggregated metadata for a single surface suffix morph."""

    kinds: set[str] = field(default_factory=set)
    canonical_forms: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    prev_morphs: set[str] = field(default_factory=set)

    def record_occurrence(
        self,
        rctx: RecordContext,
        *,
        origin: str,
        canonical: str,
        prev_morph: str | None,
    ) -> None:
        """Accumulate one suffix occurrence with kind and adjacency."""
        rec = rctx.rec
        self.record_common(rctx)
        if origin == "adverbial":
            self.kinds.add("adverbial")
            self.adverb_words += 1
        elif origin == "derivational_clipped":
            self.kinds.add("derivational_clipped")
            self.deriv_lemmas.add(rec.base_lemma)
            if rctx.is_adverb:
                self.adverb_words += 1
            else:
                self.propagated_words += 1
        else:
            self.kinds.add("derivational")
            self.deriv_lemmas.add(rec.base_lemma)
            if origin == "propagated":
                self.propagated_words += 1
            if rctx.is_adverb:
                self.adverb_words += 1
        if canonical:
            self.canonical_forms.add(intern(canonical))
        if rctx.is_compound:
            self.compound_words += 1
        if prev_morph is not None:
            self.prev_morphs.add(prev_morph)

    def count_columns(self) -> tuple[str, ...]:
        """Format the suffix counting columns for TSV output."""
        canon = (
            ",".join(sorted(self.canonical_forms))
            if self.canonical_forms
            else EMPTY_CELL
        )
        return (
            ",".join(sorted(self.kinds)),
            canon,
            str(self.total_words),
            str(len(self.lemmas)),
            str(len(self.deriv_lemmas)),
            str(self.propagated_words),
            str(self.adverb_words),
            str(self.compound_words),
            str(len(self.prev_morphs)),
        )


@dataclass(frozen=True, slots=True)
class TypedSpan:
    """Character span inside a base lemma with its morph role."""

    start: int
    end: int
    role: str
    canonical: str = ""

    def clip_to(self, text: str, *, propagated: bool) -> MorphPiece | None:
        """Clip this span to ``text``, building its single morph piece.

        Returns ``None`` if the span starts past the end of ``text``.
        Keeps the canonical form of suffix and prefix pieces and the
        character boundaries of the cut.
        """
        limit = len(text)
        if self.start >= limit:
            return None
        end = min(self.end, limit)
        surface = text[self.start : end]
        if self.role == "suffix":
            is_clipped = end < self.end
            origin = (
                "derivational_clipped"
                if is_clipped
                else ("propagated" if propagated else "derivational")
            )
            return MorphPiece(
                morph=surface,
                role="suffix",
                origin=origin,
                canonical=self.canonical or surface,
            )
        if self.role == "prefix":
            origin = "propagated" if propagated else "derivational"
            return MorphPiece(
                morph=surface,
                role="prefix",
                origin=origin,
                canonical=self.canonical or surface,
            )
        return MorphPiece(morph=surface, role=self.role)


@dataclass(frozen=True, slots=True)
class WordRecord:
    """Complete decomposed word record streamed into morph tables."""

    word: str
    base_lemma: str
    pieces: tuple[MorphPiece, ...]
    analysis_source: str
    is_citation: bool
    pos: str
    source_mask: int
    nkjp1m_freq: int = 0
    tags: str = ""
    zero_ending: bool = False
    has_infl_prefix: bool = False
    # Sources of each fact the analysis rests on (a cut of the lemma,
    # the inflection); a sample may show the row only if all are public.
    facts: tuple[int, ...] = ()

    def shown_mask(self, public: int) -> int:
        """Return the sources a public sample may name for this row."""
        if all(fact & public for fact in self.facts):
            return self.source_mask
        return 0

    def morphs_str(self) -> str:
        """Render surface morphs joined by ``+``."""
        return MORPH_SEPARATOR.join(piece.morph for piece in self.pieces)

    def types_str(self) -> str:
        """Render aligned morph roles joined by ``+``."""
        return MORPH_SEPARATOR.join(piece.role for piece in self.pieces)

    def as_tsv_tuple(
        self,
        *,
        morphs: str | None = None,
        types: str | None = None,
    ) -> tuple[str, ...]:
        """Serialize record into a ``word_morphs.tsv`` row."""
        return (
            self.word,
            self.base_lemma,
            self.morphs_str() if morphs is None else morphs,
            self.types_str() if types is None else types,
            str(len(self.pieces)),
            self.analysis_source,
            "1" if self.is_citation else "0",
            self.pos or EMPTY_CELL,
            format_short_sources(self.source_mask),
            str(self.nkjp1m_freq),
            self.tags or EMPTY_CELL,
        )

    def ending_stem(self, idx: int) -> str | None:
        """Return the morph before the ending at ``idx``, if any."""
        if idx <= 0:
            return None
        prev = idx - 1
        if prev > 0 and self.pieces[prev].role == "separator":
            prev -= 1
        return self.pieces[prev].morph


@dataclass(slots=True)
class RoleStats:
    """The stats of every morph, kept apart by the role it plays."""

    prefixes: defaultdict[str, PrefixStats] = field(
        default_factory=lambda: defaultdict(PrefixStats)
    )
    suffixes: defaultdict[str, SuffixStats] = field(
        default_factory=lambda: defaultdict(SuffixStats)
    )
    interfixes: defaultdict[str, InterfixStats] = field(
        default_factory=lambda: defaultdict(InterfixStats)
    )
    separators: defaultdict[str, SeparatorStats] = field(
        default_factory=lambda: defaultdict(SeparatorStats)
    )
    clitics: defaultdict[str, CliticStats] = field(
        default_factory=lambda: defaultdict(CliticStats)
    )
    endings: defaultdict[str, EndingStats] = field(
        default_factory=lambda: defaultdict(EndingStats)
    )
    stems: defaultdict[str, StemStats] = field(
        default_factory=lambda: defaultdict(StemStats)
    )

    def role_sets(self) -> dict[str, set[str]]:
        """List the morphs of each role that can share a surface."""
        return {
            "prefix": set(self.prefixes),
            "stem": set(self.stems),
            "interfix": set(self.interfixes),
            "suffix": set(self.suffixes),
            "ending": {m for m in self.endings if m != ZERO_ENDING},
            "clitic": set(self.clitics),
        }

    def by_role(self) -> dict[str, Mapping[str, BaseMorphStats]]:
        """Return the stats of the roles counted in ``morph_roles``."""
        return {
            "prefix": self.prefixes,
            "stem": self.stems,
            "interfix": self.interfixes,
            "suffix": self.suffixes,
            "ending": self.endings,
            "clitic": self.clitics,
        }

    def inventory_summary(
        self,
        role_sets: dict[str, set[str]],
        base_lemmas: set[str],
    ) -> dict[str, object]:
        """Summarize the counted stats for the inventory section.

        ``role_sets`` comes from :meth:`role_sets` and ``base_lemmas``
        is the set of base lemmas the inventory checks against.
        """
        prefix_kinds = Counter(
            "both"
            if st.kinds == {"derivational", "inflectional"}
            else ",".join(sorted(st.kinds))
            for st in self.prefixes.values()
        )
        suffix_kinds = Counter(
            ",".join(sorted(st.kinds)) for st in self.suffixes.values()
        )
        all_morphs: set[str] = set()
        for morphs in role_sets.values():
            all_morphs.update(morphs)
        role_counts = Counter(
            sum(1 for role in ROLE_ORDER if morph in role_sets[role])
            for morph in all_morphs
        )
        multi_role = {
            str(count): total
            for count, total in sorted(role_counts.items())
            if count > 1
        }
        return {
            "prefixes": {
                "total": len(self.prefixes),
                "by_kind": dict(sorted(prefix_kinds.items())),
            },
            "suffixes": {
                "total": len(self.suffixes),
                "by_kind": dict(sorted(suffix_kinds.items())),
            },
            "interfixes": {
                "total": len(self.interfixes),
                "morphs": sorted(self.interfixes),
            },
            "separators": {
                "total": len(self.separators),
                "morphs": sorted(self.separators),
            },
            "clitics": {
                "total": len(self.clitics),
                "morphs": sorted(self.clitics),
            },
            "endings": {
                "total": len(self.endings),
                "includes_zero_ending": ZERO_ENDING in self.endings,
            },
            "stems": {
                "total": len(self.stems),
                "stems_that_are_base_lemmas": sum(
                    1 for morph in self.stems if morph in base_lemmas
                ),
            },
            "multi_role_morphs": {
                "total": sum(multi_role.values()),
                "by_role_count": multi_role,
            },
        }


@dataclass(slots=True)
class CoverageCounters:
    """Count the word records seen, by source, length and pattern."""

    total_rows: int = 0
    citation_rows: int = 0
    nkjp1m_rows: int = 0
    nkjp1m_freq_total: int = 0
    unique_words: int = 0
    dual_analysis_words: int = 0
    by_analysis_source: Counter[str] = field(default_factory=Counter)
    by_morph_count: Counter[int] = field(default_factory=Counter)
    by_morph_pattern: Counter[str] = field(default_factory=Counter)
    last_word: str = ""
    last_word_counted_dual: bool = False

    def update(
        self,
        rec: WordRecord,
        *,
        in_nkjp: bool,
        types: str | None = None,
    ) -> None:
        """Count one record; words come in sorted order."""
        self.total_rows += 1
        if rec.word != self.last_word:
            self.unique_words += 1
            self.last_word = rec.word
            self.last_word_counted_dual = False
        elif not self.last_word_counted_dual:
            self.dual_analysis_words += 1
            self.last_word_counted_dual = True
        if rec.is_citation:
            self.citation_rows += 1
        if in_nkjp:
            self.nkjp1m_rows += 1
        self.nkjp1m_freq_total += rec.nkjp1m_freq
        self.by_analysis_source[rec.analysis_source] += 1
        self.by_morph_count[len(rec.pieces)] += 1
        self.by_morph_pattern[rec.types_str() if types is None else types] += 1

    def summary(self, base_lemmas: int) -> dict[str, object]:
        """Return word coverage and pattern stats for SUMMARY.yaml."""
        top_patterns = dict(self.by_morph_pattern.most_common(TOP_PATTERNS))
        return {
            "base_lemmas": base_lemmas,
            "supported_word_rows": self.total_rows,
            "supported_unique_words": self.unique_words,
            "dual_analysis_words": self.dual_analysis_words,
            "citation_rows": self.citation_rows,
            "nkjp1m_rows": self.nkjp1m_rows,
            "nkjp1m_freq_total": self.nkjp1m_freq_total,
            "by_analysis_source": dict(
                sorted(self.by_analysis_source.items())
            ),
            "by_morph_count": {
                str(count): total
                for count, total in sorted(self.by_morph_count.items())
            },
            "top_morph_patterns": top_patterns,
        }


@dataclass(frozen=True, slots=True)
class WrittenMorphTables:
    """What writing the morph tables left for the stage summary."""

    tables: dict[str, dict[str, object]]
    inventory: dict[str, object]
    multi_role_morphs: int
