"""The ``MorphRecorder`` class."""

from sys import intern
from typing import TYPE_CHECKING

from polmorfex.core.morphology import ZERO_ENDING
from polmorfex.pipeline.morph_stats.record_context import RecordContext

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.coverage_counters import (
        CoverageCounters,
    )
    from polmorfex.pipeline.morph_stats.dataclasses import MorphPiece
    from polmorfex.pipeline.morph_stats.role_stats import RoleStats
    from polmorfex.pipeline.morph_stats.word_record import WordRecord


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

    def record(
        self,
        rec: WordRecord,
        *,
        morphs: str | None = None,
        types: str | None = None,
        shown_mask: int | None = None,
    ) -> None:
        """Update global and per-morph stats from one ``WordRecord``."""
        rctx = RecordContext.from_record(
            rec, self.public_sources, morphs=morphs, shown_mask=shown_mask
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
                stem = rec.ending_stem(idx)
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
        next_morph = (
            rec.pieces[idx + 1].morph if idx + 1 < len(rec.pieces) else None
        )
        self.stats.prefixes[intern(piece.morph)].record_occurrence(
            rctx, origin=piece.origin, next_morph=next_morph
        )

    def _record_suffix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        prev_morph = rec.pieces[idx - 1].morph if idx > 0 else None
        self.stats.suffixes[intern(piece.morph)].record_occurrence(
            rctx,
            origin=piece.origin,
            canonical=piece.canonical,
            prev_morph=prev_morph,
        )

    @staticmethod
    def _neighbour_morphs(
        rec: WordRecord,
        idx: int,
    ) -> tuple[str | None, str | None]:
        """Return the morphs adjacent to piece ``idx``, if any."""
        left = rec.pieces[idx - 1].morph if idx > 0 else None
        right = (
            rec.pieces[idx + 1].morph if idx + 1 < len(rec.pieces) else None
        )
        return left, right

    def _record_interfix(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        left_morph, right_morph = self._neighbour_morphs(rctx.rec, idx)
        self.stats.interfixes[intern(piece.morph)].record_occurrence(
            rctx, left_morph=left_morph, right_morph=right_morph
        )

    def _record_separator(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        prev_morph, next_morph = self._neighbour_morphs(rctx.rec, idx)
        self.stats.separators[intern(piece.morph)].record_occurrence(
            rctx, prev_morph=prev_morph, next_morph=next_morph
        )

    def _record_clitic(
        self,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        self.stats.clitics[intern(piece.morph)].record_occurrence(rctx)

    def _record_ending_occurrence(
        self,
        ending: str,
        stem: str | None,
        rctx: RecordContext,
    ) -> None:
        self.stats.endings[ending].record_occurrence(rctx, stem=stem)

    def _record_stem(
        self,
        idx: int,
        piece: MorphPiece,
        rctx: RecordContext,
    ) -> None:
        rec = rctx.rec
        prev_role = rec.pieces[idx - 1].role if idx > 0 else None
        next_role = (
            rec.pieces[idx + 1].role if idx + 1 < len(rec.pieces) else None
        )
        self.stats.stems[piece.morph].record_occurrence(
            rctx, prev_role=prev_role, next_role=next_role
        )
