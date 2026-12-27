"""Bind every stage function to the shared run options."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    MERGED_SOURCES_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
)
from polmorfex.pipeline.merged_sources import (
    MergedSources,
    MergedSourcesOptions,
)
from polmorfex.pipeline.parsed_sources import (
    ParsedSources,
    ParsedSourcesOptions,
)
from polmorfex.pipeline.raw_sources import (
    RawSources,
    RawSourcesOptions,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from polmorfex.pipeline.runner.dataclasses import PipelineOptions
    from polmorfex.pipeline.runner.protocols import StageTask

    StageBuilder = Callable[["StagePaths", PipelineOptions], StageTask]


@dataclass(frozen=True, slots=True)
class StagePaths:
    """Output directories of every stage under the run's stages dir."""

    raw_sources_dir: Path
    source_words_dir: Path
    parsed_sources_dir: Path
    merged_sources_dir: Path

    @classmethod
    def of(cls, stages_dir: Path) -> StagePaths:
        """Derive every stage output directory from the stages dir."""
        return cls(
            raw_sources_dir=stages_dir / RAW_SOURCES_DIRNAME,
            source_words_dir=stages_dir / SOURCE_WORDS_DIRNAME,
            parsed_sources_dir=stages_dir / PARSED_SOURCES_DIRNAME,
            merged_sources_dir=stages_dir / MERGED_SOURCES_DIRNAME,
        )

    def raw_sources_task(self, opts: PipelineOptions) -> StageTask:
        """Bind stage 00a: export raw source files."""
        return partial(
            RawSources.export,
            RawSourcesOptions(
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=self.raw_sources_dir,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        )

    def source_words_task(self, opts: PipelineOptions) -> StageTask:
        """Bind stage 00b: export per-source word lists."""
        return partial(
            SourceWords.export,
            SourceWordsOptions(
                sources_dir=opts.sources_dir,
                raw_dir=self.raw_sources_dir,
                output_dir=self.source_words_dir,
                workers=opts.workers,
            ),
        )

    def parsed_sources_task(self, opts: PipelineOptions) -> StageTask:
        """Bind stage 00c: parse downloaded source files."""
        return partial(
            ParsedSources.parse,
            ParsedSourcesOptions(
                sources_dir=opts.sources_dir,
                source_words_dir=self.source_words_dir,
                output_dir=self.parsed_sources_dir,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        )

    def merged_sources_task(self, opts: PipelineOptions) -> StageTask:
        """Bind stage 00d: merge Stage 00c tables by type."""
        return partial(
            MergedSources.merge,
            MergedSourcesOptions(
                sources_dir=opts.sources_dir,
                parsed_sources_dir=self.parsed_sources_dir,
                output_dir=self.merged_sources_dir,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        )


BUILDERS: dict[str, StageBuilder] = {
    "00a": StagePaths.raw_sources_task,
    "00b": StagePaths.source_words_task,
    "00c": StagePaths.parsed_sources_task,
    "00d": StagePaths.merged_sources_task,
}
