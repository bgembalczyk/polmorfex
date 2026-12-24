"""The ``ProcessingContext`` class."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.morphology import join_morphs, render_cuts
from polmorfex.core.paths import INFLECTIONAL_SEG_DIRNAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import format_sources
from polmorfex.pipeline.morph_stats import MorphPiece, clip_spans
from polmorfex.pipeline.typed_segments import TypedSegmentRow

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.inflectional_segmentation.build_counters import (
        BuildCounters,
    )
    from polmorfex.pipeline.inflectional_segmentation.dataclasses import (
        IdentityClassification,
        InflectionalSegmentationOptions,
        InflectionRules,
    )
    from polmorfex.pipeline.inflectional_segmentation.output_tables import (
        OutputTables,
    )
    from polmorfex.pipeline.morph_stats import TypedSpan
    from polmorfex.pipeline.types import RichMeta, VerbBuckets

    from .inflection_inputs import (
        InflectionInputs,
    )


@dataclass(slots=True)
class ProcessingContext:
    """Lookup data and tables shared while processing pairs."""

    stems_by_lemma: dict[str, str]
    prefixes: tuple[str, ...]
    cond_clitics: tuple[str, ...]
    person_clitics: tuple[str, ...]
    verb_buckets: VerbBuckets
    base_cuts: dict[str, set[int]]
    tables: OutputTables
    counters: BuildCounters
    opts: InflectionalSegmentationOptions
    lemma_spans: dict[str, tuple[TypedSpan, ...]] = field(default_factory=dict)
    compounds: set[str] = field(default_factory=set)
    pair_meta: dict[Pair, RichMeta] = field(default_factory=dict)
    identity_rich: dict[str, RichMeta] = field(default_factory=dict)
    identity_pos: dict[str, str] = field(default_factory=dict)

    @classmethod
    def for_proper_names(
        cls,
        stems_by_lemma: dict[str, str],
        tables: OutputTables,
        counters: BuildCounters,
        opts: InflectionalSegmentationOptions,
    ) -> ProcessingContext:
        """Build a proper-name context without prefixes or clitics."""
        return cls(
            stems_by_lemma=stems_by_lemma,
            prefixes=(),
            cond_clitics=(),
            person_clitics=(),
            verb_buckets={},
            base_cuts={},
            tables=tables,
            counters=counters,
            opts=opts,
        )

    @classmethod
    def build(
        cls,
        inputs: InflectionInputs,
        opts: InflectionalSegmentationOptions,
        tables: OutputTables,
        counters: BuildCounters,
    ) -> tuple[ProcessingContext, ProcessingContext]:
        """Build the regular and the proper-name contexts."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            discover_inflection_rules,
            load_base_cuts,
            load_lemma_spans,
        )

        base_cuts = load_base_cuts(
            opts.derivations_seg_dir, opts.compounds_dir
        )
        lemma_spans, compounds = load_lemma_spans(
            opts.derivations_seg_dir, opts.compounds_dir
        )
        rules, proper_rules = discover_inflection_rules(
            inputs, opts, base_cuts
        )
        inputs.tags_by_pair.clear()
        inputs.paradigms.clear()
        inputs.proper_paradigms.clear()
        ctx = cls(
            stems_by_lemma=rules.stems_by_lemma,
            prefixes=rules.prefixes,
            cond_clitics=rules.cond_clitics,
            person_clitics=rules.person_clitics,
            verb_buckets=rules.verb_buckets,
            base_cuts=rules.base_cuts,
            tables=tables,
            counters=counters,
            opts=opts,
            lemma_spans=lemma_spans,
            compounds=compounds,
            pair_meta=inputs.pair_meta,
            identity_rich=inputs.identity_rich,
            identity_pos=inputs.identity_pos,
        )
        proper_ctx = cls.for_proper_names(
            stems_by_lemma=proper_rules.stems_by_lemma,
            tables=tables,
            counters=counters,
            opts=opts,
        )
        proper_ctx.pair_meta = inputs.proper_pair_meta
        proper_ctx.identity_rich = inputs.identity_rich
        return ctx, proper_ctx

    def process_all(
        self,
        inputs: InflectionInputs,
        proper_ctx: ProcessingContext,
    ) -> None:
        """Run the three processing loops of the stage."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            build_adj_stem_map,
            iter_sorted_pairs,
            rules_from_context,
        )

        rules = rules_from_context(self)
        for word, lemma, mask in iter_sorted_pairs(
            inputs.pairs, inputs.citation_pairs
        ):
            self.process_pair(
                (word, lemma), mask, is_proper=False, rules=rules
            )
        if self.tables.typed_segments is not None:
            self.tables.typed_segments.mark_stream_boundary()
        proper_rules = rules_from_context(proper_ctx)
        for word, lemma, mask in iter_sorted_pairs(
            inputs.proper_pairs, inputs.proper_citation_pairs
        ):
            proper_ctx.process_pair(
                (word, lemma),
                mask,
                is_proper=True,
                rules=proper_rules,
            )
        if self.tables.typed_segments is not None:
            self.tables.typed_segments.mark_stream_boundary()
        adj_by_stem = build_adj_stem_map(
            self.stems_by_lemma, inputs.identity_pos
        )
        self.process_uninflected_identities(
            inputs.identity_pos,
            inputs.identity_sources,
            inputs.active_words,
            adj_by_stem,
        )

    def write_propagated(
        self,
        pair: Pair,
        parts: tuple[str, str, str, str, tuple[str, ...]],
        sources: int,
    ) -> None:
        """Write the row of ``pair`` with the cuts of its lemma."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            render_propagated,
        )

        word, lemma = pair
        lemma_cuts = self.base_cuts.get(lemma)
        if not lemma_cuts:
            return
        self.tables.propagated.write(
            (
                word,
                lemma,
                render_cuts(lemma, lemma_cuts),
                render_propagated(word, parts, lemma_cuts),
            ),
            sources=sources,
            sampled=in_canary_sample(
                word, self.opts.propagated_sample_modulus
            ),
        )

    def record_segmentation(
        self,
        pair: Pair,
        all_parts: tuple[str, str, str, str, tuple[str, ...]],
        sources: int,
        is_proper: Literal[True, False],
    ) -> None:
        """Record a segmented pair to the table and counters."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            build_inflection_typed_row,
        )

        word, lemma = pair
        prefix, stem, separator, ending, clitics = all_parts
        morphs = join_morphs((prefix, stem, separator, ending, *clitics))
        target_table = (
            self.tables.proper_segmentations
            if is_proper
            else self.tables.segmentations
        )
        modulus = (
            self.opts.proper_sample_modulus
            if is_proper
            else self.opts.segmentation_sample_modulus
        )
        target_table.write(
            (
                word,
                lemma,
                prefix,
                stem,
                separator,
                ending,
                join_morphs(clitics),
                morphs,
            ),
            sampled=in_canary_sample(word, modulus),
            sources=sources,
        )
        self.counters.record_clean_counters(pair, all_parts, sources)
        if not is_proper:
            self.write_propagated(pair, all_parts, sources)
        if self.tables.typed_segments is not None:
            self.tables.typed_segments.write(
                build_inflection_typed_row(
                    pair, all_parts, sources, self, is_proper=bool(is_proper)
                )
            )

    def process_pair(
        self,
        pair: Pair,
        sources: int,
        *,
        is_proper: bool = False,
        rules: InflectionRules | None = None,
    ) -> None:
        """Segment one word-lemma pair and write its rows."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            classify_pair,
            rules_from_context,
        )

        word, lemma = pair
        opts = self.opts
        decision = classify_pair(
            pair,
            rules_from_context(self) if rules is None else rules,
            min_stem_length=opts.min_stem_length,
            is_proper=is_proper,
        )
        if decision.kind in {"short_stem", "stem_alternation"}:
            self.counters.linguistic[decision.kind] += 1
            self.tables.alternations.write(
                (word, lemma, decision.stem, decision.kind),
                sources=sources,
                sampled=in_canary_sample(
                    word, opts.alternation_sample_modulus
                ),
            )
            return
        if decision.kind == "url":
            self.counters.removed_urls.append(
                f"{word}\t{lemma}\t{format_sources(sources)}"
            )
            return
        if decision.kind == "non_alpha":
            self.tables.non_alpha.write(
                (word, lemma, decision.prefix, decision.stem, decision.ending),
                sources=sources,
                sampled=in_canary_sample(word, opts.non_alpha_sample_modulus),
            )
            return

        all_parts = (
            decision.prefix,
            decision.stem,
            decision.separator,
            decision.ending,
            decision.clitics,
        )
        self.record_segmentation(pair, all_parts, sources, is_proper)

    def process_uninflected_identities(
        self,
        identities: dict[str, str],
        identity_sources: dict[tuple[str, ...], int],
        active_words: set[str],
        adj_by_stem: dict[str, str],
    ) -> None:
        """Write the identity forms that never inflect."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            classify_identity,
            rules_from_context,
        )

        opts = self.opts
        rules = rules_from_context(self)
        for word, pos in sorted(identities.items()):
            if word in active_words or pos == "proper":
                continue
            sources = identity_sources.get((word,), 0)
            decision = classify_identity(
                word,
                pos,
                adj_by_stem,
                rules,
                min_adverb_stem_length=opts.min_adverb_stem_length,
            )
            if decision.kind == "adverb":
                self._record_adverb(word, pos, decision, sources)
            else:
                self._record_uninflected(word, decision, sources)

    def _record_adverb(
        self,
        word: str,
        pos: str,
        decision: IdentityClassification,
        sources: int,
    ) -> None:
        """Write the adverb row and its typed segment row."""
        morphs = join_morphs((decision.prefix, decision.stem, decision.suffix))
        self.tables.adverbs.write(
            (
                word,
                decision.base_adj,
                decision.prefix,
                decision.stem,
                decision.suffix,
                morphs,
                decision.propagated,
            ),
            sources=sources,
            sampled=in_canary_sample(word, self.opts.adverb_sample_modulus),
        )
        if self.tables.typed_segments is not None:
            segments, analysis_source = self._adverb_segments(decision)
            freq, tags = self.identity_rich.get(word, (0, ""))
            self.tables.typed_segments.write(
                TypedSegmentRow(
                    word=word,
                    base_lemma=decision.base_adj,
                    analysis_source=analysis_source,
                    is_citation=False,
                    proper=False,
                    pos=pos or "R",
                    source_mask=sources,
                    nkjp1m_freq=freq,
                    tags=tags,
                    zero_ending=False,
                    has_infl_prefix=bool(decision.prefix),
                    segments=segments,
                )
            )

    def _adverb_segments(
        self, decision: IdentityClassification
    ) -> tuple[tuple[MorphPiece, ...], str]:
        """Build the morph pieces and analysis source of an adverb."""
        pieces: list[MorphPiece] = []
        if decision.prefix:
            pieces.append(
                MorphPiece(
                    morph=decision.prefix,
                    role="prefix",
                    origin="inflectional",
                )
            )
        spans = self.lemma_spans.get(decision.base_adj)
        if spans is not None:
            clipped = clip_spans(decision.stem, spans, propagated=True)
            analysis_source = (
                "03d_adverb_propagated" if len(clipped) > 1 else "03d_adverb"
            )
            pieces.extend(clipped)
        else:
            pieces.append(MorphPiece(morph=decision.stem, role="stem"))
            analysis_source = "03d_adverb"
        pieces.append(
            MorphPiece(
                morph=decision.suffix,
                role="suffix",
                origin="adverbial",
                canonical=decision.suffix,
            )
        )
        return tuple(pieces), analysis_source

    def _record_uninflected(
        self,
        word: str,
        decision: IdentityClassification,
        sources: int,
    ) -> None:
        """Write the uninflected row and its typed segment row."""
        self.tables.uninflected.write(
            (word, decision.pos),
            sources=sources,
            sampled=in_canary_sample(
                word, self.opts.uninflected_sample_modulus
            ),
        )
        if self.tables.typed_segments is not None:
            freq, tags = self.identity_rich.get(word, (0, ""))
            self.tables.typed_segments.write(
                TypedSegmentRow(
                    word=word,
                    base_lemma=word,
                    analysis_source="03d_uninflected",
                    is_citation=True,
                    proper=False,
                    pos="" if decision.pos == EMPTY_CELL else decision.pos,
                    source_mask=sources,
                    nkjp1m_freq=freq,
                    tags=tags,
                    zero_ending=False,
                    has_infl_prefix=False,
                    segments=(MorphPiece(morph=word, role="stem"),),
                )
            )

    def discovered_sections(self) -> dict[str, object]:
        """Return the discovered prefix and clitic sections."""
        return {
            "discovered_prefixes": list(self.prefixes),
            "discovered_clitics": {
                "conditional": list(self.cond_clitics),
                "personal": list(self.person_clitics),
            },
        }

    def build_summary(
        self,
        inputs: InflectionInputs,
        infl_path: Path,
        count_summaries: dict[str, dict[str, object]],
        removed_urls_summary: dict[str, object],
    ) -> dict[str, object]:
        """Assemble the ``SUMMARY.yaml`` mapping of the stage."""
        # Local import: functions.py imports ProcessingContext from
        # this module at module level, so a top-level import would
        # be circular.
        from polmorfex.pipeline.inflectional_segmentation.functions import (  # noqa: PLC0415
            description,
        )

        out = self.opts.output_dir
        return {
            "stage": INFLECTIONAL_SEG_DIRNAME,
            "description": description(),
            "upstream_stage": inputs.upstream_summary(infl_path),
            **self.discovered_sections(),
            "stats": self.counters.stats_summary(self.tables),
            "tables": {
                **self.tables.summary_tables(out),
                "prefixes": count_summaries["prefixes"],
                "clitics": count_summaries["clitics"],
                "endings": count_summaries["endings"],
                "stems": count_summaries["stems"],
            },
            "deferred": self.tables.summary_deferred(out),
            "linguistic": {
                "reasons": self.counters.linguistic_reasons(),
                **self.tables.summary_linguistic(out),
            },
            "removed": {
                "urls": removed_urls_summary,
            },
        }
