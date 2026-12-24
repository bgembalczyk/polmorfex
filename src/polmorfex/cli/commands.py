"""Handlers of the ``polmorfex`` command-line subcommands."""

import sys
from typing import Annotated

from cyclopts import Parameter

from polmorfex.cli.helpers import chosen_sources
from polmorfex.cli.options import (
    BaseLemmasArgs,
    ConfigSelection,
    DataDirArgs,
    DetectCompoundsArgs,
    MorphInventoryArgs,
    NormalizeSourcesArgs,
    RawSourcesArgs,
    RunArgs,
    SegmentDerivationsArgs,
    SegmentInflectionsArgs,
    SourceSelection,
    SourceWordsArgs,
    WordRelationsArgs,
    WordsArgs,
)
from polmorfex.core.source_flags import select_sources
from polmorfex.pipeline import (
    BaseLemmasOptions,
    CompoundDetectionOptions,
    DerivationalSegmentationOptions,
    InflectionalSegmentationOptions,
    MorphInventoryOptions,
    ParsedSourcesOptions,
    PipelineOptions,
    RawSourcesOptions,
    WordRelationsOptions,
    WordsOptions,
    build_morph_inventory,
    build_word_relations,
    collect_base_lemmas,
    collect_words,
    detect_compounds,
    export_raw_sources,
    parse_sources,
    run_pipeline,
    segment_derivations,
    segment_inflections,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.sources import sync_sources


def _sync(
    dirs: DataDirArgs | None,
    selection: SourceSelection | None,
    *,
    verify_only: bool,
    allow_shrink: bool = False,
) -> None:
    """Fetch or verify the declared source files."""
    dirs = dirs or DataDirArgs()
    source_ids = chosen_sources(selection)
    select_sources(dirs.sources_dir, source_ids)
    results = sync_sources(
        dirs.sources_dir,
        dirs.downloads_dir,
        source_ids=None if source_ids is None else set(source_ids),
        verify_only=verify_only,
        allow_shrink=allow_shrink,
    )
    for result in results:
        sys.stdout.write(
            f"{result.status}: {result.source_id}/{result.path}\n"
        )
        sys.stdout.flush()


def cmd_fetch(
    dirs: DataDirArgs | None = None,
    selection: SourceSelection | None = None,
    *,
    allow_shrink: Annotated[
        bool,
        Parameter(
            help=(
                "Accept a live web snapshot with fewer rows than "
                "recorded in SOURCE.yaml."
            )
        ),
    ] = False,
) -> None:
    """Download external sources and verify checksums."""
    _sync(dirs, selection, verify_only=False, allow_shrink=allow_shrink)


def cmd_verify(
    dirs: DataDirArgs | None = None,
    selection: SourceSelection | None = None,
) -> None:
    """Verify checksums of declared source files."""
    _sync(dirs, selection, verify_only=True)


def cmd_parse_sources(
    args: NormalizeSourcesArgs | None = None,
    selection: ConfigSelection | None = None,
) -> None:
    """Run Stage 00c: normalize the source words."""
    args = args or NormalizeSourcesArgs()
    result = parse_sources(
        ParsedSourcesOptions(
            sources_dir=args.sources_dir,
            source_words_dir=args.source_words_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            source_ids=chosen_sources(selection),
        )
    )
    sys.stdout.write(
        f"normalize-sources complete in {result.elapsed_seconds:.2f}s: "
        f"{result.records} records from {result.sources} sources\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_raw_sources(
    args: RawSourcesArgs | None = None,
    selection: ConfigSelection | None = None,
) -> None:
    """Run Stage 00a: export the raw source records."""
    args = args or RawSourcesArgs()
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            source_ids=chosen_sources(selection),
        )
    )
    sys.stdout.write(
        f"raw-sources complete in {result.elapsed_seconds:.2f}s: "
        f"{result.records} records from {result.sources} sources\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_source_words(args: SourceWordsArgs | None = None) -> None:
    """Run Stage 00b: copy the Stage 00a tables as TSV."""
    args = args or SourceWordsArgs()
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=args.raw_dir,
            sources_dir=args.sources_dir,
            output_dir=args.output_dir,
            sources=tuple(args.sources or ()),
            workers=args.workers,
        )
    )
    deferred_note = f" ({result.deferred} deferred)" if result.deferred else ""
    sys.stdout.write(
        f"source-words complete in {result.elapsed_seconds:.2f}s: "
        f"{result.records} records{deferred_note} from "
        f"{result.sources} sources\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_words(args: WordsArgs | None = None) -> None:
    """Run Stage 01: collect the word list."""
    args = args or WordsArgs()
    result = collect_words(
        WordsOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            parsed_sources_dir=args.parsed_sources_dir,
        )
    )
    sys.stdout.write(
        f"words complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers): {result.total_words} unique words "
        f"(removed {result.total_removed}) -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_base_lemmas(args: BaseLemmasArgs | None = None) -> None:
    """Run the base-lemma collection stage."""
    args = args or BaseLemmasArgs()
    result = collect_base_lemmas(
        BaseLemmasOptions(
            words_dir=args.words_dir,
            sources_dir=args.sources_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"base-lemmas complete in {result.elapsed_seconds:.2f}s: "
        f"{result.total_unique} lemmas -> {result.data_path}\n"
        f"Sample ({result.sample_rows} rows) -> {result.sample_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_word_relations(args: WordRelationsArgs | None = None) -> None:
    """Run Stage 02: build the word relations."""
    args = args or WordRelationsArgs()
    result = build_word_relations(
        WordRelationsOptions(
            words_dir=args.words_dir,
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            output_dir=args.output_dir,
            workers=args.workers,
            parsed_sources_dir=args.parsed_sources_dir,
        )
    )
    sys.stdout.write(
        f"word-relations complete in {result.elapsed_seconds:.2f}s "
        f"({result.workers} workers):\n"
        f"  inflections:        {result.inflections.rows} -> "
        f"{result.inflections.path}\n"
        f"  proper inflections: {result.proper_name_inflections.rows} -> "
        f"{result.proper_name_inflections.path}\n"
        f"  identity_forms:     {result.identity_forms.rows} -> "
        f"{result.identity_forms.path}\n"
        f"  derivations:        {result.derivations.rows} -> "
        f"{result.derivations.path}\n"
        f"  relations:          {result.relations}\n"
        f"  ambiguous:          {result.ambiguous.rows} -> "
        f"{result.ambiguous.path}\n"
        f"  deferred proper names:  {result.deferred_proper_names.rows} -> "
        f"{result.deferred_proper_names.path}\n"
        f"  deferred archaic:       {result.deferred_archaic.rows} -> "
        f"{result.deferred_archaic.path}\n"
        f"  deferred dialect:       {result.deferred_dialect.rows} -> "
        f"{result.deferred_dialect.path}\n"
        f"  deferred rare:          {result.deferred_rare.rows} -> "
        f"{result.deferred_rare.path}\n"
        f"  deferred polimorf:      "
        f"{result.deferred_polimorf_conflicts.rows} -> "
        f"{result.deferred_polimorf_conflicts.path}\n"
        f"  linguistic morphemes:   {result.linguistic_morphemes.rows} -> "
        f"{result.linguistic_morphemes.path}\n"
        f"  linguistic pos:         {result.linguistic_pos.rows} -> "
        f"{result.linguistic_pos.path}\n"
        f"  linguistic multi-lemma: {result.linguistic_multi_lemma.rows} -> "
        f"{result.linguistic_multi_lemma.path}\n"
        f"  summary:              {result.summary_path}\n"
    )


def cmd_segment_derivations(
    args: SegmentDerivationsArgs | None = None,
) -> None:
    """Run the derivational segmentation stage."""
    args = args or SegmentDerivationsArgs()
    result = segment_derivations(
        DerivationalSegmentationOptions(
            sources_dir=args.sources_dir,
            word_relations_dir=args.word_relations_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"segment-derivations complete in {result.elapsed_seconds:.2f}s:\n"
        f"  words:      {result.prefix_words} prefix, "
        f"{result.suffix_words} suffix, "
        f"{result.prefix_suffix_words} prefix+suffix, "
        f"{result.words_with_no_cut} uncut (deferred several cuts: "
        f"{result.words_with_several_cuts}, linguistic ambiguous cuts: "
        f"{result.ambiguous_cuts})\n"
        f"  morphs:     {result.morphs}\n"
        f"  pairs used: {result.segmented}\n"
        f"  linguistic: {result.linguistic}\n"
        f"  -> {result.prefixes_path}\n"
        f"  -> {result.suffixes_path}\n"
        f"  -> {result.prefix_suffix_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_detect_compounds(args: DetectCompoundsArgs | None = None) -> None:
    """Run the compound detection stage."""
    args = args or DetectCompoundsArgs()
    result = detect_compounds(
        CompoundDetectionOptions(
            sources_dir=args.sources_dir,
            derivations_seg_dir=args.derivations_seg_dir,
            word_relations_dir=args.word_relations_dir,
            output_dir=args.output_dir,
            min_stem_length=args.min_stem_length,
            zero_interfix=args.zero_interfix,
        )
    )
    sys.stdout.write(
        f"detect-compounds complete in {result.elapsed_seconds:.2f}s:\n"
        f"  words: {result.words}\n"
        f"  compounds: {result.compounds}\n"
        f"  -> {result.words_path}\n"
        f"  -> {result.compounds_o_path}\n"
        f"  -> {result.compounds_other_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_segment_inflections(
    args: SegmentInflectionsArgs | None = None,
) -> None:
    """Run the inflectional segmentation stage."""
    args = args or SegmentInflectionsArgs()
    result = segment_inflections(
        InflectionalSegmentationOptions(
            sources_dir=args.sources_dir,
            word_relations_dir=args.word_relations_dir,
            derivations_seg_dir=args.derivations_seg_dir,
            compounds_dir=args.compounds_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"segment-inflections complete in {result.elapsed_seconds:.2f}s:\n"
        f"  clean rows:   {result.clean_rows} "
        f"(proper: {result.proper_clean_rows}, "
        f"citation: {result.citation_rows}, "
        f"prefixed: {result.prefixed_rows}, "
        f"separated: {result.separated_rows}, "
        f"clitic: {result.clitic_rows}, "
        f"zero-ending: {result.zero_ending_rows})\n"
        f"  propagated:   {result.propagated_rows} -> "
        f"{result.propagated_path}\n"
        f"  adverbs:      {result.adverb_rows} -> {result.adverbs_path}\n"
        f"  uninflected:  {result.uninflected_rows} -> "
        f"{result.uninflected_path}\n"
        f"  morphs:       prefixes={result.prefixes}, "
        f"clitics={result.clitics}, "
        f"separators={result.separators}, "
        f"stems={result.unique_stems}, endings={result.unique_endings}\n"
        f"  deferred:     non_alphabetic={result.non_alpha_rows} -> "
        f"{result.non_alpha_path}\n"
        f"  removed:      urls={result.removed_url_rows} -> "
        f"{result.removed_urls_path}\n"
        f"  linguistic:   {result.linguistic} -> {result.alternations_path}\n"
        f"  -> {result.segmentations_path}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_morph_inventory(args: MorphInventoryArgs | None = None) -> None:
    """Run Stage 04: build the morph inventory."""
    args = args or MorphInventoryArgs()
    result = build_morph_inventory(
        MorphInventoryOptions(
            sources_dir=args.sources_dir,
            base_lemmas_dir=args.base_lemmas_dir,
            word_relations_dir=args.word_relations_dir,
            derivations_seg_dir=args.derivations_seg_dir,
            compounds_dir=args.compounds_dir,
            inflections_seg_dir=args.inflections_seg_dir,
            parsed_sources_dir=None
            if args.without_manual_segmentations
            else args.parsed_sources_dir,
            output_dir=args.output_dir,
        )
    )
    sys.stdout.write(
        f"morph-inventory complete in {result.elapsed_seconds:.2f}s:\n"
        f"  word_morphs: {result.word_rows} rows "
        f"({result.unique_words} unique words, "
        f"{result.dual_analysis_words} dual-analysis) -> "
        f"{result.word_morphs_path}\n"
        f"  morphs:      prefixes={result.prefixes}, "
        f"suffixes={result.suffixes}, interfixes={result.interfixes}, "
        f"separators={result.separators}, clitics={result.clitics}, "
        f"endings={result.endings}, stems={result.stems}, "
        f"multi_role={result.multi_role_morphs}\n"
        f"Summary -> {result.summary_path}\n"
    )


def cmd_run(
    args: RunArgs | None = None,
    selection: ConfigSelection | None = None,
) -> None:
    """Run the whole pipeline, or a range of its stages."""
    args = args or RunArgs()
    result = run_pipeline(
        PipelineOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            stages_dir=args.stages_dir,
            workers=args.workers,
            from_stage=args.from_stage,
            to_stage=args.to_stage,
            source_ids=chosen_sources(selection),
        )
    )
    for stage, stage_result in result.stages.items():
        sys.stdout.write(
            f"Stage {stage}: {stage_result.elapsed_seconds:.2f}s -> "
            f"{stage_result.summary_path}\n"
        )
    sys.stdout.write(f"Pipeline complete in {result.elapsed_seconds:.2f}s\n")
