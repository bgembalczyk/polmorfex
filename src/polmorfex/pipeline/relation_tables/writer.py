"""Object writer sharing the relation-tables write context."""

from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass, field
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
from polmorfex.pipeline.relation_tables import functions
from polmorfex.pipeline.relation_tables.constants import (
    INFLECTION_FLAG_COLUMNS,
)
from polmorfex.pipeline.relation_tables.functions import (
    format_deriv_meta,
    pair_sampling,
    per_source,
    write_inflection_files,
)
from polmorfex.pipeline.relation_tables.written_relation_tables import (
    WrittenRelationTables,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_partition import (
        DeferredRow,
        PartitionedRelations,
    )
    from polmorfex.pipeline.relation_tables.pair_annotations import (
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
    # Tables written so far, keyed as in ``WrittenRelationTables``.
    written: dict[str, WrittenTable] = field(default_factory=dict)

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

    @staticmethod
    def queued_inflections(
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

    @staticmethod
    def conflict_file(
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

    def write_linguistic_queues(self, part: PartitionedRelations) -> None:
        """Write queues needing linguistic knowledge to resolve."""
        linguistic_dir = self.opts.output_dir / "linguistic"
        derivation_sampling = pair_sampling(
            self.public_sources, self.opts.derivation_sample_modulus
        )
        self.written["linguistic_morphemes"] = self.conflict_file(
            linguistic_dir,
            "conflicting_morphemes",
            (
                "Pairs with multiple conflicting morpheme or affix_type "
                "annotations in derivational sources requiring linguistic "
                "knowledge (alternations or suffix-boundary rules)."
            ),
            part.deferred_morph,
            derivation_sampling,
        )
        self.written["linguistic_pos"] = self.conflict_file(
            linguistic_dir,
            "conflicting_pos",
            (
                "Pairs with matching morpheme and affix_type whose POS "
                "remains genuinely multi-categorical in SGJP/PoliMorf, "
                "requiring linguistic disambiguation."
            ),
            part.deferred_pos,
            derivation_sampling,
        )
        self.written["linguistic_multi_lemma"] = self.queued_inflections(
            linguistic_dir,
            "multi_lemma_inflections",
            (
                "Remaining contemporary common-word non-identity "
                "inflectional pairs whose word maps to more than one "
                "base_lemma (homographs requiring linguistic context)."
            ),
            part.deferred_multi_lemma_infl,
            pair_sampling(
                self.public_sources, self.opts.multi_lemma_sample_modulus
            ),
        )

    def write_deferred_queues(self, part: PartitionedRelations) -> None:
        """Write the queues of clean categories set aside for later."""
        deferred_dir = self.opts.output_dir / "deferred"
        self.written["deferred_proper_names"] = self.queued_inflections(
            deferred_dir,
            "proper_name_inflections",
            (
                "Multi-lemma or common-word-colliding proper-name "
                "inflectional pairs set aside from active proper-name "
                "inflections."
            ),
            part.deferred_proper_name_infl,
            pair_sampling(
                self.public_sources, self.opts.proper_name_sample_modulus
            ),
        )
        self.written["deferred_archaic"] = self.queued_inflections(
            deferred_dir,
            "archaic_inflections",
            (
                "Historical KORBA-only pairs and multi-lemma inflectional "
                "pairs marked exclusively with archaic/obsolete Morfeusz "
                "qualifiers (daw., przest., arch., niezal.) conflicting "
                "with a contemporary lemma."
            ),
            part.deferred_archaic_infl,
            pair_sampling(
                self.public_sources, self.opts.archaic_sample_modulus
            ),
        )
        self.written["deferred_dialect"] = self.queued_inflections(
            deferred_dir,
            "dialect_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "dialectal/regional Morfeusz qualifiers (gwar., indyw., "
                "reg.) conflicting with a contemporary lemma."
            ),
            part.deferred_dialect_infl,
            pair_sampling(
                self.public_sources, self.opts.dialect_sample_modulus
            ),
        )
        self.written["deferred_rare"] = self.queued_inflections(
            deferred_dir,
            "rare_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "rare/historical Morfeusz qualifiers (rzad., hist.) "
                "conflicting with a contemporary lemma."
            ),
            part.deferred_rare_infl,
            pair_sampling(self.public_sources, self.opts.rare_sample_modulus),
        )
        self.written["deferred_polimorf_conflicts"] = self.queued_inflections(
            deferred_dir,
            "polimorf_only_conflict",
            (
                "PoliMorf-only inflectional pairs conflicting with "
                "SGJP on the same word, set aside for later review."
            ),
            part.deferred_polimorf_conflicts,
            pair_sampling(
                self.public_sources,
                self.opts.polimorf_conflict_sample_modulus,
            ),
        )

    def write_active_tables(self, part: PartitionedRelations) -> None:
        """Write the disjoint tables of the active relations."""
        out = self.opts.output_dir
        self.written["inflections"] = self.active_inflections(
            out / "inflections.tsv",
            part.inflections,
            self.opts.inflection_sample_modulus,
        )
        self.written["proper_name_inflections"] = self.active_inflections(
            out / "proper_name_inflections.tsv",
            part.proper_name_inflections,
            self.opts.proper_name_sample_modulus,
        )
        self.written["identity_forms"] = self.identity_forms(
            part,
            self.opts.identity_sample_modulus,
        )
        self.written["derivations"] = functions.write_derivations_table(
            out,
            part.derivations,
            self.opts.derivation_sample_modulus,
            self.public_sources,
        )
        self.written["ambiguous"] = functions.write_ambiguous_table(
            out,
            part.ambiguous,
            self.opts.ambiguous_sample_modulus,
            self.public_sources,
        )

    def finish(self, part: PartitionedRelations) -> WrittenRelationTables:
        """Write every queue and table, then build the result."""
        # Same order as the former write_relation_tables sequence:
        # linguistic queues, deferred queues, then the active tables.
        self.write_linguistic_queues(part)
        self.write_deferred_queues(part)
        self.write_active_tables(part)
        return WrittenRelationTables(**self.written)
