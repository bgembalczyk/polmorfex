"""The ``CompoundPaths`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import prepare_output_dir
from polmorfex.core.paths import COMPOUNDS_O_FILENAME

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.compound_detection.dataclasses import (
        CompoundDetectionOptions,
    )


@dataclass(frozen=True, slots=True)
class CompoundPaths:
    """Output paths prepared for the compound detection tables."""

    out: Path
    words_path: Path
    summary_path: Path
    compounds_o_path: Path
    compounds_other_path: Path

    @classmethod
    def prepare(cls, opts: CompoundDetectionOptions) -> CompoundPaths:
        """Prepare output directories and return paths."""
        out = opts.output_dir
        summary_path = prepare_output_dir(out)
        paths = cls(
            out=out,
            words_path=out / "words.tsv",
            summary_path=summary_path,
            compounds_o_path=out / COMPOUNDS_O_FILENAME,
            compounds_other_path=out / "deferred" / "compounds_other.tsv",
        )
        # Clean up existing files
        (out / "compounds.tsv").unlink(missing_ok=True)
        (out / "compounds_other.tsv").unlink(missing_ok=True)
        return paths
