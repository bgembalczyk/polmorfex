"""Morph typing, statistics, and table writers for Stage 04."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from sys import intern
from typing import TYPE_CHECKING

from polmorfex.sources import compute_sha256
from polmorfex.stages.sampling import in_canary_sample
from polmorfex.stages.stage02_tables import write_tsv

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

SEPARATOR = "+"
ZERO_ENDING = "0"
EMPTY_CELL = "-"

BIT_METAMORPHOSIS = 1
BIT_MORPHYNET = 2
BIT_NKJP1M = 4
BIT_POLIMORF = 8
BIT_SGJP = 16

_SOURCE_BITS: tuple[tuple[int, str], ...] = (
    (BIT_METAMORPHOSIS, "metamorphosis"),
    (BIT_MORPHYNET, "morphynet"),
    (BIT_NKJP1M, "nkjp1m"),
    (BIT_POLIMORF, "polimorf"),
    (BIT_SGJP, "sgjp"),
)
_SOURCE_NAME_TO_BIT: dict[str, int] = {name: bit for bit, name in _SOURCE_BITS}
_SOURCE_NAME_TO_BIT["unisegments_metamorphosis"] = BIT_METAMORPHOSIS
_MASK_TO_STR: tuple[str, ...] = tuple(
    ",".join(name for bit, name in _SOURCE_BITS if mask & bit) or EMPTY_CELL
    for mask in range(1 << len(_SOURCE_BITS))
)

_DEFAULT_EXAMPLE_LIMIT = 5
_INTERFIX_EXAMPLE_LIMIT = 10
_MIN_MULTI_ROLES = 2
_ROLE_ORDER = ("prefix", "stem", "interfix", "suffix", "ending", "clitic")
_TOP_PATTERNS = 20

PREFIX_COLUMNS = [
    "morph",
    "kind",
    "total_words",
    "unique_lemmas",
    "deriv_lemmas",
    "infl_words",
    "propagated_words",
    "adverb_words",
    "compound_words",
    "unique_next_morphs",
    "deriv_source_pos",
    "deriv_target_pos",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_stage01_lemma",
    "other_roles",
    "examples",
]
SUFFIX_COLUMNS = [
    "morph",
    "kind",
    "canonical_forms",
    "total_words",
    "unique_lemmas",
    "deriv_lemmas",
    "propagated_words",
    "adverb_words",
    "compound_words",
    "unique_prev_morphs",
    "deriv_source_pos",
    "deriv_target_pos",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_stage01_lemma",
    "other_roles",
    "examples",
]
INTERFIX_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "compound_lemmas",
    "propagated_words",
    "unique_left_stems",
    "unique_right_stems",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_stage01_lemma",
    "other_roles",
    "examples",
]
ENDING_COLUMNS = [
    "morph",
    "total_words",
    "citation_words",
    "inflected_words",
    "unique_lemmas",
    "unique_stems",
    "prefixed_words",
    "gram_classes",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_stage01_lemma",
    "other_roles",
    "examples",
]
CLITIC_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "unique_stems",
    "unique_endings",
    "gram_classes",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_stage01_lemma",
    "other_roles",
    "examples",
]
SEPARATOR_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "unique_stems",
    "unique_endings",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "examples",
]
STEM_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "infl_words",
    "deriv_only_words",
    "compound_left_words",
    "compound_right_words",
    "adverb_words",
    "uninflected_words",
    "unique_prefixes",
    "unique_suffixes",
    "unique_endings",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_stage01_lemma",
    "other_roles",
    "examples",
]
MORPH_ROLES_COLUMNS = [
    "morph",
    "role_count",
    "roles",
    "total_words",
    "prefix_words",
    "stem_words",
    "interfix_words",
    "suffix_words",
    "ending_words",
    "clitic_words",
    "is_stage01_lemma",
]


@dataclass(frozen=True, slots=True)
class TypedSpan:
    """Character span inside a 03a/03b lemma with its morph role."""

    start: int
    end: int
    role: str
    canonical: str = ""


@dataclass(frozen=True, slots=True)
class MorphPiece:
    """Single typed morph segment in a decomposed word."""

    morph: str
    role: str
    origin: str = ""
    canonical: str = ""


@dataclass(frozen=True, slots=True)
class WordRecord:
    """Complete decomposed word record streamed into Stage 04 tables."""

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

    def morphs_str(self) -> str:
        """Render surface morphs joined by ``+``."""
        return SEPARATOR.join(piece.morph for piece in self.pieces)

    def types_str(self) -> str:
        """Render aligned morph roles joined by ``+``."""
        return SEPARATOR.join(piece.role for piece in self.pieces)

    def as_tsv_tuple(self) -> tuple[str, ...]:
        """Serialize record into a ``word_morphs.tsv`` row."""
        return (
            self.word,
            self.base_lemma,
            self.morphs_str(),
            self.types_str(),
            str(len(self.pieces)),
            self.analysis_source,
            "1" if self.is_citation else "0",
            self.pos or EMPTY_CELL,
            format_source_mask(self.source_mask),
            str(self.nkjp1m_freq),
            self.tags or EMPTY_CELL,
        )


def source_mask_from_flags(
    *,
    metamorphosis: str = "0",
    morphynet: str = "0",
    nkjp1m: str = "0",
    polimorf: str = "0",
    sgjp: str = "0",
) -> int:
    """Pack Stage 01/02 ``0``/``1`` source flags into a bitmask."""
    mask = 0
    if metamorphosis == "1":
        mask |= BIT_METAMORPHOSIS
    if morphynet == "1":
        mask |= BIT_MORPHYNET
    if nkjp1m == "1":
        mask |= BIT_NKJP1M
    if polimorf == "1":
        mask |= BIT_POLIMORF
    if sgjp == "1":
        mask |= BIT_SGJP
    return mask


def source_mask_from_csv(sources: str) -> int:
    """Pack a comma-separated source string into a bitmask."""
    mask = 0
    for token in sources.split(","):
        bit = _SOURCE_NAME_TO_BIT.get(token.strip())
        if bit is not None:
            mask |= bit
    return mask


def format_source_mask(mask: int) -> str:
    """Decode a 5-bit source mask to sorted comma-separated names."""
    return _MASK_TO_STR[mask]


@dataclass(frozen=True, slots=True)
class Stage03aSplits:
    """Active Stage 03a segmentation maps for span construction."""

    prefix: dict[str, str]
    suffix: dict[str, str]
    prefix_suffix: dict[str, str]


def build_lemma_spans(
    word: str,
    splits_03a: Stage03aSplits,
    compounds_03b: dict[str, tuple[str, str, str]],
) -> tuple[TypedSpan, ...]:
    """Build character-level typed spans for a Stage 03a/03b word."""
    if word in compounds_03b:
        return _compound_spans(
            compounds_03b[word],
            _suffix_cut_for_word(word, splits_03a),
        )
    ps_morphs = splits_03a.prefix_suffix.get(word)
    if ps_morphs is not None:
        pref_part, stem_part, suff_part = ps_morphs.split(SEPARATOR)
        p_end = len(pref_part)
        s_start = p_end + len(stem_part)
        return (
            TypedSpan(0, p_end, "prefix", pref_part),
            TypedSpan(p_end, s_start, "stem"),
            TypedSpan(s_start, len(word), "suffix", suff_part),
        )
    pref_morphs = splits_03a.prefix.get(word)
    if pref_morphs is not None:
        prefix_part, _ = pref_morphs.split(SEPARATOR, 1)
        cut = len(prefix_part)
        return (
            TypedSpan(0, cut, "prefix", prefix_part),
            TypedSpan(cut, len(word), "stem"),
        )
    suff_morphs = splits_03a.suffix.get(word)
    if suff_morphs is not None:
        stem_part, suffix_part = suff_morphs.split(SEPARATOR, 1)
        cut = len(stem_part)
        return (
            TypedSpan(0, cut, "stem"),
            TypedSpan(cut, len(word), "suffix", suffix_part),
        )
    return (TypedSpan(0, len(word), "stem"),)


def _suffix_cut_for_word(
    word: str,
    splits_03a: Stage03aSplits,
) -> tuple[int, str] | None:
    suff_morphs = splits_03a.suffix.get(word)
    if suff_morphs is not None:
        stem_part, suffix_part = suff_morphs.split(SEPARATOR, 1)
        return len(stem_part), suffix_part
    ps_morphs = splits_03a.prefix_suffix.get(word)
    if ps_morphs is not None:
        pref_part, stem_part, suffix_part = ps_morphs.split(SEPARATOR)
        return len(pref_part) + len(stem_part), suffix_part
    return None


def _compound_spans(
    compound: tuple[str, str, str],
    suffix_cut: tuple[int, str] | None,
) -> tuple[TypedSpan, ...]:
    before, chain, after = compound
    spans: list[TypedSpan] = []
    pos = 0
    if before:
        spans.append(TypedSpan(pos, pos + len(before), "prefix", before))
        pos += len(before)
    for idx, part in enumerate(chain.split(SEPARATOR)):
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


type _ExampleKey = tuple[int, int, int, str]


def _add_example(
    examples: list[_ExampleKey],
    candidate: _ExampleKey,
    limit: int,
) -> None:
    if any(item[3] == candidate[3] for item in examples):
        return
    if len(examples) < limit:
        examples.append(candidate)
        examples.sort()
        return
    if candidate < examples[-1]:
        examples[-1] = candidate
        examples.sort()


def _format_counter(counts: Counter[str]) -> str:
    if not counts:
        return EMPTY_CELL
    items = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return ",".join(f"{key}:{count}" for key, count in items)


def _format_examples(examples: list[_ExampleKey]) -> str:
    if not examples:
        return EMPTY_CELL
    return ",".join(item[3] for item in examples)


def _add_pos(counter: Counter[str], pos: str) -> None:
    if not pos or pos == EMPTY_CELL:
        return
    for tag in pos.split(","):
        if tag:
            counter[intern(tag)] += 1


def _add_gram_classes(counter: Counter[str], tags: str) -> None:
    if not tags or tags == EMPTY_CELL:
        return
    seen: set[str] = set()
    for tag in tags.split("|"):
        head = tag.split(":", 1)[0]
        if head and head not in seen:
            seen.add(head)
            counter[intern(head)] += 1


def _other_roles(
    morph: str,
    own_role: str,
    role_sets: dict[str, set[str]],
) -> str:
    others = [
        role
        for role in _ROLE_ORDER
        if role != own_role and morph in role_sets[role]
    ]
    return ",".join(others) if others else EMPTY_CELL


@dataclass(slots=True)
class PrefixStats:
    """Aggregated metadata for a single prefix morph."""

    kinds: set[str] = field(default_factory=set)
    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    infl_words: int = 0
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    next_morphs: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(slots=True)
class SuffixStats:
    """Aggregated metadata for a single surface suffix morph."""

    kinds: set[str] = field(default_factory=set)
    canonical_forms: set[str] = field(default_factory=set)
    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    prev_morphs: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(slots=True)
class InterfixStats:
    """Aggregated metadata for a single compound interfix morph."""

    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    compound_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    left_stems: set[str] = field(default_factory=set)
    right_stems: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(slots=True)
class EndingStats:
    """Aggregated metadata for a single inflectional ending morph."""

    total_words: int = 0
    citation_words: int = 0
    inflected_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    stems: set[str] = field(default_factory=set)
    prefixed_words: int = 0
    gram_classes: Counter[str] = field(default_factory=Counter)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(slots=True)
class CliticStats:
    """Aggregated metadata for an agglutinative clitic morph."""

    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    gram_classes: Counter[str] = field(default_factory=Counter)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(slots=True)
class SeparatorStats:
    """Aggregated metadata for an orthographic separator morph."""

    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(slots=True)
class StemStats:
    """Aggregated metadata for a single stem morph."""

    total_words: int = 0
    lemmas: set[str] = field(default_factory=set)
    infl_words: int = 0
    deriv_only_words: int = 0
    compound_left_words: int = 0
    compound_right_words: int = 0
    adverb_words: int = 0
    uninflected_words: int = 0
    prefixes: set[str] = field(default_factory=set)
    suffixes: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    word_pos: Counter[str] = field(default_factory=Counter)
    word_len_sum: int = 0
    nkjp1m_words: int = 0
    nkjp1m_freq_sum: int = 0
    examples: list[_ExampleKey] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class DerivPosIndex:
    """Stage 02 derivational ``source_pos``/``target_pos`` by lemma."""

    source_pos: dict[str, set[str]]
    target_pos: dict[str, set[str]]


@dataclass(frozen=True, slots=True)
class _RecordContext:
    rec: WordRecord
    example: _ExampleKey
    in_nkjp: bool
    is_compound: bool
    is_adverb: bool
    is_infl: bool
    is_deriv_only: bool
    is_uninflected: bool
    word_prefixes: list[str]
    word_suffixes: list[str]
    word_endings: list[str]


_INFL_SOURCES = frozenset(
    {
        "03c_inflection",
        "03c_proper_inflection",
        "03c_propagated_prefix",
        "03c_propagated_suffix",
        "03c_propagated_prefix_suffix",
        "03c_propagated_compound",
    }
)
_DERIV_ONLY_SOURCES = frozenset(
    {
        "03b_compound",
        "03a_prefix",
        "03a_suffix",
        "03a_prefix_suffix",
        "03a_no_cut",
    }
)


class MorphCollector:
    """Accumulate per-morph stats and write Stage 04 morph tables."""

    def __init__(
        self,
        stage01_lemmas: set[str],
        deriv_pos: DerivPosIndex,
    ) -> None:
        """Initialize empty morph stat accumulators."""
        self.stage01_lemmas = stage01_lemmas
        self.deriv_pos = deriv_pos
        self.prefixes: defaultdict[str, PrefixStats] = defaultdict(PrefixStats)
        self.suffixes: defaultdict[str, SuffixStats] = defaultdict(SuffixStats)
        self.interfixes: defaultdict[str, InterfixStats] = defaultdict(
            InterfixStats
        )
        self.separators: defaultdict[str, SeparatorStats] = defaultdict(
            SeparatorStats
        )
        self.clitics: defaultdict[str, CliticStats] = defaultdict(CliticStats)
        self.endings: defaultdict[str, EndingStats] = defaultdict(EndingStats)
        self.stems: defaultdict[str, StemStats] = defaultdict(StemStats)
        self.by_analysis_source: Counter[str] = Counter()
        self.by_morph_count: Counter[int] = Counter()
        self.by_morph_pattern: Counter[str] = Counter()
        self.total_rows = 0
        self.citation_rows = 0
        self.nkjp1m_rows = 0
        self.nkjp1m_freq_total = 0
        self.unique_words = 0
        self.dual_analysis_words = 0
        self.multi_role_morphs = 0
        self._last_word = ""
        self._last_word_counted_dual = False

    def _build_record_context(self, rec: WordRecord) -> _RecordContext:
        in_nkjp = bool(rec.source_mask & BIT_NKJP1M)
        word_prefixes = [
            intern(p.morph) for p in rec.pieces if p.role == "prefix"
        ]
        word_suffixes = [
            intern(p.morph) for p in rec.pieces if p.role == "suffix"
        ]
        word_endings = [
            intern(p.morph) for p in rec.pieces if p.role == "ending"
        ]
        if rec.zero_ending:
            word_endings.append(ZERO_ENDING)
        return _RecordContext(
            rec=rec,
            example=(
                0 if in_nkjp else 1,
                -rec.nkjp1m_freq,
                len(rec.word),
                rec.morphs_str(),
            ),
            in_nkjp=in_nkjp,
            is_compound="compound" in rec.analysis_source,
            is_adverb="adverb" in rec.analysis_source,
            is_infl=rec.analysis_source in _INFL_SOURCES,
            is_deriv_only=rec.analysis_source in _DERIV_ONLY_SOURCES,
            is_uninflected=rec.analysis_source == "03c_uninflected",
            word_prefixes=word_prefixes,
            word_suffixes=word_suffixes,
            word_endings=word_endings,
        )

    def _update_word_counters(self, rec: WordRecord, *, in_nkjp: bool) -> None:
        self.total_rows += 1
        if rec.word != self._last_word:
            self.unique_words += 1
            self._last_word = rec.word
            self._last_word_counted_dual = False
        elif not self._last_word_counted_dual:
            self.dual_analysis_words += 1
            self._last_word_counted_dual = True
        if rec.is_citation:
            self.citation_rows += 1
        if in_nkjp:
            self.nkjp1m_rows += 1
        self.nkjp1m_freq_total += rec.nkjp1m_freq
        self.by_analysis_source[rec.analysis_source] += 1
        self.by_morph_count[len(rec.pieces)] += 1
        self.by_morph_pattern[rec.types_str()] += 1

    def record(self, rec: WordRecord) -> None:
        """Update global and per-morph stats from one ``WordRecord``."""
        rctx = self._build_record_context(rec)
        self._update_word_counters(rec, in_nkjp=rctx.in_nkjp)
        if rec.zero_ending:
            self._record_zero_ending(rctx)
        for idx, piece in enumerate(rec.pieces):
            if piece.role == "prefix":
                self._record_prefix(idx, piece, rctx)
            elif piece.role == "suffix":
                self._record_suffix(idx, piece, rctx)
            elif piece.role == "interfix":
                self._record_interfix(idx, piece, rctx)
            elif piece.role == "separator":
                self._record_separator(idx, piece, rctx)
            elif piece.role == "clitic":
                self._record_clitic(piece, rctx)
            elif piece.role == "ending":
                self._record_ending(idx, piece, rctx)
            else:
                self._record_stem(idx, piece, rctx)

    def _record_prefix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.prefixes[intern(piece.morph)]
        st.total_words += 1
        st.lemmas.add(rec.base_lemma)
        if piece.origin == "inflectional":
            st.kinds.add("inflectional")
            st.infl_words += 1
        else:
            st.kinds.add("derivational")
            st.deriv_lemmas.add(rec.base_lemma)
            if piece.origin == "propagated":
                st.propagated_words += 1
        if rctx.is_adverb:
            st.adverb_words += 1
        if rctx.is_compound:
            st.compound_words += 1
        if idx + 1 < len(rec.pieces):
            st.next_morphs.add(rec.pieces[idx + 1].morph)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _record_suffix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.suffixes[intern(piece.morph)]
        st.total_words += 1
        st.lemmas.add(rec.base_lemma)
        if piece.origin == "adverbial":
            st.kinds.add("adverbial")
            st.adverb_words += 1
        elif piece.origin == "derivational_clipped":
            st.kinds.add("derivational_clipped")
            st.deriv_lemmas.add(rec.base_lemma)
            if rctx.is_adverb:
                st.adverb_words += 1
            else:
                st.propagated_words += 1
        else:
            st.kinds.add("derivational")
            st.deriv_lemmas.add(rec.base_lemma)
            if piece.origin == "propagated":
                st.propagated_words += 1
            if rctx.is_adverb:
                st.adverb_words += 1
        if piece.canonical:
            st.canonical_forms.add(intern(piece.canonical))
        if rctx.is_compound:
            st.compound_words += 1
        if idx > 0:
            st.prev_morphs.add(rec.pieces[idx - 1].morph)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _record_interfix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.interfixes[intern(piece.morph)]
        st.total_words += 1
        st.lemmas.add(rec.base_lemma)
        st.compound_lemmas.add(rec.base_lemma)
        if rctx.is_infl or rctx.is_adverb:
            st.propagated_words += 1
        if idx > 0:
            st.left_stems.add(rec.pieces[idx - 1].morph)
        if idx + 1 < len(rec.pieces):
            st.right_stems.add(rec.pieces[idx + 1].morph)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _INTERFIX_EXAMPLE_LIMIT)

    def _record_separator(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.separators[intern(piece.morph)]
        st.total_words += 1
        st.lemmas.add(rec.base_lemma)
        if idx > 0:
            st.stems.add(rec.pieces[idx - 1].morph)
        if idx + 1 < len(rec.pieces):
            st.endings.add(rec.pieces[idx + 1].morph)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _record_clitic(
        self,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.clitics[intern(piece.morph)]
        st.total_words += 1
        st.lemmas.add(rec.base_lemma)
        for p in rec.pieces:
            if p.role == "stem":
                st.stems.add(p.morph)
            elif p.role == "ending":
                st.endings.add(p.morph)
        _add_gram_classes(st.gram_classes, rec.tags)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _record_ending(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.endings[intern(piece.morph)]
        st.total_words += 1
        if rec.is_citation:
            st.citation_words += 1
        else:
            st.inflected_words += 1
        st.lemmas.add(rec.base_lemma)
        if idx > 0:
            prev = idx - 1
            if prev > 0 and rec.pieces[prev].role == "separator":
                prev -= 1
            st.stems.add(rec.pieces[prev].morph)
        if rec.has_infl_prefix:
            st.prefixed_words += 1
        _add_gram_classes(st.gram_classes, rec.tags)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _record_zero_ending(self, rctx: _RecordContext) -> None:
        rec = rctx.rec
        st = self.endings[ZERO_ENDING]
        st.total_words += 1
        if rec.is_citation:
            st.citation_words += 1
        else:
            st.inflected_words += 1
        st.lemmas.add(rec.base_lemma)
        if rec.pieces:
            st.stems.add(rec.pieces[-1].morph)
        if rec.has_infl_prefix:
            st.prefixed_words += 1
        _add_gram_classes(st.gram_classes, rec.tags)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _record_stem(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: _RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stems[piece.morph]
        st.total_words += 1
        st.lemmas.add(rec.base_lemma)
        if rctx.is_infl:
            st.infl_words += 1
        elif rctx.is_deriv_only:
            st.deriv_only_words += 1
        elif rctx.is_adverb:
            st.adverb_words += 1
        elif rctx.is_uninflected:
            st.uninflected_words += 1
        if (
            idx + 1 < len(rec.pieces)
            and rec.pieces[idx + 1].role == "interfix"
        ):
            st.compound_left_words += 1
        if idx > 0 and rec.pieces[idx - 1].role == "interfix":
            st.compound_right_words += 1
        st.prefixes.update(rctx.word_prefixes)
        st.suffixes.update(rctx.word_suffixes)
        st.endings.update(rctx.word_endings)
        _add_pos(st.word_pos, rec.pos)
        st.word_len_sum += len(rec.word)
        if rctx.in_nkjp:
            st.nkjp1m_words += 1
        st.nkjp1m_freq_sum += rec.nkjp1m_freq
        _add_example(st.examples, rctx.example, _DEFAULT_EXAMPLE_LIMIT)

    def _role_sets(self) -> dict[str, set[str]]:
        return {
            "prefix": set(self.prefixes),
            "stem": set(self.stems),
            "interfix": set(self.interfixes),
            "suffix": set(self.suffixes),
            "ending": {m for m in self.endings if m != ZERO_ENDING},
            "clitic": set(self.clitics),
        }

    def _deriv_pos_counts(
        self,
        lemmas: Iterable[str],
    ) -> tuple[str, str]:
        src: Counter[str] = Counter()
        tgt: Counter[str] = Counter()
        for lemma in lemmas:
            for tag in self.deriv_pos.source_pos.get(lemma, ()):
                src[tag] += 1
            for tag in self.deriv_pos.target_pos.get(lemma, ()):
                tgt[tag] += 1
        return _format_counter(src), _format_counter(tgt)

    def write_morph_tables(
        self,
        output_dir: Path,
        stem_sample_modulus: int,
    ) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
        """Write all six morph tables and return summary metadata."""
        role_sets = self._role_sets()
        tables: dict[str, dict[str, object]] = {
            "prefixes": self._write_prefixes(output_dir, role_sets),
            "suffixes": self._write_suffixes(output_dir, role_sets),
            "interfixes": self._write_interfixes(output_dir, role_sets),
            "separators": self._write_separators(output_dir),
            "clitics": self._write_clitics(output_dir, role_sets),
            "endings": self._write_endings(output_dir, role_sets),
            "stems": self._write_stems(
                output_dir, role_sets, stem_sample_modulus
            ),
            "morph_roles": self._write_morph_roles(output_dir, role_sets),
        }
        inventory = self._build_inventory(role_sets)
        return tables, inventory

    def _write_prefixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows: list[str] = []
        for morph, st in sorted(self.prefixes.items()):
            kind = (
                "both"
                if st.kinds == {"derivational", "inflectional"}
                else ",".join(sorted(st.kinds))
            )
            src_pos, tgt_pos = self._deriv_pos_counts(st.deriv_lemmas)
            avg_len = f"{st.word_len_sum / st.total_words:.2f}"
            rows.append(
                "\t".join(
                    (
                        morph,
                        kind,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.deriv_lemmas)),
                        str(st.infl_words),
                        str(st.propagated_words),
                        str(st.adverb_words),
                        str(st.compound_words),
                        str(len(st.next_morphs)),
                        src_pos,
                        tgt_pos,
                        _format_counter(st.word_pos),
                        avg_len,
                        str(st.nkjp1m_words),
                        str(st.nkjp1m_freq_sum),
                        "1" if morph in self.stage01_lemmas else "0",
                        _other_roles(morph, "prefix", role_sets),
                        _format_examples(st.examples),
                    )
                )
            )
        return _save_table(
            output_dir, output_dir / "prefixes.tsv", PREFIX_COLUMNS, rows
        )

    def _write_suffixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows: list[str] = []
        for morph, st in sorted(self.suffixes.items()):
            src_pos, tgt_pos = self._deriv_pos_counts(st.deriv_lemmas)
            canon = (
                ",".join(sorted(st.canonical_forms))
                if st.canonical_forms
                else EMPTY_CELL
            )
            avg_len = f"{st.word_len_sum / st.total_words:.2f}"
            rows.append(
                "\t".join(
                    (
                        morph,
                        ",".join(sorted(st.kinds)),
                        canon,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.deriv_lemmas)),
                        str(st.propagated_words),
                        str(st.adverb_words),
                        str(st.compound_words),
                        str(len(st.prev_morphs)),
                        src_pos,
                        tgt_pos,
                        _format_counter(st.word_pos),
                        avg_len,
                        str(st.nkjp1m_words),
                        str(st.nkjp1m_freq_sum),
                        "1" if morph in self.stage01_lemmas else "0",
                        _other_roles(morph, "suffix", role_sets),
                        _format_examples(st.examples),
                    )
                )
            )
        return _save_table(
            output_dir, output_dir / "suffixes.tsv", SUFFIX_COLUMNS, rows
        )

    def _write_interfixes(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows: list[str] = []
        for morph, st in sorted(self.interfixes.items()):
            avg_len = f"{st.word_len_sum / st.total_words:.2f}"
            rows.append(
                "\t".join(
                    (
                        morph,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.compound_lemmas)),
                        str(st.propagated_words),
                        str(len(st.left_stems)),
                        str(len(st.right_stems)),
                        _format_counter(st.word_pos),
                        avg_len,
                        str(st.nkjp1m_words),
                        str(st.nkjp1m_freq_sum),
                        "1" if morph in self.stage01_lemmas else "0",
                        _other_roles(morph, "interfix", role_sets),
                        _format_examples(st.examples),
                    )
                )
            )
        return _save_table(
            output_dir, output_dir / "interfixes.tsv", INTERFIX_COLUMNS, rows
        )

    def _write_separators(
        self,
        output_dir: Path,
    ) -> dict[str, object]:
        rows: list[str] = []
        for morph, st in sorted(self.separators.items()):
            avg_len = f"{st.word_len_sum / st.total_words:.2f}"
            rows.append(
                "\t".join(
                    (
                        morph,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.stems)),
                        str(len(st.endings)),
                        _format_counter(st.word_pos),
                        avg_len,
                        str(st.nkjp1m_words),
                        str(st.nkjp1m_freq_sum),
                        _format_examples(st.examples),
                    )
                )
            )
        return _save_table(
            output_dir,
            output_dir / "separators.tsv",
            SEPARATOR_COLUMNS,
            rows,
        )

    def _write_clitics(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows: list[str] = []
        for morph, st in sorted(self.clitics.items()):
            avg_len = f"{st.word_len_sum / st.total_words:.2f}"
            rows.append(
                "\t".join(
                    (
                        morph,
                        str(st.total_words),
                        str(len(st.lemmas)),
                        str(len(st.stems)),
                        str(len(st.endings)),
                        _format_counter(st.gram_classes),
                        _format_counter(st.word_pos),
                        avg_len,
                        str(st.nkjp1m_words),
                        str(st.nkjp1m_freq_sum),
                        "1" if morph in self.stage01_lemmas else "0",
                        _other_roles(morph, "clitic", role_sets),
                        _format_examples(st.examples),
                    )
                )
            )
        return _save_table(
            output_dir, output_dir / "clitics.tsv", CLITIC_COLUMNS, rows
        )

    def _write_endings(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        rows: list[str] = []
        for morph, st in sorted(self.endings.items()):
            avg_len = f"{st.word_len_sum / st.total_words:.2f}"
            other = (
                EMPTY_CELL
                if morph == ZERO_ENDING
                else _other_roles(morph, "ending", role_sets)
            )
            is_lemma = (
                "0"
                if morph == ZERO_ENDING
                else ("1" if morph in self.stage01_lemmas else "0")
            )
            rows.append(
                "\t".join(
                    (
                        morph,
                        str(st.total_words),
                        str(st.citation_words),
                        str(st.inflected_words),
                        str(len(st.lemmas)),
                        str(len(st.stems)),
                        str(st.prefixed_words),
                        _format_counter(st.gram_classes),
                        _format_counter(st.word_pos),
                        avg_len,
                        str(st.nkjp1m_words),
                        str(st.nkjp1m_freq_sum),
                        is_lemma,
                        other,
                        _format_examples(st.examples),
                    )
                )
            )
        return _save_table(
            output_dir, output_dir / "endings.tsv", ENDING_COLUMNS, rows
        )

    def _write_stems(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
        sample_modulus: int,
    ) -> dict[str, object]:
        path = output_dir / "stems.tsv"
        sample_path = output_dir / "sample_stems.tsv"
        total_rows = 0
        sample_rows = 0
        header = "\t".join(STEM_COLUMNS) + "\n"
        with (
            path.open("w", encoding="utf-8", newline="\n") as full_handle,
            sample_path.open(
                "w", encoding="utf-8", newline="\n"
            ) as sample_handle,
        ):
            full_handle.write(header)
            sample_handle.write(header)
            for morph, st in sorted(self.stems.items()):
                avg_len = f"{st.word_len_sum / st.total_words:.2f}"
                line = (
                    "\t".join(
                        (
                            morph,
                            str(st.total_words),
                            str(len(st.lemmas)),
                            str(st.infl_words),
                            str(st.deriv_only_words),
                            str(st.compound_left_words),
                            str(st.compound_right_words),
                            str(st.adverb_words),
                            str(st.uninflected_words),
                            str(len(st.prefixes)),
                            str(len(st.suffixes)),
                            str(len(st.endings)),
                            _format_counter(st.word_pos),
                            avg_len,
                            str(st.nkjp1m_words),
                            str(st.nkjp1m_freq_sum),
                            "1" if morph in self.stage01_lemmas else "0",
                            _other_roles(morph, "stem", role_sets),
                            _format_examples(st.examples),
                        )
                    )
                    + "\n"
                )
                full_handle.write(line)
                total_rows += 1
                if in_canary_sample(morph, sample_modulus):
                    sample_handle.write(line)
                    sample_rows += 1
        return {
            "path": path.relative_to(output_dir).as_posix(),
            "storage": "local",
            "rows": total_rows,
            "bytes": path.stat().st_size,
            "sha256": compute_sha256(path),
            "columns": list(STEM_COLUMNS),
            "sample_file": {
                "path": sample_path.relative_to(output_dir).as_posix(),
                "storage": "git",
                "rows": sample_rows,
                "sha256": compute_sha256(sample_path),
            },
        }

    def _write_morph_roles(
        self,
        output_dir: Path,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
        all_morphs: set[str] = set()
        for morphs in role_sets.values():
            all_morphs.update(morphs)
        rows: list[str] = []
        for morph in sorted(all_morphs):
            roles = [role for role in _ROLE_ORDER if morph in role_sets[role]]
            if len(roles) < _MIN_MULTI_ROLES:
                continue
            p_cnt = (
                self.prefixes[morph].total_words
                if morph in self.prefixes
                else 0
            )
            st_cnt = (
                self.stems[morph].total_words if morph in self.stems else 0
            )
            i_cnt = (
                self.interfixes[morph].total_words
                if morph in self.interfixes
                else 0
            )
            sf_cnt = (
                self.suffixes[morph].total_words
                if morph in self.suffixes
                else 0
            )
            e_cnt = (
                self.endings[morph].total_words
                if morph in self.endings and morph != ZERO_ENDING
                else 0
            )
            c_cnt = (
                self.clitics[morph].total_words if morph in self.clitics else 0
            )
            total = p_cnt + st_cnt + i_cnt + sf_cnt + e_cnt + c_cnt
            rows.append(
                "\t".join(
                    (
                        morph,
                        str(len(roles)),
                        ",".join(roles),
                        str(total),
                        str(p_cnt),
                        str(st_cnt),
                        str(i_cnt),
                        str(sf_cnt),
                        str(e_cnt),
                        str(c_cnt),
                        "1" if morph in self.stage01_lemmas else "0",
                    )
                )
            )
        self.multi_role_morphs = len(rows)
        return _save_table(
            output_dir,
            output_dir / "morph_roles.tsv",
            MORPH_ROLES_COLUMNS,
            rows,
        )

    def _build_inventory(
        self,
        role_sets: dict[str, set[str]],
    ) -> dict[str, object]:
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
            sum(1 for role in _ROLE_ORDER if morph in role_sets[role])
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
                "stems_that_are_stage01_lemmas": sum(
                    1 for morph in self.stems if morph in self.stage01_lemmas
                ),
            },
            "multi_role_morphs": {
                "total": sum(multi_role.values()),
                "by_role_count": multi_role,
            },
        }

    def coverage_summary(self) -> dict[str, object]:
        """Return word coverage and pattern stats for SUMMARY.yaml."""
        top_patterns = dict(self.by_morph_pattern.most_common(_TOP_PATTERNS))
        return {
            "stage01_lemmas": len(self.stage01_lemmas),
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


def _save_table(
    root: Path,
    path: Path,
    columns: list[str],
    rows: list[str],
) -> dict[str, object]:
    path.parent.mkdir(parents=True, exist_ok=True)
    write_tsv(path, columns, rows)
    return {
        "path": path.relative_to(root).as_posix(),
        "storage": "git",
        "rows": len(rows),
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
        "columns": list(columns),
    }
