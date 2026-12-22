"""Object writer sharing the relation-tables write context."""

from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    TableInfo,
    TsvSampling,
    sample_path_of,
    write_tsv_summary,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    format_flags,
    format_sources,
)
from polmorfex.pipeline.relation_tables.constants import (
    INFLECTION_FLAG_COLUMNS,
)
from polmorfex.pipeline.relation_tables.functions import (
    format_deriv_meta,
    per_source,
    write_inflection_files,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_partition import (
        DeferredRow,
        PartitionedRelations,
    )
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

    def queued_inflections(
        self,
        queue_dir: Path,
        name: str,
        description: str,
        pairs: dict[Pair, int],
        sampling: TsvSampling,
    ) -> WrittenTable:
        """Write a queued inflection file and describe it."""
        info, summary = write_inflection_files(
            queue_dir / f"{name}.tsv",
            pairs,
            sampling,
            queue_dir.parent,
        )
        count_key = (
            "deferred_count" if queue_dir.name == "deferred" else "rows"
        )
        return info, {
            **summary,
            "name": name,
            "description": description,
            "file": summary["path"],
            count_key: info.rows,
            "unique_words": len({word for word, _ in pairs}),
            "per_source": per_source(pairs.values()),
        }

    def conflict_file(
        self,
        queue_dir: Path,
        name: str,
        description: str,
        conflict_rows: list[DeferredRow],
        sampling: TsvSampling,
    ) -> WrittenTable:
        """Write a queue file of the deferred conflicting rows."""
        queue_dir.mkdir(parents=True, exist_ok=True)
        subdir = queue_dir.name
        out_path = queue_dir / f"{name}.tsv"
        columns = [
            "word",
            "base_lemma",
            "origin_table",
            "morpheme",
            "affix_type",
            "source_pos",
            "target_pos",
            "inflection_sources",
            "derivation_sources",
        ]
        summary = write_tsv_summary(
            queue_dir.parent,
            out_path,
            columns,
            (
                "\t".join(
                    (
                        *row.pair,
                        row.origin,
                        format_deriv_meta(row.metas),
                        format_sources(row.inflection_mask),
                        format_sources(row.derivation_mask),
                    )
                )
                for row in sorted(conflict_rows, key=lambda row: row.pair)
            ),
            sampling,
        )
        by_origin = Counter(row.origin for row in conflict_rows)
        info = TableInfo.from_file(out_path, len(conflict_rows))
        count_key = "deferred_count" if subdir == "deferred" else "rows"
        return info, {
            "name": name,
            "description": description,
            **summary,
            "file": summary["path"],
            count_key: info.rows,
            "by_origin_table": {
                "derivations": by_origin["derivations"],
                "ambiguous": by_origin["ambiguous"],
            },
        }
