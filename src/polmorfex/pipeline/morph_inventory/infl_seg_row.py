"""The ``InflSegRow`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import read_columns, read_tsv_header
from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.pipeline.constants import (
    ANALYSIS_INFLECTION,
    ANALYSIS_PROPER_INFLECTION,
)
from polmorfex.pipeline.morph_stats import MorphPiece, clip_spans

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.morph_inventory.upstream_context import (
        UpstreamContext,
    )


@dataclass(frozen=True, slots=True)
class InflSegRow:
    """One row of an inflectional segmentation table."""

    word: str
    lemma: str
    prefix: str
    stem: str
    separator: str
    ending: str
    clitics_col: str

    @classmethod
    def from_table(cls, path: Path) -> Iterator[InflSegRow]:
        """Yield the rows of an inflectional segmentation table.

        Older tables may lack the ``clitics`` column; their rows
        get an empty clitics field.
        """
        has_clitics = "clitics" in read_tsv_header(path)
        base_cols = (
            "word",
            "base_lemma",
            "prefix",
            "stem",
            "separator",
            "ending",
        )
        columns: tuple[str, ...] = (
            (*base_cols, "clitics") if has_clitics else base_cols
        )
        for row in read_columns(path, columns):
            yield cls(
                word=row[0],
                lemma=row[1],
                prefix=row[2],
                stem=row[3],
                separator=row[4],
                ending=row[5],
                clitics_col=row[6] if has_clitics else "",
            )

    def assemble_pieces(
        self,
        ctx: UpstreamContext,
        *,
        proper: bool,
    ) -> tuple[tuple[MorphPiece, ...], str]:
        """Build this row's morph pieces and the analysis source.

        Uses the ``clip_spans`` helper and the context's
        ``classify_propagated`` method. Keeps proper-name pieces
        and the propagated, clipped ranges.
        """
        pieces: list[MorphPiece] = []
        if self.prefix:
            pieces.append(
                MorphPiece(
                    morph=self.prefix, role="prefix", origin="inflectional"
                )
            )
        if proper:
            pieces.append(MorphPiece(morph=self.stem, role="stem"))
            analysis_source = ANALYSIS_PROPER_INFLECTION
        else:
            spans = ctx.lemma_spans.get(self.lemma)
            if spans is not None:
                clipped = clip_spans(self.stem, spans, propagated=True)
                analysis_source = ctx.classify_propagated(clipped, self.lemma)
                pieces.extend(clipped)
            else:
                pieces.append(MorphPiece(morph=self.stem, role="stem"))
                analysis_source = ANALYSIS_INFLECTION
        if self.separator:
            pieces.append(MorphPiece(morph=self.separator, role="separator"))
        if self.ending:
            pieces.append(MorphPiece(morph=self.ending, role="ending"))
        if self.clitics_col:
            pieces.extend(
                MorphPiece(morph=clitic, role="clitic")
                for clitic in self.clitics_col.split(MORPH_SEPARATOR)
                if clitic
            )
        return tuple(pieces), analysis_source
