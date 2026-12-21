"""The ``MorphRecorder`` class."""

from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.morphology import ZERO_ENDING
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.morph_stats.constants import (
    DERIV_ONLY_SOURCES,
    INFL_SOURCES,
    INTERFIX_EXAMPLE_LIMIT,
)
from polmorfex.pipeline.morph_stats.counters import add_gram_classes
from polmorfex.pipeline.morph_stats.dataclasses import RecordContext
from polmorfex.pipeline.morph_stats.functions import ending_stem

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.dataclasses import (
        CoverageCounters,
        MorphPiece,
        RoleStats,
        WordRecord,
    )


class MorphRecorder:
    """Count each ``WordRecord`` into the stats of its morphs."""

    def __init__(
        self,
        stats: RoleStats,
        coverage: CoverageCounters,
        public_sources: int,
    ) -> None:
        """Bind the accumulators the records are counted into."""
        self.stats = stats
        self.coverage = coverage
        self.public_sources = public_sources

    def _build_record_context(
        self,
        rec: WordRecord,
        *,
        morphs: str | None = None,
        shown_mask: int | None = None,
    ) -> RecordContext:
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
        return RecordContext(
            rec=rec,
            example=(
                0 if in_nkjp else 1,
                -rec.nkjp1m_freq,
                len(rec.word),
                rec.morphs_str() if morphs is None else morphs,
                rec.shown_mask(self.public_sources)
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

    def record(
        self,
        rec: WordRecord,
        *,
        morphs: str | None = None,
        types: str | None = None,
        shown_mask: int | None = None,
    ) -> None:
        """Update global and per-morph stats from one ``WordRecord``."""
        rctx = self._build_record_context(
            rec, morphs=morphs, shown_mask=shown_mask
        )
        self.coverage.update(rec, in_nkjp=rctx.in_nkjp, types=types)
        if rec.zero_ending:
            stem = rec.pieces[-1].morph if rec.pieces else None
            self._record_ending_occurrence(ZERO_ENDING, stem, rctx)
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
                stem = ending_stem(idx, rec.pieces)
                self._record_ending_occurrence(intern(piece.morph), stem, rctx)
            else:
                self._record_stem(idx, piece, rctx)

    def _record_prefix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.prefixes[intern(piece.morph)]
        st.record_common(rctx)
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

    def _record_suffix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.suffixes[intern(piece.morph)]
        st.record_common(rctx)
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

    def _record_interfix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.interfixes[intern(piece.morph)]
        st.record_common(rctx, example_limit=INTERFIX_EXAMPLE_LIMIT)
        st.compound_lemmas.add(rec.base_lemma)
        if rctx.is_infl or rctx.is_adverb:
            st.propagated_words += 1
        if idx > 0:
            st.left_stems.add(rec.pieces[idx - 1].morph)
        if idx + 1 < len(rec.pieces):
            st.right_stems.add(rec.pieces[idx + 1].morph)

    def _record_separator(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.separators[intern(piece.morph)]
        st.record_common(rctx)
        if idx > 0:
            st.stems.add(rec.pieces[idx - 1].morph)
        if idx + 1 < len(rec.pieces):
            st.endings.add(rec.pieces[idx + 1].morph)

    def _record_clitic(
        self,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.clitics[intern(piece.morph)]
        st.record_common(rctx)
        for p in rec.pieces:
            if p.role == "stem":
                st.stems.add(p.morph)
            elif p.role == "ending":
                st.endings.add(p.morph)
        add_gram_classes(st.gram_classes, rec.tags)

    def _record_ending_occurrence(
        self,
        ending: str,
        stem: str | None,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.endings[ending]
        st.record_common(rctx)
        if rec.is_citation:
            st.citation_words += 1
        else:
            st.inflected_words += 1
        if stem is not None:
            st.stems.add(stem)
        if rec.has_infl_prefix:
            st.prefixed_words += 1
        add_gram_classes(st.gram_classes, rec.tags)

    def _record_stem(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        st = self.stats.stems[piece.morph]
        st.record_common(rctx)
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
