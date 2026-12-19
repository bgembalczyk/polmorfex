"""Functions of the ``relation_tables`` stage."""

from collections import Counter
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.core.io import (
    SampledTsvWriter,
    TableInfo,
    TsvSampling,
    sample_path_of,
    table_info,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.paths import (
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.core.sampling import (
    in_canary_sample,
    in_pair_sample,
)
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    format_flags,
    format_sources,
    source_names,
)
from polmorfex.pipeline.relation_partition import collect_related_words
from polmorfex.sources import compute_sha256

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from polmorfex.core.morphology import Pair
    from polmorfex.pipeline.relation_partition import (
        DeferredRow,
        DerivMeta,
        PartitionedRelations,
    )
    from polmorfex.pipeline.relation_tables.data_classes import (
        PairAnnotations,
    )
    from polmorfex.pipeline.relations import Relations
    from polmorfex.pipeline.types import WrittenTable
    from polmorfex.pipeline.word_relations import WordRelationsOptions
from polmorfex.pipeline.relation_tables.constants import (
    ACTIVE_INFLECTION_COLUMNS,
    DERIVATION_COLUMNS,
    INFLECTION_COLUMNS,
    INFLECTION_FLAG_COLUMNS,
)
from polmorfex.pipeline.relation_tables.data_classes import (
    WrittenRelationTables,
)


def format_deriv_meta(metas: set[DerivMeta]) -> str:
    """Return the four annotation columns, tab-separated."""
    columns = zip(*sorted(metas), strict=True)
    return "\t".join(",".join(dict.fromkeys(column)) for column in columns)


def per_source(masks: Iterable[int]) -> dict[str, int]:
    """Count the masks of each inflection source."""
    counts: Counter[str] = Counter()
    for mask in masks:
        counts.update(source_names(mask))
    return {
        source.source_id: counts[source.source_id]
        for source in INFLECTION_SOURCES
    }


def write_inflection_files(
    data_path: Path,
    pairs: dict[Pair, int],
    sampling: TsvSampling,
    root: Path,
    annotations: PairAnnotations | None = None,
) -> tuple[TableInfo, dict[str, object]]:
    """Write an inflection table and return its summary."""
    columns = (
        INFLECTION_COLUMNS
        if annotations is None
        else ACTIVE_INFLECTION_COLUMNS
    )
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (data_path, sample_path_of(data_path)),
            columns,
            public_sources=sampling.public_sources,
            compact=("word", "base_lemma"),
        )
        for pair, mask in sorted(pairs.items()):
            values = (
                *pair,
                *format_flags(mask, INFLECTION_SOURCES).split("\t"),
            )
            if annotations is not None:
                values += (
                    str(annotations.nkjp_freq.get(pair, 0)),
                    annotations.tags.get(pair, EMPTY_CELL),
                )
            table.write(
                values, sampled=in_pair_sample(*pair, sampling.modulus)
            )
    return table_info(data_path, table.rows), table.summary(root)


def write_active_inflections_table(
    data_path: Path,
    pairs: dict[Pair, int],
    modulus: int,
    annotations: PairAnnotations,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    """Write the table of active inflections."""
    info, summary = write_inflection_files(
        data_path,
        pairs,
        TsvSampling(public_sources, modulus, key_columns=2),
        data_path.parent,
        annotations,
    )
    summary["per_source"] = per_source(pairs.values())
    return info, summary


def write_queued_inflections_file(
    queue_dir: Path,
    name: str,
    description: str,
    pairs: dict[Pair, int],
    sampling: TsvSampling,
) -> tuple[TableInfo, dict[str, object]]:
    """Write a queued inflection file and describe it."""
    info, summary = write_inflection_files(
        queue_dir / f"{name}.tsv",
        pairs,
        sampling,
        queue_dir.parent,
    )
    count_key = "deferred_count" if queue_dir.name == "deferred" else "rows"
    return info, {
        **summary,
        "name": name,
        "description": description,
        "file": summary["path"],
        count_key: info.rows,
        "unique_words": len({word for word, _ in pairs}),
        "per_source": per_source(pairs.values()),
    }


def write_identity_forms_table(
    output_dir: Path,
    part: PartitionedRelations,
    modulus: int,
    annotations: PairAnnotations,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    """Write the table of identity forms."""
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
            public_sources=public_sources,
            compact=("word",),
        )
        for word, mask in sorted(forms.items()):
            table.write(
                (
                    word,
                    *format_flags(mask, INFLECTION_SOURCES).split("\t"),
                    part.identity_pos.get(word, ""),
                    str(annotations.nkjp_freq.get((word, word), 0)),
                    annotations.tags.get((word, word), EMPTY_CELL),
                ),
                sampled=in_canary_sample(word, modulus),
            )
    info = table_info(path, table.rows)
    related = len(forms.keys() & collect_related_words(part))
    return info, {
        **table.summary(output_dir),
        "isolated_without_other_relations": info.rows - related,
        "also_in_relations": related,
        "per_source": per_source(forms.values()),
    }


def write_derivations_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, set[DerivMeta]]],
    modulus: int,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    """Write the table of derivations."""
    rows = [
        "\t".join((*pair, format_deriv_meta(metas), format_sources(mask)))
        for pair, (mask, metas) in sorted(pairs.items())
    ]
    columns = [*DERIVATION_COLUMNS, "sources"]
    path = output_dir / "derivations.tsv"
    summary = write_tsv_summary(
        output_dir,
        path,
        columns,
        rows,
        TsvSampling(public_sources, modulus, key_columns=2),
    )
    return table_info(path, len(rows)), summary


def write_ambiguous_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, int, set[DerivMeta]]],
    modulus: int,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    """Write the table of ambiguous inflection-derivation pairs."""
    rows = [
        "\t".join(
            (
                *pair,
                format_deriv_meta(metas),
                format_sources(inflection_mask),
                format_sources(derivation_mask),
            )
        )
        for pair, (inflection_mask, derivation_mask, metas) in sorted(
            pairs.items()
        )
    ]
    columns = [
        *DERIVATION_COLUMNS,
        "inflection_sources",
        "derivation_sources",
    ]
    path = output_dir / "ambiguous.tsv"
    summary = write_tsv_summary(
        output_dir,
        path,
        columns,
        rows,
        TsvSampling(public_sources, modulus, key_columns=2),
    )
    return table_info(path, len(rows)), summary


def write_conflict_file(
    queue_dir: Path,
    name: str,
    description: str,
    conflict_rows: list[DeferredRow],
    sampling: TsvSampling,
) -> tuple[TableInfo, dict[str, object]]:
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
    info = table_info(out_path, len(conflict_rows))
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


def pair_sampling(public_sources: int, modulus: int) -> TsvSampling:
    """Sample a queue by its word and lemma."""
    return TsvSampling(public_sources, modulus, key_columns=2)


def write_linguistic_queues(
    opts: WordRelationsOptions,
    part: PartitionedRelations,
    public_sources: int,
) -> dict[str, WrittenTable]:
    """Write the queues that need linguistic knowledge to resolve."""
    linguistic_dir = opts.output_dir / "linguistic"
    derivation_sampling = pair_sampling(
        public_sources, opts.derivation_sample_modulus
    )
    return {
        "linguistic_morphemes": write_conflict_file(
            linguistic_dir,
            "conflicting_morphemes",
            (
                "Pairs with multiple conflicting morpheme or affix_type "
                "annotations in derivational sources requiring linguistic "
                "knowledge (alternations or suffix-boundary rules)."
            ),
            part.deferred_morph,
            derivation_sampling,
        ),
        "linguistic_pos": write_conflict_file(
            linguistic_dir,
            "conflicting_pos",
            (
                "Pairs with matching morpheme and affix_type whose POS "
                "remains genuinely multi-categorical in SGJP/PoliMorf, "
                "requiring linguistic disambiguation."
            ),
            part.deferred_pos,
            derivation_sampling,
        ),
        "linguistic_multi_lemma": write_queued_inflections_file(
            linguistic_dir,
            "multi_lemma_inflections",
            (
                "Remaining contemporary common-word non-identity inflectional "
                "pairs whose word maps to more than one base_lemma "
                "(homographs requiring linguistic context)."
            ),
            part.deferred_multi_lemma_infl,
            pair_sampling(public_sources, opts.multi_lemma_sample_modulus),
        ),
    }


def write_deferred_queues(
    opts: WordRelationsOptions,
    part: PartitionedRelations,
    public_sources: int,
) -> dict[str, WrittenTable]:
    """Write the queues of clean categories set aside for later."""
    deferred_dir = opts.output_dir / "deferred"
    return {
        "deferred_proper_names": write_queued_inflections_file(
            deferred_dir,
            "proper_name_inflections",
            (
                "Multi-lemma or common-word-colliding proper-name "
                "inflectional pairs set aside from active proper-name "
                "inflections."
            ),
            part.deferred_proper_name_infl,
            pair_sampling(public_sources, opts.proper_name_sample_modulus),
        ),
        "deferred_archaic": write_queued_inflections_file(
            deferred_dir,
            "archaic_inflections",
            (
                "Historical KORBA-only pairs and multi-lemma inflectional "
                "pairs marked exclusively with archaic/obsolete Morfeusz "
                "qualifiers (daw., przest., arch., niezal.) conflicting "
                "with a contemporary lemma."
            ),
            part.deferred_archaic_infl,
            pair_sampling(public_sources, opts.archaic_sample_modulus),
        ),
        "deferred_dialect": write_queued_inflections_file(
            deferred_dir,
            "dialect_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "dialectal/regional Morfeusz qualifiers (gwar., indyw., "
                "reg.) conflicting with a contemporary lemma."
            ),
            part.deferred_dialect_infl,
            pair_sampling(public_sources, opts.dialect_sample_modulus),
        ),
        "deferred_rare": write_queued_inflections_file(
            deferred_dir,
            "rare_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "rare/historical Morfeusz qualifiers (rzad., hist.) "
                "conflicting with a contemporary lemma."
            ),
            part.deferred_rare_infl,
            pair_sampling(public_sources, opts.rare_sample_modulus),
        ),
        "deferred_polimorf_conflicts": write_queued_inflections_file(
            deferred_dir,
            "polimorf_only_conflict",
            (
                "PoliMorf-only inflectional pairs conflicting with SGJP on "
                "the same word, set aside for later review."
            ),
            part.deferred_polimorf_conflicts,
            pair_sampling(
                public_sources, opts.polimorf_conflict_sample_modulus
            ),
        ),
    }


def write_active_tables(
    opts: WordRelationsOptions,
    part: PartitionedRelations,
    annotations: PairAnnotations,
    public_sources: int,
) -> dict[str, WrittenTable]:
    """Write the disjoint tables of the active relations."""
    out = opts.output_dir
    return {
        "inflections": write_active_inflections_table(
            out / "inflections.tsv",
            part.inflections,
            opts.inflection_sample_modulus,
            annotations,
            public_sources,
        ),
        "proper_name_inflections": write_active_inflections_table(
            out / "proper_name_inflections.tsv",
            part.proper_name_inflections,
            opts.proper_name_sample_modulus,
            annotations,
            public_sources,
        ),
        "identity_forms": write_identity_forms_table(
            out,
            part,
            opts.identity_sample_modulus,
            annotations,
            public_sources,
        ),
        "derivations": write_derivations_table(
            out,
            part.derivations,
            opts.derivation_sample_modulus,
            public_sources,
        ),
        "ambiguous": write_ambiguous_table(
            out, part.ambiguous, opts.ambiguous_sample_modulus, public_sources
        ),
    }


def write_relation_tables(
    opts: WordRelationsOptions,
    part: PartitionedRelations,
    annotations: PairAnnotations,
    public_sources: int,
) -> WrittenRelationTables:
    """Write every table, deferred queue, and linguistic queue."""
    return WrittenRelationTables(
        **write_linguistic_queues(opts, part, public_sources),
        **write_deferred_queues(opts, part, public_sources),
        **write_active_tables(opts, part, annotations, public_sources),
    )


def write_relations_summary(
    summary_path: Path,
    upstream: tuple[Path, int],
    written: WrittenRelationTables,
    rule_summaries: list[dict[str, object]],
    extras: tuple[dict[str, object], Relations],
) -> None:
    """Write ``SUMMARY.yaml`` describing the written tables."""
    stage01_path, lemma_count = upstream
    wfn_summary, relations = extras
    summary = {
        "stage": WORD_RELATIONS_DIRNAME,
        "case_normalization": "lowercase",
        "description": (
            "Disjoint relational pair tables derived from Stage 01 base "
            "lemmas: unambiguous non-identity inflectional pairs "
            "(inflections.tsv), self-referential identity forms where word "
            "== base_lemma (identity_forms.tsv), pure derivational pairs "
            "(derivations.tsv), and overlapping pairs present in both "
            "inflectional and derivational sources (ambiguous.tsv). "
            "Clean categories set aside for later stages live under "
            "deferred/; conflicts requiring linguistic knowledge live "
            "under linguistic/. relations.tsv lists, apart from those, "
            "every relation found between any two Stage 01 words."
        ),
        "upstream_stage": {
            "stage": WORDS_DIRNAME,
            "file": str(stage01_path),
            "lemmas": lemma_count,
            "sha256": compute_sha256(stage01_path),
        },
        "tables": {
            "inflections": written.inflections[1],
            "proper_name_inflections": written.proper_name_inflections[1],
            "identity_forms": written.identity_forms[1],
            "derivations": written.derivations[1],
            "ambiguous": written.ambiguous[1],
            "relations": relations.table,
        },
        "stats": relations.stats,
        "deferred": {
            "rules": [
                written.deferred_proper_names[1],
                written.deferred_archaic[1],
                written.deferred_dialect[1],
                written.deferred_rare[1],
                written.deferred_polimorf_conflicts[1],
                wfn_summary,
            ],
        },
        "linguistic": {
            "rules": [
                written.linguistic_morphemes[1],
                written.linguistic_pos[1],
                written.linguistic_multi_lemma[1],
            ],
        },
        "filtering": {
            "rules": rule_summaries,
        },
    }
    # Counts only, so the effect of a source shows in Git.
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
