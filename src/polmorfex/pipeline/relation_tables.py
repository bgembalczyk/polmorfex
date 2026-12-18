"""Write the word-relation tables and their SUMMARY.yaml."""

from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    TableInfo,
    TsvSampling,
    table_info,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.morphology import EMPTY_CELL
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
    flag_columns,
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
    from polmorfex.pipeline.relations import Relations
    from polmorfex.pipeline.word_relations import WordRelationsOptions


def _format_deriv_meta(metas: set[DerivMeta]) -> str:
    """Return the four annotation columns, tab-separated."""
    columns = zip(*sorted(metas), strict=True)
    return "\t".join(",".join(dict.fromkeys(column)) for column in columns)


_INFLECTION_FLAG_COLUMNS = flag_columns(INFLECTION_SOURCES)


_INFLECTION_COLUMNS = ["word", "base_lemma", *_INFLECTION_FLAG_COLUMNS]
_ACTIVE_INFLECTION_COLUMNS = [*_INFLECTION_COLUMNS, "nkjp1m_freq", "tags"]


@dataclass(frozen=True, slots=True)
class PairAnnotations:
    """Per-pair NKJP1M token frequencies and grammatical tags."""

    nkjp_freq: dict[Pair, int]
    tags: dict[Pair, str]


_DERIVATION_COLUMNS = [
    "word",
    "base_lemma",
    "morpheme",
    "affix_type",
    "source_pos",
    "target_pos",
]


def _per_source(masks: Iterable[int]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for mask in masks:
        counts.update(source_names(mask))
    return {
        source.source_id: counts[source.source_id]
        for source in INFLECTION_SOURCES
    }


def _write_inflection_files(
    data_path: Path,
    pairs: dict[Pair, int],
    sampling: TsvSampling,
    root: Path,
    annotations: PairAnnotations | None = None,
) -> tuple[TableInfo, dict[str, object]]:
    columns = (
        _INFLECTION_COLUMNS
        if annotations is None
        else _ACTIVE_INFLECTION_COLUMNS
    )
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (data_path, data_path.with_name(f"sample_{data_path.name}")),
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


def _write_active_inflections_table(
    data_path: Path,
    pairs: dict[Pair, int],
    modulus: int,
    annotations: PairAnnotations,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    info, summary = _write_inflection_files(
        data_path,
        pairs,
        TsvSampling(public_sources, modulus, key_columns=2),
        data_path.parent,
        annotations,
    )
    summary["per_source"] = _per_source(pairs.values())
    return info, summary


def _write_queued_inflections_file(
    queue_dir: Path,
    name: str,
    description: str,
    pairs: dict[Pair, int],
    sampling: TsvSampling,
) -> tuple[TableInfo, dict[str, object]]:
    info, summary = _write_inflection_files(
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
        "per_source": _per_source(pairs.values()),
    }


def _write_identity_forms_table(
    output_dir: Path,
    part: PartitionedRelations,
    modulus: int,
    annotations: PairAnnotations,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    path = output_dir / "identity_forms.tsv"
    forms = part.identity_forms
    columns = [
        "word",
        *_INFLECTION_FLAG_COLUMNS,
        "pos",
        "nkjp1m_freq",
        "tags",
    ]
    with ExitStack() as stack:
        table = SampledTsvWriter(
            stack,
            (path, path.with_name(f"sample_{path.name}")),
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
        "per_source": _per_source(forms.values()),
    }


def _write_derivations_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, set[DerivMeta]]],
    modulus: int,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    rows = [
        "\t".join((*pair, _format_deriv_meta(metas), format_sources(mask)))
        for pair, (mask, metas) in sorted(pairs.items())
    ]
    columns = [*_DERIVATION_COLUMNS, "sources"]
    path = output_dir / "derivations.tsv"
    summary = write_tsv_summary(
        output_dir,
        path,
        columns,
        rows,
        TsvSampling(public_sources, modulus, key_columns=2),
    )
    return table_info(path, len(rows)), summary


def _write_ambiguous_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, int, set[DerivMeta]]],
    modulus: int,
    public_sources: int,
) -> tuple[TableInfo, dict[str, object]]:
    rows = [
        "\t".join(
            (
                *pair,
                _format_deriv_meta(metas),
                format_sources(inflection_mask),
                format_sources(derivation_mask),
            )
        )
        for pair, (inflection_mask, derivation_mask, metas) in sorted(
            pairs.items()
        )
    ]
    columns = [
        *_DERIVATION_COLUMNS,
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


def _write_conflict_file(
    queue_dir: Path,
    name: str,
    description: str,
    conflict_rows: list[DeferredRow],
    sampling: TsvSampling,
) -> tuple[TableInfo, dict[str, object]]:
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
                    _format_deriv_meta(row.metas),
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


@dataclass(frozen=True, slots=True)
class WrittenRelationTables:
    """Table handles and their ``SUMMARY.yaml`` sections."""

    inflections: tuple[TableInfo, dict[str, object]]
    proper_name_inflections: tuple[TableInfo, dict[str, object]]
    identity_forms: tuple[TableInfo, dict[str, object]]
    derivations: tuple[TableInfo, dict[str, object]]
    ambiguous: tuple[TableInfo, dict[str, object]]
    linguistic_morphemes: tuple[TableInfo, dict[str, object]]
    linguistic_pos: tuple[TableInfo, dict[str, object]]
    linguistic_multi_lemma: tuple[TableInfo, dict[str, object]]
    deferred_proper_names: tuple[TableInfo, dict[str, object]]
    deferred_archaic: tuple[TableInfo, dict[str, object]]
    deferred_dialect: tuple[TableInfo, dict[str, object]]
    deferred_rare: tuple[TableInfo, dict[str, object]]
    deferred_polimorf_conflicts: tuple[TableInfo, dict[str, object]]


def write_relation_tables(
    opts: WordRelationsOptions,
    part: PartitionedRelations,
    annotations: PairAnnotations,
    public_sources: int,
) -> WrittenRelationTables:
    """Write every table, deferred queue, and linguistic queue."""
    out = opts.output_dir
    deferred_dir = out / "deferred"
    linguistic_dir = out / "linguistic"
    return WrittenRelationTables(
        linguistic_morphemes=_write_conflict_file(
            linguistic_dir,
            "conflicting_morphemes",
            (
                "Pairs with multiple conflicting morpheme or affix_type "
                "annotations in derivational sources requiring linguistic "
                "knowledge (alternations or suffix-boundary rules)."
            ),
            part.deferred_morph,
            TsvSampling(
                public_sources, opts.derivation_sample_modulus, key_columns=2
            ),
        ),
        linguistic_pos=_write_conflict_file(
            linguistic_dir,
            "conflicting_pos",
            (
                "Pairs with matching morpheme and affix_type whose POS "
                "remains genuinely multi-categorical in SGJP/PoliMorf, "
                "requiring linguistic disambiguation."
            ),
            part.deferred_pos,
            TsvSampling(
                public_sources, opts.derivation_sample_modulus, key_columns=2
            ),
        ),
        linguistic_multi_lemma=_write_queued_inflections_file(
            linguistic_dir,
            "multi_lemma_inflections",
            (
                "Remaining contemporary common-word non-identity inflectional "
                "pairs whose word maps to more than one base_lemma "
                "(homographs requiring linguistic context)."
            ),
            part.deferred_multi_lemma_infl,
            TsvSampling(
                public_sources, opts.multi_lemma_sample_modulus, key_columns=2
            ),
        ),
        deferred_proper_names=_write_queued_inflections_file(
            deferred_dir,
            "proper_name_inflections",
            (
                "Multi-lemma or common-word-colliding proper-name "
                "inflectional pairs set aside from active proper-name "
                "inflections."
            ),
            part.deferred_proper_name_infl,
            TsvSampling(
                public_sources, opts.proper_name_sample_modulus, key_columns=2
            ),
        ),
        deferred_archaic=_write_queued_inflections_file(
            deferred_dir,
            "archaic_inflections",
            (
                "Historical KORBA-only pairs and multi-lemma inflectional "
                "pairs marked exclusively with archaic/obsolete Morfeusz "
                "qualifiers (daw., przest., arch., niezal.) conflicting "
                "with a contemporary lemma."
            ),
            part.deferred_archaic_infl,
            TsvSampling(
                public_sources, opts.archaic_sample_modulus, key_columns=2
            ),
        ),
        deferred_dialect=_write_queued_inflections_file(
            deferred_dir,
            "dialect_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "dialectal/regional Morfeusz qualifiers (gwar., indyw., "
                "reg.) conflicting with a contemporary lemma."
            ),
            part.deferred_dialect_infl,
            TsvSampling(
                public_sources, opts.dialect_sample_modulus, key_columns=2
            ),
        ),
        deferred_rare=_write_queued_inflections_file(
            deferred_dir,
            "rare_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "rare/historical Morfeusz qualifiers (rzad., hist.) "
                "conflicting with a contemporary lemma."
            ),
            part.deferred_rare_infl,
            TsvSampling(
                public_sources, opts.rare_sample_modulus, key_columns=2
            ),
        ),
        deferred_polimorf_conflicts=_write_queued_inflections_file(
            deferred_dir,
            "polimorf_only_conflict",
            (
                "PoliMorf-only inflectional pairs conflicting with SGJP on "
                "the same word, set aside for later review."
            ),
            part.deferred_polimorf_conflicts,
            TsvSampling(
                public_sources,
                opts.polimorf_conflict_sample_modulus,
                key_columns=2,
            ),
        ),
        inflections=_write_active_inflections_table(
            out / "inflections.tsv",
            part.inflections,
            opts.inflection_sample_modulus,
            annotations,
            public_sources,
        ),
        proper_name_inflections=_write_active_inflections_table(
            out / "proper_name_inflections.tsv",
            part.proper_name_inflections,
            opts.proper_name_sample_modulus,
            annotations,
            public_sources,
        ),
        identity_forms=_write_identity_forms_table(
            out,
            part,
            opts.identity_sample_modulus,
            annotations,
            public_sources,
        ),
        derivations=_write_derivations_table(
            out,
            part.derivations,
            opts.derivation_sample_modulus,
            public_sources,
        ),
        ambiguous=_write_ambiguous_table(
            out, part.ambiguous, opts.ambiguous_sample_modulus, public_sources
        ),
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
            "rules": [*rule_summaries, relations.removed],
        },
    }
    # Counts only, so the effect of a source shows in Git.
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
