"""Stream JSON Lines records and their public sample."""

import json
from typing import TYPE_CHECKING, override

from polmorfex.core.io.functions import thinning_hash
from polmorfex.core.io.sampled_line_writer import SampledLineWriter

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from contextlib import ExitStack
    from pathlib import Path


def json_text(value: object) -> str:
    """Serialize a native value as compact, valid JSON."""
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
        allow_nan=False,
    )


class SampledJsonlWriter(SampledLineWriter):
    """Write objects with stable content-based sampling.

    The full file keeps one compact object per line, which Stage 00b
    reads; the sample holds the same objects indented, one after
    another.
    """

    def __init__(
        self,
        stack: ExitStack,
        paths: tuple[Path, Path],
        columns: Sequence[str],
        json_columns: Sequence[str] = (),
    ) -> None:
        """Open JSONL files and remember structured fields."""
        sample_columns = (
            columns if "sources" in columns else (*columns, "sources")
        )
        super().__init__(stack, paths, columns, sample_columns)
        self.json_columns = list(json_columns)

    @override
    def render_line(self, line: str) -> str:
        """Indent the compact JSON object of ``line``."""
        return (
            json.dumps(
                json.loads(line),
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
            + "\n"
        )

    def set_columns(
        self, columns: Sequence[str], json_columns: Sequence[str]
    ) -> None:
        """Record a schema discovered while streaming JSON objects."""
        self.columns = list(columns)
        self.sample_columns = list(
            columns if "sources" in columns else (*columns, "sources")
        )
        self.json_columns = list(json_columns)

    def write(
        self,
        record: Mapping[str, object],
        *,
        public: bool,
        sampled: bool,
        key: str | None = None,
    ) -> None:
        """Write one native object and sample it when permitted.

        ``sampled`` says whether the word of the record is in the
        canary sample, and ``key`` is the word that orders the sample
        when it is cut; both default to the whole line.
        """
        line = json_text(dict(record)) + "\n"
        self._emit_line(
            line,
            sampled=public and sampled,
            public_line=lambda: (
                json_text({"sources": record["dataset"], **record}) + "\n"
                if public
                else None
            ),
            key_hash=lambda: (
                thinning_hash(key)
                if key is not None
                else self._line_hash(line)
            ),
        )

    @override
    def summary(self, root: Path) -> dict[str, object]:
        """Describe files and fields that Stage 00b encodes as JSON."""
        summary = super().summary(root)
        summary["json_columns"] = self.json_columns
        return summary
