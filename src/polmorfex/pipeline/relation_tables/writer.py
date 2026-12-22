"""Object writer sharing the relation-tables write context."""

from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    TableInfo,
    TsvSampling,
    sample_path_of,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    format_flags,
)
from polmorfex.pipeline.relation_tables.constants import (
    INFLECTION_FLAG_COLUMNS,
)
from polmorfex.pipeline.relation_tables.functions import (
    per_source,
    write_inflection_files,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_partition import PartitionedRelations
    from polmorfex.pipeline.relation_tables.data_classes import (
        PairAnnotations,
    )
    from polmorfex.pipeline.types import WrittenTable
    from polmorfex.pipeline.word_relations import WordRelationsOptions


@dataclass(slots=True)
class RelationTablesWriter:
    """Shared write context for the relation tables."""

    opts: WordRelationsOptions
    annotations: PairAnnotations
    public_sources: int

    def active_inflections(
        self,
        data_path: Path,
        pairs: dict[Pair, int],
        modulus: int,
    ) -> WrittenTable:
        """Write the table of active inflections."""
        info, summary = write_inflection_files(
            data_path,
            pairs,
            TsvSampling(self.public_sources, modulus),
            data_path.parent,
            self.annotations,
        )
        summary["per_source"] = per_source(pairs.values())
        return info, summary

    def identity_forms(
        self,
        part: PartitionedRelations,
        modulus: int,
    ) -> WrittenTable:
        """Write the table of identity forms."""
        output_dir = self.opts.output_dir
        path = output_dir / "identity_forms.tsv"
        forms = part.identity_forms
        columns = [
            "word",
            *INFLECTION_FLAG_COLUMNS,
            "pos",
            "nkjp1m_freq",
            "tags",
        ]
        with ExitStack() as stack:
            table = SampledTsvWriter(
                stack,
                (path, sample_path_of(path)),
                columns,
                public_sources=self.public_sources,
                compact=("word",),
            )
            for word, mask in sorted(forms.items()):
                table.write(
                    (
                        word,
                        *format_flags(mask, INFLECTION_SOURCES).split("\t"),
                        part.identity_pos.get(word, ""),
                        *self.annotations.cells_for((word, word)),
                    ),
                    sampled=in_canary_sample(word, modulus),
                )
        info = TableInfo.from_file(path, table.rows)
        related = len(forms.keys() & part.related_words())
        return info, {
            **table.summary(output_dir),
            "isolated_without_other_relations": info.rows - related,
            "also_in_relations": related,
            "per_source": per_source(forms.values()),
        }
