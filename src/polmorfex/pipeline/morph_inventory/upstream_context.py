"""The ``UpstreamContext`` class."""

from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import read_columns, require_order
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
)
from polmorfex.pipeline.constants import (
    ANALYSIS_COMPOUND,
    ANALYSIS_INFLECTION,
    ANALYSIS_NO_CUT,
    ANALYSIS_PREFIX,
    ANALYSIS_PREFIX_SUFFIX,
    ANALYSIS_PROPAGATED_COMPOUND,
    ANALYSIS_PROPAGATED_PREFIX,
    ANALYSIS_PROPAGATED_PREFIX_SUFFIX,
    ANALYSIS_PROPAGATED_SUFFIX,
    ANALYSIS_SUFFIX,
)
from polmorfex.pipeline.morph_inventory.constants import EMPTY_ID, EMPTY_INFL
from polmorfex.pipeline.morph_inventory.infl_seg_row import InflSegRow
from polmorfex.pipeline.morph_inventory.loading import (
    iter_relation_infl_meta,
    load_base_lemma_masks,
    load_deriv_meta,
    load_derivations_compounds_and_masks,
    load_identity_meta,
)
from polmorfex.pipeline.morph_inventory.stream_audit import StreamAudit
from polmorfex.pipeline.morph_stats import MorphPiece, WordRecord, clip_spans

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.morph_inventory.dataclasses import (
        MorphInventoryOptions,
    )
    from polmorfex.pipeline.morph_stats import (
        DerivationalSplits,
        DerivPosIndex,
        TypedSpan,
    )
    from polmorfex.pipeline.types import CompoundSplit, IdentityMeta


@dataclass(slots=True)
class UpstreamContext:
    """Data from the earlier stages that the inventory looks up."""

    base_lemma_masks: dict[str, int]
    identity_meta: dict[str, IdentityMeta]
    deriv_sources: dict[str, int]
    deriv_pos: DerivPosIndex
    word_target_pos: dict[str, str]
    deriv_splits: DerivationalSplits
    no_cut_words: set[str]
    compounds: dict[str, CompoundSplit]
    lemma_spans: dict[str, tuple[TypedSpan, ...]]
    # Sources of the cut (or the lack of one) of each segmented word.
    cut_masks: dict[str, int] = field(default_factory=dict)
    audit: StreamAudit = field(default_factory=StreamAudit)

    @classmethod
    def load(cls, opts: MorphInventoryOptions) -> UpstreamContext:
        """Load what the inventory needs from the earlier stages."""
        audit = StreamAudit()
        base_lemma_masks = load_base_lemma_masks(opts.base_lemmas_dir, audit)
        identity_meta = load_identity_meta(opts.word_relations_dir, audit)
        deriv_sources, deriv_pos, word_target_pos = load_deriv_meta(
            opts.word_relations_dir
        )
        (
            deriv_splits,
            no_cut_words,
            compounds,
            lemma_spans,
            cut_masks,
        ) = load_derivations_compounds_and_masks(
            opts.derivations_seg_dir, opts.compounds_dir, audit
        )
        return cls(
            base_lemma_masks=base_lemma_masks,
            identity_meta=identity_meta,
            deriv_sources=deriv_sources,
            deriv_pos=deriv_pos,
            word_target_pos=word_target_pos,
            deriv_splits=deriv_splits,
            no_cut_words=no_cut_words,
            compounds=compounds,
            lemma_spans=lemma_spans,
            cut_masks=cut_masks,
            audit=audit,
        )

    def lookup_pos(self, word: str, base_lemma: str) -> str:
        """Return the part of speech of ``base_lemma``."""
        target = word if word == base_lemma else base_lemma
        id_pos = self.identity_meta.get(target, EMPTY_ID)[1]
        return id_pos or self.word_target_pos.get(target, "")

    def classify_propagated(
        self, clipped: list[MorphPiece], lemma: str
    ) -> str:
        """Return the analysis source of a propagated inflection."""
        if len(clipped) <= 1:
            return ANALYSIS_INFLECTION
        if lemma in self.compounds and any(
            piece.role == "interfix" for piece in clipped
        ):
            return ANALYSIS_PROPAGATED_COMPOUND
        has_prefix = any(piece.role == "prefix" for piece in clipped)
        has_suffix = any(piece.role == "suffix" for piece in clipped)
        if has_prefix and has_suffix:
            return ANALYSIS_PROPAGATED_PREFIX_SUFFIX
        if has_prefix:
            return ANALYSIS_PROPAGATED_PREFIX
        return ANALYSIS_PROPAGATED_SUFFIX

    def check_lemma(self, row: InflSegRow, *, proper: bool) -> None:
        """Count the rows of lemmas that Stage 03a does not list."""
        if not proper and row.lemma not in self.base_lemma_masks:
            self.audit.note("lemma_not_in_base_lemmas", row.lemma)
        if row.word == row.lemma and row.word not in self.identity_meta:
            self.audit.note("missing_identity_form", row.word)

    def iter_inflection_stream(
        self,
        word_relations_dir: Path,
        inflections_seg_dir: Path,
        *,
        proper: bool,
    ) -> Iterator[WordRecord]:
        """Yield the word records of the inflection tables."""
        seg_name = (
            PROPER_INFLECTION_SEGMENTATIONS_FILENAME
            if proper
            else INFLECTION_SEGMENTATIONS_FILENAME
        )
        rel_name = (
            PROPER_NAME_INFLECTIONS_FILENAME
            if proper
            else INFLECTIONS_FILENAME
        )
        path = inflections_seg_dir / seg_name
        if not path.is_file():
            return
        infl_iter = require_order(
            iter_relation_infl_meta(word_relations_dir / rel_name),
            lambda item: item[0],
            rel_name,
        )
        current_infl = next(infl_iter, None)
        missing = (
            "missing_proper_inflection_row"
            if proper
            else ("missing_inflection_row")
        )

        rows = require_order(
            InflSegRow.from_table(path),
            lambda row: (row.word, row.lemma),
            seg_name,
        )
        for row in rows:
            is_citation = row.word == row.lemma
            facts: list[int] = []
            self.check_lemma(row, proper=proper)
            if is_citation:
                id_mask, _, freq, tags = self.identity_meta.get(
                    row.word, EMPTY_ID
                )
                if id_mask:
                    facts.append(id_mask)
                mask = (
                    id_mask
                    if proper
                    else id_mask | self.deriv_sources.get(row.word, 0)
                )
            else:
                key = (row.word, row.lemma)
                while current_infl is not None and current_infl[0] < key:
                    current_infl = next(infl_iter, None)
                found = current_infl is not None and current_infl[0] == key
                if not found:
                    self.audit.note(missing, f"{row.word}/{row.lemma}")
                mask, freq, tags = (
                    current_infl[1]
                    if current_infl is not None and found
                    else EMPTY_INFL
                )
                if mask:
                    facts.append(mask)
            if not proper and row.lemma in self.lemma_spans:
                facts.append(self.cut_masks.get(row.lemma, 0))

            pieces, analysis_source = row.assemble_pieces(self, proper=proper)
            yield WordRecord(
                word=row.word,
                base_lemma=row.lemma,
                pieces=pieces,
                analysis_source=analysis_source,
                is_citation=is_citation,
                pos=(
                    "proper"
                    if proper
                    else self.lookup_pos(row.word, row.lemma)
                ),
                source_mask=mask,
                nkjp1m_freq=freq,
                tags=tags,
                zero_ending=not row.ending,
                has_infl_prefix=bool(row.prefix),
                facts=tuple(facts),
            )
        # What the join did not need must still be in order.
        deque(infl_iter, maxlen=0)

    def iter_adverbs(self, inflections_seg_dir: Path) -> Iterator[WordRecord]:
        """Yield the word records of the adverb segmentations."""
        path = inflections_seg_dir / ADVERB_SEGMENTATIONS_FILENAME
        if not path.is_file():
            return
        for word, base_adj, prefix, stem, suffix in read_columns(
            path, ("word", "base_adj", "prefix", "stem", "suffix")
        ):
            pieces: list[MorphPiece] = []
            if prefix:
                pieces.append(
                    MorphPiece(
                        morph=prefix, role="prefix", origin="inflectional"
                    )
                )
            spans = self.lemma_spans.get(base_adj)
            if spans is not None:
                clipped = clip_spans(stem, spans, propagated=True)
                analysis_source = (
                    "03d_adverb_propagated"
                    if len(clipped) > 1
                    else "03d_adverb"
                )
                pieces.extend(clipped)
            else:
                pieces.append(MorphPiece(morph=stem, role="stem"))
                analysis_source = "03d_adverb"
            pieces.append(
                MorphPiece(
                    morph=suffix,
                    role="suffix",
                    origin="adverbial",
                    canonical=suffix,
                )
            )
            id_mask, id_pos, freq, tags = self.identity_meta.get(
                word, EMPTY_ID
            )
            yield WordRecord(
                word=word,
                base_lemma=base_adj,
                pieces=tuple(pieces),
                analysis_source=analysis_source,
                is_citation=False,
                pos=id_pos or "R",
                source_mask=id_mask | self.base_lemma_masks.get(word, 0),
                nkjp1m_freq=freq,
                tags=tags,
                has_infl_prefix=bool(prefix),
                facts=(
                    *((id_mask,) if id_mask else ()),
                    *(
                        (self.cut_masks.get(base_adj, 0),)
                        if spans is not None
                        else ()
                    ),
                ),
            )

    def iter_uninflected(
        self, inflections_seg_dir: Path
    ) -> Iterator[WordRecord]:
        """Yield the word records of the uninflected words."""
        path = inflections_seg_dir / UNINFLECTED_WORDS_FILENAME
        if not path.is_file():
            return
        for word, pos in read_columns(path, ("word", "pos")):
            id_mask, _, freq, tags = self.identity_meta.get(word, EMPTY_ID)
            yield WordRecord(
                word=word,
                base_lemma=word,
                pieces=(MorphPiece(morph=word, role="stem"),),
                analysis_source="03d_uninflected",
                is_citation=True,
                pos="" if pos == EMPTY_CELL else pos,
                source_mask=id_mask | self.base_lemma_masks.get(word, 0),
                nkjp1m_freq=freq,
                tags=tags,
            )

    def iter_deriv_and_compound_only(
        self, words: list[str]
    ) -> Iterator[WordRecord]:
        """Yield records of words known only from derivation."""
        for word in words:
            spans = self.lemma_spans.get(word)
            if word in self.compounds and spans is not None:
                analysis_source = ANALYSIS_COMPOUND
                pieces = tuple(clip_spans(word, spans, propagated=False))
            elif word in self.deriv_splits.prefix_suffix and spans is not None:
                analysis_source = ANALYSIS_PREFIX_SUFFIX
                pieces = tuple(clip_spans(word, spans, propagated=False))
            elif word in self.deriv_splits.prefix and spans is not None:
                analysis_source = ANALYSIS_PREFIX
                pieces = tuple(clip_spans(word, spans, propagated=False))
            elif word in self.deriv_splits.suffix and spans is not None:
                analysis_source = ANALYSIS_SUFFIX
                pieces = tuple(clip_spans(word, spans, propagated=False))
            else:
                analysis_source = ANALYSIS_NO_CUT
                pieces = (MorphPiece(morph=word, role="stem"),)

            id_mask, _, freq, tags = self.identity_meta.get(word, EMPTY_ID)
            mask = (
                id_mask
                | self.deriv_sources.get(word, 0)
                | self.base_lemma_masks.get(word, 0)
            )
            yield WordRecord(
                word=word,
                base_lemma=word,
                pieces=pieces,
                analysis_source=analysis_source,
                is_citation=True,
                pos=self.lookup_pos(word, word),
                source_mask=mask,
                nkjp1m_freq=freq,
                tags=tags,
                facts=(self.cut_masks.get(word, 0),),
            )

    def deriv_compound_words(self) -> set[str]:
        """Return words known only from derivation or compounding.

        These are the words without an inflection entry of their own;
        the merged stream yields them through the fallback merge.
        """
        return (
            set(self.deriv_splits.prefix)
            | set(self.deriv_splits.suffix)
            | set(self.deriv_splits.prefix_suffix)
            | self.no_cut_words
            | set(self.compounds)
        )
