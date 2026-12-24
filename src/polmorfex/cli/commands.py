"""Handlers of the ``polmorfex`` command-line subcommands."""

import sys

from polmorfex.cli.options import RunArgs
from polmorfex.pipeline import (
    PipelineOptions,
    run_pipeline,
)


def cmd_run(
    args: RunArgs | None = None,
) -> None:
    """Run the whole pipeline, or a range of its stages."""
    args = args or RunArgs()
    stages, elapsed = run_pipeline(
        PipelineOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            stages_dir=args.stages_dir,
            workers=args.workers,
            from_stage=args.from_stage,
            to_stage=args.to_stage,
        )
    )
    for stage, stage_result in stages.items():
        sys.stdout.write(
            f"Stage {stage}: {stage_result.elapsed_seconds:.2f}s -> "
            f"{stage_result.summary_path}\n"
        )
    sys.stdout.write(f"Pipeline complete in {elapsed:.2f}s\n")
