"""Write the Stage 02 tables and their SUMMARY.yaml."""

from typing import TYPE_CHECKING

from polmorfex.stages.sampling import in_canary_sample, in_pair_sample
from polmorfex.stages.stage02_partition import (
    DeferredRow,
    DerivMeta,
    Pair,
    PartitionedRelations,
    collect_related_words,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.stages.stage02_word_relations import Stage02Options

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import yaml

from polmorfex.sources import compute_sha256
from polmorfex.stages.source_flags import (
    INFLECTION_SOURCES,
    flag_columns,
    format_flags,
    format_sources,
    source_names,
)

if TYPE_CHECKING:
    from collections.abc import Iterable


@dataclass(frozen=True, slots=True)
class TableInfo:
    """One written table."""

    path: Path
    rows: int
    sha256: str


def _format_deriv_meta(metas: set[DerivMeta]) -> str:
    """Return the four annotation columns, tab-separated."""
    columns = zip(*sorted(metas), strict=True)
    return "\t".join(",".join(dict.fromkeys(column)) for column in columns)


_INFLECTION_FLAG_COLUMNS = flag_columns(INFLECTION_SOURCES)


_INFLECTION_COLUMNS = ["word", "base_lemma", *_INFLECTION_FLAG_COLUMNS]
_ACTIVE_INFLECTION_COLUMNS = [*_INFLECTION_COLUMNS, "nkjp1m_freq", "tags"]
_EMPTY_TAGS = "-"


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


_PAIR_SELECTION = "blake2b(word + tab + base_lemma) % {} == 0"


def _per_source(masks: Iterable[int]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for mask in masks:
        counts.update(source_names(mask))
    return {
        source.source_id: counts[source.source_id]
        for source in INFLECTION_SOURCES
    }


def write_tsv(path: Path, columns: list[str], rows: Iterable[str]) -> None:
    """Write a header and tab-separated rows."""
    with path.open("w", encoding="utf-8", newline="\n") as out:
        out.write("\t".join(columns) + "\n")
        out.writelines(f"{row}\n" for row in rows)


def _sample_info(
    path: Path,
    label: str,
    selection: str,
    columns: list[str],
    rows: list[str],
) -> dict[str, object]:
    write_tsv(path, columns, rows)
    return {
        "path": label,
        "storage": "git",
        "selection": selection,
        "columns": list(columns),
        "rows": len(rows),
        "bytes": path.stat().st_size,
        "sha256": compute_sha256(path),
    }


def _table_info(path: Path, rows: int) -> TableInfo:
    return TableInfo(path, rows, compute_sha256(path))


def _write_inflection_files(
    data_path: Path,
    pairs: dict[Pair, int],
    modulus: int,
    sample_prefix: str = "",
    annotations: PairAnnotations | None = None,
) -> tuple[TableInfo, dict[str, object]]:
    ordered = sorted(pairs.items())
    if annotations is None:
        write_tsv(
            data_path,
            _INFLECTION_COLUMNS,
            (
                f"{word}\t{lemma}\t{format_flags(m, INFLECTION_SOURCES)}"
                for (word, lemma), m in ordered
            ),
        )
    else:
        freqs = annotations.nkjp_freq
        tags = annotations.tags
        write_tsv(
            data_path,
            _ACTIVE_INFLECTION_COLUMNS,
            (
                f"{word}\t{lemma}\t{format_flags(m, INFLECTION_SOURCES)}\t"
                f"{freqs.get((word, lemma), 0)}\t"
                f"{tags.get((word, lemma), _EMPTY_TAGS)}"
                for (word, lemma), m in ordered
            ),
        )
    sample_path = data_path.with_name(f"sample_{data_path.name}")
    sample = _sample_info(
        sample_path,
        sample_prefix + sample_path.name,
        _PAIR_SELECTION.format(modulus),
        ["word", "base_lemma", "sources"],
        [
            f"{word}\t{lemma}\t{format_sources(mask)}"
            for (word, lemma), mask in ordered
            if in_pair_sample(word, lemma, modulus)
        ],
    )
    return _table_info(data_path, len(pairs)), sample


def _write_active_inflections_table(
    data_path: Path,
    pairs: dict[Pair, int],
    modulus: int,
    annotations: PairAnnotations,
) -> tuple[TableInfo, dict[str, object]]:
    info, sample = _write_inflection_files(
        data_path, pairs, modulus, annotations=annotations
    )
    return info, {
        "path": info.path.name,
        "storage": "local",
        "rows": info.rows,
        "bytes": info.path.stat().st_size,
        "sha256": info.sha256,
        "columns": list(_ACTIVE_INFLECTION_COLUMNS),
        "per_source": _per_source(pairs.values()),
        "sample_file": sample,
    }


def _write_queued_inflections_file(
    queue_dir: Path,
    name: str,
    description: str,
    pairs: dict[Pair, int],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    queue_dir.mkdir(parents=True, exist_ok=True)
    subdir = queue_dir.name
    info, sample = _write_inflection_files(
        queue_dir / f"{name}.tsv",
        pairs,
        modulus,
        f"{subdir}/",
    )
    count_key = "deferred_count" if subdir == "deferred" else "rows"
    return info, {
        "name": name,
        "description": description,
        "storage": "local",
        "file": f"{subdir}/{info.path.name}",
        "columns": list(_INFLECTION_COLUMNS),
        count_key: info.rows,
        "unique_words": len({word for word, _ in pairs}),
        "bytes": info.path.stat().st_size,
        "sha256": info.sha256,
        "per_source": _per_source(pairs.values()),
        "sample_file": sample,
    }


def _write_identity_forms_table(
    output_dir: Path,
    part: PartitionedRelations,
    modulus: int,
    annotations: PairAnnotations,
) -> tuple[TableInfo, dict[str, object]]:
    data_path = output_dir / "identity_forms.tsv"
    forms = part.identity_forms
    identity_pos = part.identity_pos
    related_words = collect_related_words(part)
    freqs = annotations.nkjp_freq
    tags = annotations.tags
    ordered = sorted(forms.items())
    columns = [
        "word",
        *_INFLECTION_FLAG_COLUMNS,
        "pos",
        "nkjp1m_freq",
        "tags",
    ]
    write_tsv(
        data_path,
        columns,
        (
            f"{word}\t{format_flags(mask, INFLECTION_SOURCES)}\t"
            f"{identity_pos.get(word, '')}\t"
            f"{freqs.get((word, word), 0)}\t"
            f"{tags.get((word, word), _EMPTY_TAGS)}"
            for word, mask in ordered
        ),
    )
    sample_path = output_dir / f"sample_{data_path.name}"
    sample = _sample_info(
        sample_path,
        sample_path.name,
        f"blake2b(word.lower()) % {modulus} == 0",
        ["word", "sources"],
        [
            f"{word}\t{format_sources(mask)}"
            for word, mask in ordered
            if in_canary_sample(word, modulus)
        ],
    )
    info = _table_info(data_path, len(forms))
    related = len(forms.keys() & related_words)
    return info, {
        "path": data_path.name,
        "storage": "local",
        "rows": info.rows,
        "isolated_without_other_relations": info.rows - related,
        "also_in_relations": related,
        "bytes": data_path.stat().st_size,
        "sha256": info.sha256,
        "columns": columns,
        "per_source": _per_source(forms.values()),
        "sample_file": sample,
    }


def _write_relation_table(
    data_path: Path,
    columns: list[str],
    rows: list[tuple[Pair, str]],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    """Write a derivation-like table whose sample repeats whole rows."""
    write_tsv(data_path, columns, (row for _, row in rows))
    sample_path = data_path.with_name(f"sample_{data_path.name}")
    sample = _sample_info(
        sample_path,
        sample_path.name,
        _PAIR_SELECTION.format(modulus),
        columns,
        [row for pair, row in rows if in_pair_sample(*pair, modulus)],
    )
    info = _table_info(data_path, len(rows))
    return info, {
        "path": data_path.name,
        "storage": "local",
        "rows": info.rows,
        "bytes": data_path.stat().st_size,
        "sha256": info.sha256,
        "columns": columns,
        "sample_file": sample,
    }


def _write_derivations_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, set[DerivMeta]]],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    rows = [
        (
            pair,
            "\t".join(
                (*pair, _format_deriv_meta(metas), format_sources(mask))
            ),
        )
        for pair, (mask, metas) in sorted(pairs.items())
    ]
    columns = [*_DERIVATION_COLUMNS, "sources"]
    return _write_relation_table(
        output_dir / "derivations.tsv", columns, rows, modulus
    )


def _write_ambiguous_table(
    output_dir: Path,
    pairs: dict[Pair, tuple[int, int, set[DerivMeta]]],
    modulus: int,
) -> tuple[TableInfo, dict[str, object]]:
    rows = [
        (
            pair,
            "\t".join(
                (
                    *pair,
                    _format_deriv_meta(metas),
                    format_sources(inflection_mask),
                    format_sources(derivation_mask),
                )
            ),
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
    return _write_relation_table(
        output_dir / "ambiguous.tsv", columns, rows, modulus
    )


def _write_conflict_file(
    queue_dir: Path,
    name: str,
    description: str,
    conflict_rows: list[DeferredRow],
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
    write_tsv(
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
    )
    by_origin = Counter(row.origin for row in conflict_rows)
    info = _table_info(out_path, len(conflict_rows))
    count_key = "deferred_count" if subdir == "deferred" else "rows"
    return info, {
        "name": name,
        "description": description,
        "storage": "git",
        "file": f"{subdir}/{out_path.name}",
        "columns": columns,
        count_key: info.rows,
        "by_origin_table": {
            "derivations": by_origin["derivations"],
            "ambiguous": by_origin["ambiguous"],
        },
        "bytes": out_path.stat().st_size,
        "sha256": info.sha256,
    }


@dataclass(frozen=True, slots=True)
class Written:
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


def write_tables(
    opts: Stage02Options,
    part: PartitionedRelations,
    annotations: PairAnnotations | None = None,
) -> Written:
    """Write every table, deferred queue, and linguistic queue."""
    out = opts.output_dir
    deferred_dir = out / "deferred"
    linguistic_dir = out / "linguistic"
    ann = annotations if annotations is not None else PairAnnotations({}, {})
    return Written(
        linguistic_morphemes=_write_conflict_file(
            linguistic_dir,
            "conflicting_morphemes",
            (
                "Pairs with multiple conflicting morpheme or affix_type "
                "annotations in derivational sources requiring linguistic "
                "knowledge (alternations or suffix-boundary rules)."
            ),
            part.deferred_morph,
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
            opts.multi_lemma_sample_modulus,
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
            opts.proper_name_sample_modulus,
        ),
        deferred_archaic=_write_queued_inflections_file(
            deferred_dir,
            "archaic_inflections",
            (
                "Multi-lemma inflectional pairs marked exclusively with "
                "archaic/obsolete Morfeusz qualifiers (daw., przest., arch., "
                "niezal.) conflicting with a contemporary lemma."
            ),
            part.deferred_archaic_infl,
            opts.archaic_sample_modulus,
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
            opts.dialect_sample_modulus,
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
            opts.rare_sample_modulus,
        ),
        deferred_polimorf_conflicts=_write_queued_inflections_file(
            deferred_dir,
            "polimorf_only_conflict",
            (
                "PoliMorf-only inflectional pairs conflicting with SGJP on "
                "the same word, set aside for later review."
            ),
            part.deferred_polimorf_conflicts,
            opts.polimorf_conflict_sample_modulus,
        ),
        inflections=_write_active_inflections_table(
            out / "inflections.tsv",
            part.inflections,
            opts.inflection_sample_modulus,
            ann,
        ),
        proper_name_inflections=_write_active_inflections_table(
            out / "proper_name_inflections.tsv",
            part.proper_name_inflections,
            opts.proper_name_sample_modulus,
            ann,
        ),
        identity_forms=_write_identity_forms_table(
            out,
            part,
            opts.identity_sample_modulus,
            ann,
        ),
        derivations=_write_derivations_table(
            out, part.derivations, opts.derivation_sample_modulus
        ),
        ambiguous=_write_ambiguous_table(
            out, part.ambiguous, opts.ambiguous_sample_modulus
        ),
    )


def write_summary(
    summary_path: Path,
    stage01_path: Path,
    lemma_count: int,
    written: Written,
    rule_summaries: list[dict[str, object]],
) -> None:
    """Write ``SUMMARY.yaml`` describing the written tables."""
    summary = {
        "stage": "02_word_relations",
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
            "under linguistic/."
        ),
        "upstream_stage": {
            "stage": "01_base_lemmas",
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
        },
        "deferred": {
            "rules": [
                written.deferred_proper_names[1],
                written.deferred_archaic[1],
                written.deferred_dialect[1],
                written.deferred_rare[1],
                written.deferred_polimorf_conflicts[1],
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
    summary_path.write_text(
        yaml.safe_dump(summary, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
