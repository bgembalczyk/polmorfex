"""Class of the ``parsed_sources`` stage."""

import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO, Any, cast

from polmorfex.core.functions import split_tsv_line
from polmorfex.core.io import (
    atomic_stage,
    load_yaml,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.paths import PARSED_SOURCES_DIRNAME, SUMMARY_FILENAME
from polmorfex.pipeline.parsed_sources.constants import (
    AFFIX_NORMALIZED_COLUMNS,
    COPIED_SOURCE_TABLES,
    COPIED_SOURCES,
    DIVIDER_COLUMN,
    DIVIDER_VALUE,
    DROPPED_TABLE_COLUMNS,
    NORMALIZED_COLUMNS,
    POS_LABELS,
    RELATION_NORMALIZED_COLUMNS,
    RELATION_TYPE_LABELS,
    TABLE_DIVIDERS,
)
from polmorfex.pipeline.parsed_sources.dataclasses import ParsedSourcesOptions
from polmorfex.pipeline.parsed_sources.normalization import (
    PLWORDNET_POS_MAP,
    DeferRowError,
    TableContext,
    _build_orig_row_resolver,
    _read_json_id_map,
    _read_row_list_map,
    _read_row_str_map,
    build_affix_type_resolver,
    build_raw_rewriter,
    build_table_normalizer,
    expand_suffix_meaning_entries,
    extract_plwikt_lexical_tags,
    extract_suffix_variants,
    find_multi_block_lemmas,
    infer_affix_type,
    infer_suffix_target_pos,
    infer_uw_pos,
    infer_uw_word_formation,
    is_enwikt_morph_category,
    normalize_affix_text,
    normalize_morphynet_pos,
    normalize_polish_wfn_pos,
    parse_enwikt_affix_category,
    split_ctag_columns,
    unquote_json_str,
)
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.sources import SourceManifest


def _column_plan(
    header: list[str],
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
    rel: str,
) -> tuple[list[str], list[int]]:
    """Return output header and kept raw column indices."""
    index_by_name = {
        name: i for i, name in enumerate(header) if name not in dropped
    }
    if front is None:
        return (
            [header[i] for i in index_by_name.values()],
            list(index_by_name.values()),
        )
    if missing := [name for name in front if name not in index_by_name]:
        names = ", ".join(missing)
        msg = (
            f"Missing source column(s) before {DIVIDER_COLUMN} "
            f"in {rel}: {names}"
        )
        raise ValueError(msg)
    front_set = set(front)
    rest_idx = [
        i for name, i in index_by_name.items() if name not in front_set
    ]
    out_header = [
        *NORMALIZED_COLUMNS,
        DIVIDER_COLUMN,
        *(header[i] for i in rest_idx),
    ]
    return out_header, rest_idx


class _DeferredWriter:
    """Lazily write corrupted raw rows to ``deferred/<rel>``."""

    def __init__(
        self, dst_root: Path, rel: str, raw_header: list[str]
    ) -> None:
        self._path = dst_root / "deferred" / rel
        self.header = raw_header
        self._handle: IO[str] | None = None
        self.count = 0

    def write(self, cells: list[str], exc: DeferRowError) -> None:
        if self._handle is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._handle = self._path.open("w", encoding="utf-8", newline="\n")
            self._handle.write(
                "\t".join([*self.header, "defer_reason", "defer_columns"])
                + "\n"
            )
        self._handle.write("\t".join([*cells, exc.reason, exc.columns]) + "\n")
        self.count += 1

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None


@dataclass(frozen=True, slots=True)
class _FileOutcome:
    size: int
    rows: int
    deferred: int
    norm_idx: list[int] | None


def _prune_empty_norm_cols(
    tmp_path: Path,
    target: Path,
    out_header: list[str],
    kept_norm_idx: list[int],
    *,
    norm_columns: tuple[str, ...] = NORMALIZED_COLUMNS,
) -> None:
    """Rewrite ``tmp_path`` into ``target`` without empty norm cols."""
    div_idx = len(norm_columns)
    pruned_header = [
        *(norm_columns[i] for i in kept_norm_idx),
        *out_header[div_idx:],
    ]
    with (
        tmp_path.open(encoding="utf-8") as reader,
        target.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        reader.readline()
        writer.write("\t".join(pruned_header) + "\n")
        for line in reader:
            cells = split_tsv_line(line)
            out_cells = [
                *(cells[i] for i in kept_norm_idx),
                *cells[div_idx:],
            ]
            writer.write("\t".join(out_cells) + "\n")
    tmp_path.unlink()


def _format_tail(raw_cells: list[str], raw_idx: list[int]) -> str:
    raw_part = (
        "\t" + "\t".join(raw_cells[i] for i in raw_idx) if raw_idx else ""
    )
    return f"\t{DIVIDER_VALUE}{raw_part}\n"


class _RowDeduper:
    """Exact line deduplicator with low-RAM lemma-block mode."""

    def __init__(self, multi_block: frozenset[str] | None = None) -> None:
        self._multi_block = multi_block
        self._global: set[str] = set()
        self._block: set[str] = set()
        self._multi: dict[str, set[str]] = {}
        self._current_lemma: str | None = None

    def add(self, lemma: str, line: str) -> bool:
        """Record ``line``; return True if new, False if duplicate."""
        if self._multi_block is None:
            if line in self._global:
                return False
            self._global.add(line)
            return True
        if lemma in self._multi_block:
            bucket = self._multi.setdefault(lemma, set())
            if line in bucket:
                return False
            bucket.add(line)
            return True
        if lemma != self._current_lemma:
            self._block.clear()
            self._current_lemma = lemma
        if line in self._block:
            return False
        self._block.add(line)
        return True


def _mark_expanded_active(
    active: list[bool],
    lead: tuple[str, str, str, str],
    feat_cols: str | None,
) -> None:
    form, lemma, pos, seg = lead
    if form:
        active[0] = True
    if lemma:
        active[1] = True
    if pos:
        active[2] = True
    if feat_cols is not None:
        for offset, val in enumerate(feat_cols.split("\t"), 3):
            if val:
                active[offset] = True
    if seg:
        active[-1] = True


def _write_expanded_rows(
    writer: IO[str],
    expanded: list[tuple[str, str, str, str]],
    seg_tail: tuple[str, str],
    dedup: _RowDeduper,
    active_state: tuple[list[bool], set[str]],
) -> int:
    """Deduplicate, track active columns, and write expanded rows."""
    written = 0
    seg, tail = seg_tail
    active, seen_ctags = active_state
    for form, lemma, pos, ctag in expanded:
        mark_ctag = ctag not in seen_ctags
        for feat_cols in split_ctag_columns(ctag):
            out_line = f"{form}\t{lemma}\t{pos}\t{feat_cols}\t{seg}{tail}"
            if not dedup.add(lemma, out_line):
                continue
            _mark_expanded_active(
                active,
                (form, lemma, pos, seg),
                feat_cols if mark_ctag else None,
            )
            writer.write(out_line)
            written += 1
        seen_ctags.add(ctag)
    return written


def _normalize_stream(
    reader: IO[str],
    writer: IO[str],
    ctx: TableContext,
    raw_idx: list[int],
    deferred: _DeferredWriter,
) -> tuple[int, list[bool]]:
    """Stream unique rows; track active norm cols and defer bad ones."""
    norm = build_table_normalizer(ctx, deferred.header)
    rewrite_raw = build_raw_rewriter(ctx, deferred.header)
    seg_idx = (
        deferred.header.index("segmentation")
        if ctx.source == "unisegments_metamorphosis"
        and "segmentation" in deferred.header
        else None
    )
    # SGJP/PoliMorf expand to 12M-14M rows; block dedup keeps RAM low.
    multi_block = (
        find_multi_block_lemmas(ctx.src_root, ctx.source, ctx.rel)
        if ctx.source in ("polimorf", "sgjp")
        else None
    )
    dedup = _RowDeduper(multi_block)
    active = [False] * len(NORMALIZED_COLUMNS)
    seen_ctags: set[str] = set()
    active_state = (active, seen_ctags)
    row_count = 0
    for line in reader:
        cells = split_tsv_line(line)
        try:
            expanded = norm(cells)
        except DeferRowError as exc:
            deferred.write(cells, exc)
            continue
        raw_cells = rewrite_raw(cells) if rewrite_raw is not None else cells
        tail = _format_tail(raw_cells, raw_idx)
        seg = cells[seg_idx] if seg_idx is not None else ""
        row_count += _write_expanded_rows(
            writer, expanded, (seg, tail), dedup, active_state
        )
    return row_count, active


def _copy_file(
    ctx: TableContext,
    dst_root: Path,
    dropped: frozenset[str] = frozenset(),
    front: tuple[str, ...] | None = None,
    *,
    forced_norm_idx: list[int] | None = None,
) -> _FileOutcome:
    """Copy or normalize TSV and drop empty normalized columns."""
    src = ctx.src_root / ctx.rel
    target = dst_root / ctx.rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if not dropped and front is None:
        shutil.copy2(src, target)
        with src.open(encoding="utf-8") as fh:
            rows = max(0, sum(1 for _ in fh) - 1)
        return _FileOutcome(target.stat().st_size, rows, 0, None)
    write_path = (
        target.with_suffix(f"{target.suffix}.tmp")
        if front is not None
        else target
    )
    kept_norm_idx: list[int] | None = None
    with (
        src.open(encoding="utf-8") as reader,
        write_path.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        first = reader.readline()
        if not first:
            if write_path != target:
                write_path.replace(target)
            return _FileOutcome(0, 0, 0, None)
        raw_header = split_tsv_line(first)
        out_header, raw_idx = _column_plan(raw_header, dropped, front, ctx.rel)
        writer.write("\t".join(out_header) + "\n")
        if front is None:
            row_count = sum(
                writer.write(
                    "\t".join(split_tsv_line(line)[i] for i in raw_idx) + "\n"
                )
                > 0
                for line in reader
            )
            deferred_count = 0
        else:
            deferred = _DeferredWriter(dst_root, ctx.rel, raw_header)
            try:
                row_count, active = _normalize_stream(
                    reader, writer, ctx, raw_idx, deferred
                )
            finally:
                deferred.close()
            deferred_count = deferred.count
            kept_norm_idx = (
                forced_norm_idx
                if forced_norm_idx is not None
                else [i for i, is_on in enumerate(active) if is_on]
            )
    if front is not None and kept_norm_idx is not None:
        if len(kept_norm_idx) == len(NORMALIZED_COLUMNS):
            write_path.replace(target)
        else:
            _prune_empty_norm_cols(
                write_path, target, out_header, kept_norm_idx
            )
    return _FileOutcome(
        target.stat().st_size, row_count, deferred_count, kept_norm_idx
    )


def _update_columns(
    entry: dict[str, Any],
    dropped: frozenset[str],
    front: tuple[str, ...] | None,
    outcome: _FileOutcome,
) -> dict[str, Any]:
    """Update ``bytes``, ``rows``, and columns in a summary entry."""
    size, rows = outcome.size, outcome.rows
    updated = {**entry, "bytes": size, "rows": rows}
    excluded = dropped | set(front) if front is not None and size else dropped
    if isinstance(cols := entry.get("columns"), list):
        filtered = [col for col in cols if col not in excluded]
        if front is not None and size:
            norm_cols = (
                [NORMALIZED_COLUMNS[i] for i in outcome.norm_idx]
                if outcome.norm_idx is not None
                else list(NORMALIZED_COLUMNS)
            )
            updated["columns"] = [*norm_cols, DIVIDER_COLUMN, *filtered]
        else:
            updated["columns"] = filtered
    if isinstance(jcols := entry.get("json_columns"), list):
        updated["json_columns"] = [col for col in jcols if col not in excluded]
    return updated


def _is_kept_path(path: str, allowed_files: frozenset[str] | None) -> bool:
    """Return whether a Stage 00b relative path should be copied."""
    if path.startswith("deferred/"):
        return False
    if allowed_files is None:
        return True
    return PurePosixPath(path).name in allowed_files


def _copy_sample(
    ctx: TableContext | None,
    dst_root: Path,
    sample: dict[str, Any],
    spec: tuple[frozenset[str], tuple[str, ...] | None, list[int] | None],
) -> dict[str, Any]:
    """Copy or normalize a ``sample_file`` entry when present."""
    dropped, front, kept_norm_idx = spec
    if ctx is not None and isinstance(sample_path := sample.get("path"), str):
        sample_ctx = TableContext(
            src_root=ctx.src_root,
            source=ctx.source,
            filename=ctx.filename,
            rel=sample_path,
            full_path=ctx.full_path,
            derived_row_families=ctx.derived_row_families,
            exceptions_path=ctx.exceptions_path,
        )
        outcome = _copy_file(
            sample_ctx,
            dst_root,
            dropped,
            front,
            forced_norm_idx=kept_norm_idx,
        )
        if dropped or front is not None:
            return _update_columns(sample, dropped, front, outcome)
    return sample


def _copy_own_file(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    source: str,
) -> tuple[frozenset[str], tuple[str, ...] | None, TableContext, _FileOutcome]:
    """Copy or normalize a node's own file and return metadata."""
    raw_path = node["path"]
    filename = PurePosixPath(raw_path).name
    key = (source, filename)
    dropped = DROPPED_TABLE_COLUMNS.get(key, frozenset())
    front = TABLE_DIVIDERS.get(key)
    drf = (
        node.get("derived_row_families")
        if source in ("polimorf", "sgjp")
        and isinstance(node.get("derived_row_families"), dict)
        else None
    )
    exc_node = (
        _pl_edge_node(drf, ("exceptions_file",)) if drf is not None else None
    )
    exc_path = (
        src_root / cast("str", exc_node["path"])
        if exc_node is not None
        else None
    )
    ctx = TableContext(
        src_root=src_root,
        source=source,
        filename=filename,
        rel=raw_path,
        full_path=src_root / raw_path,
        derived_row_families=drf,
        exceptions_path=exc_path,
    )
    outcome = _copy_file(ctx, dst_root, dropped, front)
    return dropped, front, ctx, outcome


def _attach_deferred(
    copied: dict[str, Any],
    dst_root: Path,
    ctx: TableContext | None,
    deferred_rows: int,
) -> None:
    if deferred_rows and ctx is not None:
        deferred_path = dst_root / "deferred" / ctx.rel
        copied["deferred_file"] = {
            "path": f"deferred/{ctx.rel}",
            "rows": deferred_rows,
            "bytes": deferred_path.stat().st_size,
        }


_KAIKKI_EN_MERGE_KEYS: tuple[str, ...] = (
    "records",
    "inflected_forms",
    "declinable_forms",
)


def _prepare_kaikki_en_part(
    raw_header: list[str], ctx: TableContext
) -> tuple[int, int | None]:
    front = TABLE_DIVIDERS[("kaikki_enwiktionary", ctx.filename)]
    _column_plan(raw_header, frozenset(), front, ctx.rel)
    if "senses.id.hash" not in raw_header:
        msg = f"Missing required column 'senses.id.hash' in {ctx.rel}"
        raise ValueError(msg)
    is_records = ctx.filename == "records.tsv"
    tags_idx = (
        raw_header.index("senses.tags")
        if is_records and "senses.tags" in raw_header
        else None
    )
    return raw_header.index("senses.id.hash"), tags_idx


@dataclass(slots=True)
class _SplitState:
    rec_writer: IO[str]
    aff_writer: IO[str]
    rec_seen: set[str]
    aff_seen: set[str]
    rec_active: list[bool]
    aff_active: list[bool]
    rec_rows: int = 0
    aff_rows: int = 0


def _mark_active(
    active: list[bool], lead: tuple[str, ...], feat_cols: str
) -> None:
    for idx, val in enumerate(lead):
        if val:
            active[idx] = True
    for offset, val in enumerate(feat_cols.split("\t"), len(lead)):
        if val:
            active[offset] = True


def _write_split_rows(
    state: _SplitState,
    expanded: list[tuple[str, str, str, str]],
    affix_type: str | None,
    tail: str,
    aff_tail: str | None = None,
) -> None:
    """Route normalized rows into ``records`` or ``affixes`` writers."""
    affix_label = POS_LABELS["affix"]
    a_tail = tail if aff_tail is None else aff_tail
    for form, lemma, pos, ctag in expanded:
        feat_rows = split_ctag_columns(ctag)
        if pos == affix_label:
            atype = affix_type if affix_type is not None else ""
            norm_form = normalize_affix_text(form) if form else ""
            norm_affix = normalize_affix_text(lemma)
            for feat_cols in feat_rows:
                out_line = (
                    f"{norm_form}\t{norm_affix}\t{atype}\t\t"
                    f"{feat_cols}{a_tail}"
                )
                if out_line in state.aff_seen:
                    continue
                state.aff_seen.add(out_line)
                _mark_active(
                    state.aff_active,
                    (norm_form, norm_affix, atype, ""),
                    feat_cols,
                )
                state.aff_writer.write(out_line)
                state.aff_rows += 1
        else:
            for feat_cols in feat_rows:
                out_line = f"{form}\t{lemma}\t{pos}\t{feat_cols}\t{tail}"
                if out_line in state.rec_seen:
                    continue
                state.rec_seen.add(out_line)
                _mark_active(state.rec_active, (form, lemma, pos), feat_cols)
                state.rec_writer.write(out_line)
                state.rec_rows += 1


def _finalize_norm_file(
    tmp_path: Path,
    target: Path,
    out_header: list[str],
    spec: tuple[list[bool], list[int] | None, tuple[str, ...], int, int],
) -> _FileOutcome:
    """Prune empty normalized columns and return the final outcome."""
    active, forced_idx, norm_cols, rows, deferred = spec
    kept_idx = (
        forced_idx
        if forced_idx is not None
        else [i for i, is_on in enumerate(active) if is_on]
    )
    if len(kept_idx) == len(norm_cols):
        tmp_path.replace(target)
    else:
        _prune_empty_norm_cols(
            tmp_path,
            target,
            out_header,
            kept_idx,
            norm_columns=norm_cols,
        )
    return _FileOutcome(target.stat().st_size, rows, deferred, kept_idx)


def _load_en_raw_extras(
    ctx: TableContext, raw_header: list[str]
) -> tuple[
    dict[int, str],
    dict[int, str],
    object,
]:
    src_dir = ctx.src_root / "kaikki_enwiktionary"
    if ctx.filename == "records.tsv":
        cats = _read_row_list_map(
            src_dir / "records_categories.tsv", "record_row", "category"
        )
        tmpls = _read_row_str_map(
            src_dir / "etymology_templates.tsv", "record_row", "name"
        )
    elif ctx.filename == "inflected_forms.tsv":
        cats = _read_row_list_map(
            src_dir / "inflected_forms_categories.tsv",
            "inflected_row",
            "category",
        )
        tmpls = {}
    else:
        return {}, {}, _build_orig_row_resolver(None, raw_header)
    morph = {
        k: ", ".join(c for c in v if is_enwikt_morph_category(c))
        for k, v in cats.items()
    }
    morph = {k: v for k, v in morph.items() if v}
    orig_row = _build_orig_row_resolver(ctx.full_path, raw_header)
    return morph, tmpls, orig_row


def _stream_kaikki_en_part(
    state: _SplitState,
    ctx: TableContext,
    dst_root: Path,
) -> int:
    """Stream one ``kaikki_enwiktionary`` table into split TSVs."""
    src = ctx.src_root / ctx.rel
    is_records = ctx.filename == "records.tsv"
    affix_label = POS_LABELS["affix"]
    with src.open(encoding="utf-8") as reader:
        first = reader.readline()
        if not first:
            return 0
        raw_header = split_tsv_line(first)
        hash_idx, tags_idx = _prepare_kaikki_en_part(raw_header, ctx)
        norm = build_table_normalizer(ctx, raw_header)
        affix_type_fn = build_affix_type_resolver(ctx, raw_header)
        rewrite_raw = (
            build_raw_rewriter(ctx, raw_header) if is_records else None
        )
        morph_map, tmpl_map, orig_row_raw = _load_en_raw_extras(
            ctx, raw_header
        )
        orig_row = cast("Any", orig_row_raw)
        deferred = _DeferredWriter(dst_root, ctx.rel, raw_header)
        try:
            for line in reader:
                cells = split_tsv_line(line)
                row_id = int(orig_row(cells)) if (morph_map or tmpl_map) else 0
                try:
                    expanded = norm(cells)
                except DeferRowError as exc:
                    deferred.write(cells, exc)
                    continue
                raw_cells = (
                    rewrite_raw(cells) if rewrite_raw is not None else cells
                )
                tags_val = raw_cells[tags_idx] if tags_idx is not None else ""
                mcat = morph_map.get(row_id, "")
                tmpl = tmpl_map.get(row_id, "")
                tail = (
                    f"\t{DIVIDER_VALUE}\t{tags_val}\t{raw_cells[hash_idx]}"
                    f"\t{mcat}\t{tmpl}\n"
                )
                aff_tail = (
                    f"\t{DIVIDER_VALUE}\t{tags_val}\t{raw_cells[hash_idx]}"
                    f"\t{tmpl}\n"
                )
                atype = (
                    affix_type_fn(cells, expanded[0][1])
                    if any(pos == affix_label for _, _, pos, _ in expanded)
                    else None
                )
                _write_split_rows(state, expanded, atype, tail, aff_tail)
        finally:
            deferred.close()
    return deferred.count


def _finalize_split_outputs(
    targets: tuple[Path, Path],
    headers: tuple[list[str], list[str]],
    state: _SplitState,
    forced: tuple[list[int] | None, list[int] | None],
    total_deferred: int,
) -> tuple[_FileOutcome, _FileOutcome]:
    rec_target, aff_target = targets
    rec_tmp = rec_target.with_suffix(f"{rec_target.suffix}.tmp")
    aff_tmp = aff_target.with_suffix(f"{aff_target.suffix}.tmp")
    rec_header, aff_header = headers
    forced_rec_idx, forced_aff_idx = forced
    rec_out = _finalize_norm_file(
        rec_tmp,
        rec_target,
        rec_header,
        (
            state.rec_active,
            forced_rec_idx,
            NORMALIZED_COLUMNS,
            state.rec_rows,
            total_deferred,
        ),
    )
    if state.aff_rows == 0 and forced_aff_idx is None:
        aff_tmp.unlink()
        aff_out = _FileOutcome(0, 0, 0, None)
    else:
        aff_out = _finalize_norm_file(
            aff_tmp,
            aff_target,
            aff_header,
            (
                state.aff_active,
                forced_aff_idx,
                AFFIX_NORMALIZED_COLUMNS,
                state.aff_rows,
                0,
            ),
        )
    return rec_out, aff_out


def _build_split_summary(
    rels: tuple[str, str],
    outcomes: tuple[_FileOutcome, _FileOutcome],
    tail_cols: list[str],
    deferred_files: list[dict[str, Any]],
    aff_tail_cols: list[str] | None = None,
) -> tuple[dict[str, Any], int, list[str], list[str]]:
    rec_rel, aff_rel = rels
    rec_out, aff_out = outcomes
    a_tail_cols = tail_cols if aff_tail_cols is None else aff_tail_cols
    rec_cols = [
        *(NORMALIZED_COLUMNS[i] for i in (rec_out.norm_idx or ())),
        *tail_cols,
    ]
    rec_entry: dict[str, Any] = {
        "path": rec_rel,
        "rows": rec_out.rows,
        "bytes": rec_out.size,
        "columns": rec_cols,
        "json_columns": ["senses.id.hash"],
    }
    if deferred_files:
        rec_entry["deferred_file"] = deferred_files[0]
        if len(deferred_files) > 1:
            rec_entry["deferred_files"] = deferred_files
    out: dict[str, Any] = {"records": rec_entry}
    total_rows = rec_out.rows
    aff_cols: list[str] = []
    if aff_out.rows > 0:
        aff_cols = [
            *(AFFIX_NORMALIZED_COLUMNS[i] for i in (aff_out.norm_idx or ())),
            *a_tail_cols,
        ]
        out["affixes"] = {
            "path": aff_rel,
            "rows": aff_out.rows,
            "bytes": aff_out.size,
            "columns": aff_cols,
            "json_columns": ["senses.id.hash"],
        }
        total_rows += aff_out.rows
    return out, total_rows, rec_cols, aff_cols


_EN_REC_TAIL_COLS: list[str] = [
    DIVIDER_COLUMN,
    "senses.tags",
    "senses.id.hash",
    "morph_categories",
    "etymology_template",
]
_EN_AFF_TAIL_COLS: list[str] = [
    DIVIDER_COLUMN,
    "senses.tags",
    "senses.id.hash",
    "etymology_template",
]
_EN_REL_COLS: list[str] = [
    "source",
    "target",
    "relation_type",
    DIVIDER_COLUMN,
    "etymology_relation",
]


def _write_kaikki_en_relations_file(
    target: Path,
    edge_paths: dict[str, Path],
    headwords: list[str],
) -> tuple[int, int]:
    """Write deduplicated enWiktionary etymology and affix relations."""
    target.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    rows = 0
    etym_lbl = RELATION_TYPE_LABELS["etymology"]
    ex_lbl = RELATION_TYPE_LABELS["example"]

    def _emit(
        writer: IO[str],
        src_w: str,
        tgt_w: str,
        rlbl: str,
        erel: str = "",
    ) -> None:
        nonlocal rows
        out = f"{src_w}\t{tgt_w}\t{rlbl}\t{DIVIDER_VALUE}\t{erel}\n"
        if out not in seen:
            seen.add(out)
            writer.write(out)
            rows += 1

    with target.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write("\t".join(_EN_REL_COLS) + "\n")
        if (lp := edge_paths.get("links")) is not None and lp.exists():
            with lp.open(encoding="utf-8") as fh:
                hdr = split_tsv_line(fh.readline())
                ri, di = _uw_col_idx(hdr, ("record_row", "display"), str(lp))
                for line in fh:
                    c = split_tsv_line(line)
                    hw = _uw_row_lemma(c[ri], headwords, str(lp))
                    _emit(writer, hw, unquote_json_str(c[di]), etym_lbl)
        if (np := edge_paths.get("nodes")) is not None and np.exists():
            with np.open(encoding="utf-8") as fh:
                hdr = split_tsv_line(fh.readline())
                ri, rli, ti = _uw_col_idx(
                    hdr, ("record_row", "relation", "term"), str(np)
                )
                for line in fh:
                    c = split_tsv_line(line)
                    hw = _uw_row_lemma(c[ri], headwords, str(np))
                    _emit(
                        writer,
                        hw,
                        unquote_json_str(c[ti]),
                        etym_lbl,
                        unquote_json_str(c[rli]),
                    )
        if (cp := edge_paths.get("cats")) is not None and cp.exists():
            with cp.open(encoding="utf-8") as fh:
                hdr = split_tsv_line(fh.readline())
                ri, ci = _uw_col_idx(hdr, ("record_row", "category"), str(cp))
                for line in fh:
                    c = split_tsv_line(line)
                    aff = parse_enwikt_affix_category(unquote_json_str(c[ci]))
                    if aff is None:
                        continue
                    hw = _uw_row_lemma(c[ri], headwords, str(cp))
                    _emit(writer, normalize_affix_text(aff), hw, ex_lbl)
    return target.stat().st_size, rows


def _collect_en_edge_paths(
    src_root: Path, rec_rel: str
) -> tuple[dict[str, Path], dict[str, Path]]:
    base = src_root / PurePosixPath(rec_rel).parent
    mapping = {
        "links": "etymology_links.tsv",
        "nodes": "etymology_nodes.tsv",
        "cats": "records_categories.tsv",
    }
    full = {
        k: base / name for k, name in mapping.items() if (base / name).exists()
    }
    samp = {
        k: base / f"sample_{name}"
        for k, name in mapping.items()
        if (base / f"sample_{name}").exists()
    }
    return full, samp


def _build_kaikki_en_merged_file(
    dst_root: Path,
    rels: tuple[str, str],
    inputs: list[TableContext],
    forced: tuple[list[int] | None, list[int] | None] = (None, None),
) -> tuple[_FileOutcome, _FileOutcome, list[dict[str, Any]]]:
    """Merge ``kaikki_enwiktionary`` into records and affixes."""
    rec_rel, aff_rel = rels
    rec_target = dst_root / rec_rel
    aff_target = dst_root / aff_rel
    rec_target.parent.mkdir(parents=True, exist_ok=True)
    rec_tmp = rec_target.with_suffix(f"{rec_target.suffix}.tmp")
    aff_tmp = aff_target.with_suffix(f"{aff_target.suffix}.tmp")
    rec_header = [*NORMALIZED_COLUMNS, *_EN_REC_TAIL_COLS]
    aff_header = [*AFFIX_NORMALIZED_COLUMNS, *_EN_AFF_TAIL_COLS]
    total_deferred = 0
    deferred_files: list[dict[str, Any]] = []
    with (
        rec_tmp.open("w", encoding="utf-8", newline="\n") as rec_writer,
        aff_tmp.open("w", encoding="utf-8", newline="\n") as aff_writer,
    ):
        rec_writer.write("\t".join(rec_header) + "\n")
        aff_writer.write("\t".join(aff_header) + "\n")
        state = _SplitState(
            rec_writer=rec_writer,
            aff_writer=aff_writer,
            rec_seen=set(),
            aff_seen=set(),
            rec_active=[False] * len(NORMALIZED_COLUMNS),
            aff_active=[False] * len(AFFIX_NORMALIZED_COLUMNS),
        )
        for ctx in inputs:
            part_deferred = _stream_kaikki_en_part(state, ctx, dst_root)
            total_deferred += part_deferred
            if part_deferred:
                dpath = dst_root / "deferred" / ctx.rel
                deferred_files.append(
                    {
                        "path": f"deferred/{ctx.rel}",
                        "rows": part_deferred,
                        "bytes": dpath.stat().st_size,
                    }
                )
    rec_out, aff_out = _finalize_split_outputs(
        (rec_target, aff_target),
        (rec_header, aff_header),
        state,
        forced,
        total_deferred,
    )
    return rec_out, aff_out, deferred_files


def _merge_kaikki_en_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Merge ``kaikki_enwiktionary`` into records and affixes."""
    full_inputs: list[TableContext] = []
    sample_inputs: list[TableContext] = []
    for key in _KAIKKI_EN_MERGE_KEYS:
        child = node.get(key)
        if not isinstance(child, dict) or not isinstance(
            raw_path := child.get("path"), str
        ):
            continue
        filename = PurePosixPath(raw_path).name
        full_ctx = TableContext(
            src_root=src_root,
            source="kaikki_enwiktionary",
            filename=filename,
            rel=raw_path,
            full_path=src_root / raw_path,
        )
        full_inputs.append(full_ctx)
        sample = child.get("sample_file")
        if isinstance(sample, dict) and isinstance(
            spath := sample.get("path"), str
        ):
            sample_inputs.append(
                TableContext(
                    src_root=src_root,
                    source="kaikki_enwiktionary",
                    filename=filename,
                    rel=spath,
                    full_path=src_root / raw_path,
                )
            )
    records_node = node["records"]
    rec_rel = cast("str", records_node["path"])
    aff_rel = str(PurePosixPath(rec_rel).with_name("affixes.tsv"))
    rec_out, aff_out, deferred_files = _build_kaikki_en_merged_file(
        dst_root, (rec_rel, aff_rel), full_inputs
    )
    out, total_rows, rec_cols, aff_cols = _build_split_summary(
        (rec_rel, aff_rel),
        (rec_out, aff_out),
        _EN_REC_TAIL_COLS,
        deferred_files,
        _EN_AFF_TAIL_COLS,
    )
    if sample_inputs and isinstance(
        sample_node := records_node.get("sample_file"), dict
    ):
        srec_rel = cast("str", sample_node["path"])
        saff_rel = str(PurePosixPath(srec_rel).with_name("sample_affixes.tsv"))
        srec_out, saff_out, _sdef = _build_kaikki_en_merged_file(
            dst_root,
            (srec_rel, saff_rel),
            sample_inputs,
            (rec_out.norm_idx, aff_out.norm_idx),
        )
        out["records"]["sample_file"] = {
            "path": srec_rel,
            "rows": srec_out.rows,
            "bytes": srec_out.size,
            "columns": rec_cols,
        }
        if "affixes" in out:
            out["affixes"]["sample_file"] = {
                "path": saff_rel,
                "rows": saff_out.rows,
                "bytes": saff_out.size,
                "columns": aff_cols,
            }
    full_edges, samp_edges = _collect_en_edge_paths(src_root, rec_rel)
    if full_edges:
        headwords = _read_pl_headwords(src_root / rec_rel)
        rel_out = str(PurePosixPath(rec_rel).with_name("relations.tsv"))
        rel_size, rel_rows = _write_kaikki_en_relations_file(
            dst_root / rel_out, full_edges, headwords
        )
        rel_entry: dict[str, Any] = {
            "path": rel_out,
            "rows": rel_rows,
            "bytes": rel_size,
            "columns": _EN_REL_COLS,
        }
        if samp_edges:
            srel_out = str(
                PurePosixPath(rec_rel).with_name("sample_relations.tsv")
            )
            ssize, srows = _write_kaikki_en_relations_file(
                dst_root / srel_out, samp_edges, headwords
            )
            rel_entry["sample_file"] = {
                "path": srel_out,
                "rows": srows,
                "bytes": ssize,
                "columns": _EN_REL_COLS,
            }
        out["relations"] = rel_entry
        total_rows += rel_rows
    return out, total_rows


def _read_pl_headwords(records_path: Path) -> list[str]:
    """Read unquoted 1-based ``word`` list from full plWiktionary."""
    with records_path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        if "word" not in header:
            msg = f"Missing required column 'word' in {records_path}"
            raise ValueError(msg)
        wi = header.index("word")
        return [
            unquote_json_str(split_tsv_line(line)[wi])
            for line in fh
            if line.strip()
        ]


_PL_TAIL_COLS: list[str] = [
    DIVIDER_COLUMN,
    "senses.id.hash",
    "lexical_tags",
]


def _load_pl_lexical_tags(ctx: TableContext) -> dict[str, str]:
    src_dir = ctx.src_root / "kaikki_plwiktionary"
    is_rec = ctx.filename == "records.tsv"
    schema_name = "tags_schemas.tsv" if is_rec else "related_tags_schemas.tsv"
    schema_path = src_dir / schema_name
    if not schema_path.exists():
        return {}
    raw_schemas: dict[str, list[str]] = _read_json_id_map(
        schema_path, "schema_id", "tags"
    )
    return {
        k: extract_plwikt_lexical_tags(v, related=not is_rec)
        for k, v in raw_schemas.items()
    }


def _stream_kaikki_pl_part(
    state: _SplitState,
    ctx: TableContext,
    dst_root: Path,
) -> int:
    """Stream one plWiktionary lexicon table into split TSVs."""
    src = ctx.src_root / ctx.rel
    affix_label = POS_LABELS["affix"]
    is_rec = ctx.filename == "records.tsv"
    with src.open(encoding="utf-8") as reader:
        first = reader.readline()
        if not first:
            return 0
        raw_header = split_tsv_line(first)
        front = TABLE_DIVIDERS[("kaikki_plwiktionary", ctx.filename)]
        dropped = DROPPED_TABLE_COLUMNS.get(
            ("kaikki_plwiktionary", ctx.filename), frozenset()
        )
        _column_plan(raw_header, dropped, front, ctx.rel)
        hash_idx = (
            raw_header.index("senses.id.hash")
            if is_rec and "senses.id.hash" in raw_header
            else None
        )
        tag_col = "tags" if is_rec else "tags_id"
        tag_idx = raw_header.index(tag_col) if tag_col in raw_header else None
        lex_map = _load_pl_lexical_tags(ctx)
        norm = build_table_normalizer(ctx, raw_header)
        affix_type_fn = build_affix_type_resolver(ctx, raw_header)
        deferred = _DeferredWriter(dst_root, ctx.rel, raw_header)
        try:
            for line in reader:
                cells = split_tsv_line(line)
                try:
                    expanded = norm(cells)
                except DeferRowError as exc:
                    deferred.write(cells, exc)
                    continue
                hash_val = cells[hash_idx] if hash_idx is not None else ""
                tid = cells[tag_idx] if tag_idx is not None else ""
                lex_val = lex_map.get(tid, "") if tid else ""
                tail = f"\t{DIVIDER_VALUE}\t{hash_val}\t{lex_val}\n"
                atype = (
                    affix_type_fn(cells, expanded[0][1])
                    if any(pos == affix_label for _, _, pos, _ in expanded)
                    else None
                )
                _write_split_rows(state, expanded, atype, tail)
        finally:
            deferred.close()
    return deferred.count


def _build_kaikki_pl_records_file(
    dst_root: Path,
    rels: tuple[str, str],
    inputs: list[TableContext],
    forced: tuple[list[int] | None, list[int] | None] = (None, None),
) -> tuple[_FileOutcome, _FileOutcome, list[dict[str, Any]]]:
    """Build plWiktionary records and affixes TSVs."""
    rec_rel, aff_rel = rels
    rec_target = dst_root / rec_rel
    aff_target = dst_root / aff_rel
    rec_target.parent.mkdir(parents=True, exist_ok=True)
    rec_tmp = rec_target.with_suffix(f"{rec_target.suffix}.tmp")
    aff_tmp = aff_target.with_suffix(f"{aff_target.suffix}.tmp")
    rec_header = [*NORMALIZED_COLUMNS, *_PL_TAIL_COLS]
    aff_header = [*AFFIX_NORMALIZED_COLUMNS, *_PL_TAIL_COLS]
    total_deferred = 0
    deferred_files: list[dict[str, Any]] = []
    with (
        rec_tmp.open("w", encoding="utf-8", newline="\n") as rec_writer,
        aff_tmp.open("w", encoding="utf-8", newline="\n") as aff_writer,
    ):
        rec_writer.write("\t".join(rec_header) + "\n")
        aff_writer.write("\t".join(aff_header) + "\n")
        state = _SplitState(
            rec_writer=rec_writer,
            aff_writer=aff_writer,
            rec_seen=set(),
            aff_seen=set(),
            rec_active=[False] * len(NORMALIZED_COLUMNS),
            aff_active=[False] * len(AFFIX_NORMALIZED_COLUMNS),
        )
        for ctx in inputs:
            part_deferred = _stream_kaikki_pl_part(state, ctx, dst_root)
            total_deferred += part_deferred
            if part_deferred:
                dpath = dst_root / "deferred" / ctx.rel
                deferred_files.append(
                    {
                        "path": f"deferred/{ctx.rel}",
                        "rows": part_deferred,
                        "bytes": dpath.stat().st_size,
                    }
                )
    rec_out, aff_out = _finalize_split_outputs(
        (rec_target, aff_target),
        (rec_header, aff_header),
        state,
        forced,
        total_deferred,
    )
    return rec_out, aff_out, deferred_files


def _pl_related_rel_label(tags: list[str]) -> str:
    tset = set(tags)
    for tag, code in (
        ("diminutive", "diminutive"),
        ("augmentative", "augmentative"),
        ("variant", "variant"),
        ("word-forming", "word_forming"),
    ):
        if tag in tset:
            return RELATION_TYPE_LABELS[code]
    return RELATION_TYPE_LABELS["related"]


def _write_kaikki_pl_relations_file(
    src_root: Path,
    dst_root: Path,
    rel: str,
    edge_specs: list[tuple[str, str, str]],
    headwords: list[str],
) -> tuple[int, int]:
    """Write deduplicated plWiktionary relations TSV with DIVIDER."""
    target = dst_root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    rel_schemas_path = (
        src_root / "kaikki_plwiktionary" / "related_tags_schemas.tsv"
    )
    rel_tag_labels: dict[str, str] = {}
    if rel_schemas_path.exists():
        raw_rel_schemas: dict[str, list[str]] = _read_json_id_map(
            rel_schemas_path, "schema_id", "tags"
        )
        rel_tag_labels = {
            k: _pl_related_rel_label(v) for k, v in raw_rel_schemas.items()
        }
    seen: set[str] = set()
    row_count = 0
    with target.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(f"source\ttarget\trelation_type\t{DIVIDER_COLUMN}\n")
        for edge_rel, target_col, rel_type in edge_specs:
            default_label = RELATION_TYPE_LABELS[rel_type]
            with (src_root / edge_rel).open(encoding="utf-8") as reader:
                header = split_tsv_line(reader.readline())
                if "record_row" not in header or target_col not in header:
                    msg = (
                        f"Missing required column(s) in {edge_rel}: "
                        f"record_row, {target_col}"
                    )
                    raise ValueError(msg)
                ri = header.index("record_row")
                ti = header.index(target_col)
                tag_i = (
                    header.index("tags_id")
                    if rel_type == "related" and "tags_id" in header
                    else None
                )
                for line in reader:
                    cells = split_tsv_line(line)
                    row_num = int(cells[ri])
                    if row_num < 1 or row_num > len(headwords):
                        msg = (
                            f"Invalid record_row {row_num} in {edge_rel} "
                            f"(expected 1..{len(headwords)})"
                        )
                        raise ValueError(msg)
                    src_lemma = headwords[row_num - 1]
                    # Keep dashes in etymology target (words + affixes).
                    tgt = unquote_json_str(cells[ti])
                    tid = cells[tag_i] if tag_i is not None else ""
                    rel_label = (
                        rel_tag_labels.get(tid, default_label)
                        if tid
                        else default_label
                    )
                    out_line = (
                        f"{src_lemma}\t{tgt}\t{rel_label}\t{DIVIDER_VALUE}\n"
                    )
                    if out_line in seen:
                        continue
                    seen.add(out_line)
                    writer.write(out_line)
                    row_count += 1
    return target.stat().st_size, row_count


def _pl_edge_node(
    records_node: dict[str, Any], path_keys: tuple[str, ...]
) -> dict[str, Any] | None:
    cur: Any = records_node
    for key in path_keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    if isinstance(cur, dict) and isinstance(cur.get("path"), str):
        return cur
    return None


def _collect_pl_edges(
    records_node: dict[str, Any],
) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    specs: tuple[tuple[tuple[str, ...], str, str], ...] = (
        (("related_table",), "word", "related"),
        (("etymology_tables", "links_file"), "display", "etymology"),
        (("related_table", "phrases_file"), "word", "phrase"),
    )
    full_edges: list[tuple[str, str, str]] = []
    sample_edges: list[tuple[str, str, str]] = []
    for keys, target_col, rel_type in specs:
        enode = _pl_edge_node(records_node, keys)
        if enode is None:
            continue
        full_edges.append((cast("str", enode["path"]), target_col, rel_type))
        sample = enode.get("sample_file")
        if isinstance(sample, dict) and isinstance(
            spath := sample.get("path"), str
        ):
            sample_edges.append((spath, target_col, rel_type))
    return full_edges, sample_edges


def _merge_kaikki_pl_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Restructure ``kaikki_plwiktionary`` into records + relations."""
    records_node = node["records"]
    rec_rel = cast("str", records_node["path"])
    full_records_path = src_root / rec_rel
    related_node = _pl_edge_node(records_node, ("related_table",))
    full_inputs = [
        TableContext(
            src_root=src_root,
            source="kaikki_plwiktionary",
            filename=PurePosixPath(rec_rel).name,
            rel=rec_rel,
            full_path=full_records_path,
        )
    ]
    sample_inputs: list[TableContext] = []
    if isinstance(rsample := records_node.get("sample_file"), dict) and (
        isinstance(rspath := rsample.get("path"), str)
    ):
        sample_inputs.append(
            TableContext(
                src_root=src_root,
                source="kaikki_plwiktionary",
                filename=PurePosixPath(rec_rel).name,
                rel=rspath,
                full_path=full_records_path,
            )
        )
    if related_node is not None:
        rel_path = cast("str", related_node["path"])
        full_inputs.append(
            TableContext(
                src_root=src_root,
                source="kaikki_plwiktionary",
                filename=PurePosixPath(rel_path).name,
                rel=rel_path,
                full_path=src_root / rel_path,
            )
        )
        if isinstance(lsamp := related_node.get("sample_file"), dict) and (
            isinstance(lspath := lsamp.get("path"), str)
        ):
            sample_inputs.append(
                TableContext(
                    src_root=src_root,
                    source="kaikki_plwiktionary",
                    filename=PurePosixPath(rel_path).name,
                    rel=lspath,
                    full_path=src_root / rel_path,
                )
            )
    aff_rel = str(PurePosixPath(rec_rel).with_name("affixes.tsv"))
    rec_out, aff_out, deferred_files = _build_kaikki_pl_records_file(
        dst_root, (rec_rel, aff_rel), full_inputs
    )
    out, total_rows, rec_cols, aff_cols = _build_split_summary(
        (rec_rel, aff_rel),
        (rec_out, aff_out),
        _PL_TAIL_COLS,
        deferred_files,
    )
    if sample_inputs and isinstance(
        rsample := records_node.get("sample_file"), dict
    ):
        srec_rel = cast("str", rsample["path"])
        saff_rel = str(PurePosixPath(srec_rel).with_name("sample_affixes.tsv"))
        srec_out, saff_out, _sdef = _build_kaikki_pl_records_file(
            dst_root,
            (srec_rel, saff_rel),
            sample_inputs,
            (rec_out.norm_idx, aff_out.norm_idx),
        )
        out["records"]["sample_file"] = {
            "path": srec_rel,
            "rows": srec_out.rows,
            "bytes": srec_out.size,
            "columns": rec_cols,
        }
        if "affixes" in out:
            out["affixes"]["sample_file"] = {
                "path": saff_rel,
                "rows": saff_out.rows,
                "bytes": saff_out.size,
                "columns": aff_cols,
            }
    full_edges, sample_edges = _collect_pl_edges(records_node)
    if full_edges:
        headwords = _read_pl_headwords(full_records_path)
        rel_out = str(PurePosixPath(rec_rel).with_name("relations.tsv"))
        rel_size, rel_rows = _write_kaikki_pl_relations_file(
            src_root, dst_root, rel_out, full_edges, headwords
        )
        rel_cols = ["source", "target", "relation_type", DIVIDER_COLUMN]
        rel_entry: dict[str, Any] = {
            "path": rel_out,
            "rows": rel_rows,
            "bytes": rel_size,
            "columns": rel_cols,
        }
        if sample_edges:
            srel_out = str(
                PurePosixPath(rec_rel).with_name("sample_relations.tsv")
            )
            ssize, srows = _write_kaikki_pl_relations_file(
                src_root, dst_root, srel_out, sample_edges, headwords
            )
            rel_entry["sample_file"] = {
                "path": srel_out,
                "rows": srows,
                "bytes": ssize,
                "columns": rel_cols,
            }
        out["relations"] = rel_entry
        total_rows += rel_rows
    return out, total_rows


def _read_uw_labels(path: Path) -> dict[str, str]:
    """Read ``label_id`` -> unquoted ``label`` map for UW tags."""
    with path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        if "label_id" not in header or "label" not in header:
            msg = f"Missing required column(s) in {path}: label_id, label"
            raise ValueError(msg)
        ki = header.index("label_id")
        vi = header.index("label")
        return {
            (cells := split_tsv_line(line))[ki]: unquote_json_str(cells[vi])
            for line in fh
            if line.strip()
        }


def _resolve_uw_tags(raw: str, labels: dict[str, str], rel: str) -> str:
    """Resolve JSON list of UW ``label_id`` values to Polish text."""
    if not raw:
        return ""
    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        msg = f"Invalid tags.label JSON list in {rel}: {raw}"
        raise TypeError(msg)
    out: list[str] = []
    for item in parsed:
        key = str(item)
        if key not in labels:
            msg = f"Unknown label_id {key!r} in {rel}"
            raise ValueError(msg)
        out.append(labels[key])
    return ", ".join(out)


def _uw_row_lemma(raw_row: str, headwords: list[str], rel: str) -> str:
    row_num = int(raw_row)
    if row_num < 1 or row_num > len(headwords):
        msg = (
            f"Invalid record_row {row_num} in {rel} "
            f"(expected 1..{len(headwords)})"
        )
        raise ValueError(msg)
    return headwords[row_num - 1]


def _uw_col_idx(
    header: list[str], cols: tuple[str, ...], rel: str
) -> list[int]:
    if missing := [c for c in cols if c not in header]:
        msg = f"Missing required column(s) in {rel}: {', '.join(missing)}"
        raise ValueError(msg)
    return [header.index(c) for c in cols]


def _read_uw_records(
    src_root: Path, rel: str, labels: dict[str, str]
) -> tuple[list[str], list[tuple[str, str]]]:
    """Read 1-based headwords and resolved tag labels from records."""
    headwords: list[str] = []
    lemmas: list[tuple[str, str]] = []
    with (src_root / rel).open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        hi, ti = _uw_col_idx(header, ("headword", "tags.label"), rel)
        for line in fh:
            cells = split_tsv_line(line)
            hw = unquote_json_str(cells[hi])
            tags = _resolve_uw_tags(cells[ti], labels, rel)
            headwords.append(hw)
            lemmas.append((hw, tags))
    return headwords, lemmas


def _read_uw_attested(
    src_root: Path, rel: str, headwords: list[str]
) -> list[tuple[str, str]]:
    """Read unquoted ``(form, source_lemma)`` pairs."""
    pairs: list[tuple[str, str]] = []
    with (src_root / rel).open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ri, fi = _uw_col_idx(header, ("record_row", "form"), rel)
        for line in fh:
            cells = split_tsv_line(line)
            lemma = _uw_row_lemma(cells[ri], headwords, rel)
            pairs.append((unquote_json_str(cells[fi]), lemma))
    return pairs


def _read_uw_redirects(
    src_root: Path, rel: str, labels: dict[str, str]
) -> tuple[list[tuple[str, str]], list[str], list[tuple[str, str, str]]]:
    """Read labeled headwords, targets, and redirect triples."""
    labeled: list[tuple[str, str]] = []
    targets: list[str] = []
    triples: list[tuple[str, str, str]] = []
    with (src_root / rel).open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        hi, ti, li = _uw_col_idx(
            header, ("headword", "target", "tags.label"), rel
        )
        for line in fh:
            cells = split_tsv_line(line)
            hw = unquote_json_str(cells[hi])
            tgt = unquote_json_str(cells[ti])
            tags = _resolve_uw_tags(cells[li], labels, rel)
            labeled.append((hw, tags))
            if tgt:
                targets.append(tgt)
            triples.append((hw, tgt, "redirect"))
    return labeled, targets, triples


def _read_uw_edge_table(
    src_root: Path,
    rel: str,
    target_col: str,
    rel_type: str,
    headwords: list[str],
) -> tuple[list[str], list[tuple[str, str, str]]]:
    """Read targets and ``(source_lemma, target, rel_type)`` triples."""
    targets: list[str] = []
    triples: list[tuple[str, str, str]] = []
    with (src_root / rel).open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ri, ti = _uw_col_idx(header, ("record_row", target_col), rel)
        for line in fh:
            cells = split_tsv_line(line)
            src_lemma = _uw_row_lemma(cells[ri], headwords, rel)
            tgt = unquote_json_str(cells[ti])
            if tgt:
                targets.append(tgt)
            triples.append((src_lemma, tgt, rel_type))
    return targets, triples


def _write_uw_records_file(
    target: Path,
    labeled: list[tuple[str, str]],
    unlabeled: list[str],
    attested: list[tuple[str, str]],
) -> tuple[int, int]:
    """Write deduplicated UW records with POS and word-formation."""
    target.parent.mkdir(parents=True, exist_ok=True)
    seen_lines: set[str] = set()
    seen_lemmas: set[str] = set()
    row_count = 0
    with target.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(f"form\tlemma\tpos\tsłowotwórstwo\t{DIVIDER_COLUMN}\n")
        for lemma, tags in labeled:
            pos = infer_uw_pos(tags)
            wf = infer_uw_word_formation(tags)
            if not pos and not wf:
                continue
            out = f"\t{lemma}\t{pos}\t{wf}\t{DIVIDER_VALUE}\n"
            if out in seen_lines:
                continue
            seen_lines.add(out)
            seen_lemmas.add(lemma)
            writer.write(out)
            row_count += 1
        for form, lemma in attested:
            out = f"{form}\t{lemma}\t\t\t{DIVIDER_VALUE}\n"
            if out in seen_lines:
                continue
            seen_lines.add(out)
            writer.write(out)
            row_count += 1
        for lemma in (
            *(
                lm
                for lm, tags in labeled
                if not (infer_uw_pos(tags) or infer_uw_word_formation(tags))
            ),
            *unlabeled,
        ):
            if not lemma or lemma in seen_lemmas:
                continue
            seen_lemmas.add(lemma)
            writer.write(f"\t{lemma}\t\t\t{DIVIDER_VALUE}\n")
            row_count += 1
    return target.stat().st_size, row_count


def _write_uw_relations_file(
    target: Path, triples: list[tuple[str, str, str]]
) -> tuple[int, int]:
    """Write deduplicated relations TSV with canonical Polish labels."""
    target.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    row_count = 0
    with target.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write(f"source\ttarget\trelation_type\t{DIVIDER_COLUMN}\n")
        for src_lemma, tgt, rel_type in triples:
            rel_label = RELATION_TYPE_LABELS[rel_type]
            out = f"{src_lemma}\t{tgt}\t{rel_label}\t{DIVIDER_VALUE}\n"
            if out in seen:
                continue
            seen.add(out)
            writer.write(out)
            row_count += 1
    return target.stat().st_size, row_count


def _uw_cleanup_path(records_node: dict[str, Any], key: str) -> str | None:
    sub = _pl_edge_node(records_node, ("uw_cleanup", "tables", key))
    return cast("str", sub["path"]) if sub is not None else None


def _uw_labels_path(records_node: dict[str, Any], rec_rel: str) -> Path:
    sub = _pl_edge_node(records_node, ("dictionary_columns", "tags.label"))
    if sub is not None:
        return Path(cast("str", sub["path"]))
    return Path(str(PurePosixPath(rec_rel).with_name("tags_labels.tsv")))


def _merge_obserwatorium_uw_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Restructure ``obserwatorium_uw`` into records + relations."""
    records_node = node["records"]
    rec_rel = cast("str", records_node["path"])
    labels = _read_uw_labels(src_root / _uw_labels_path(records_node, rec_rel))
    headwords, rec_labeled = _read_uw_records(src_root, rec_rel, labels)
    attested_rel = _uw_cleanup_path(records_node, "attested_forms")
    attested = (
        _read_uw_attested(src_root, attested_rel, headwords)
        if attested_rel is not None
        else []
    )
    labeled: list[tuple[str, str]] = list(rec_labeled)
    unlabeled: list[str] = []
    triples: list[tuple[str, str, str]] = []
    redir_node = _pl_edge_node(node, ("redirects",))
    if redir_node is not None:
        rd_lab, rd_tgt, rd_tri = _read_uw_redirects(
            src_root, cast("str", redir_node["path"]), labels
        )
        labeled.extend(rd_lab)
        unlabeled.extend(rd_tgt)
        triples.extend(rd_tri)
    for key, target_col, rel_type in (
        ("references", "target", "reference"),
        ("variants", "variant", "variant"),
    ):
        edge_rel = _uw_cleanup_path(records_node, key)
        if edge_rel is None:
            continue
        tgts, edge_tri = _read_uw_edge_table(
            src_root, edge_rel, target_col, rel_type, headwords
        )
        unlabeled.extend(tgts)
        triples.extend(edge_tri)
    rec_size, rec_rows = _write_uw_records_file(
        dst_root / rec_rel, labeled, unlabeled, attested
    )
    rel_out = str(PurePosixPath(rec_rel).with_name("relations.tsv"))
    rel_size, rel_rows = _write_uw_relations_file(dst_root / rel_out, triples)
    out: dict[str, Any] = {
        "records": {
            "path": rec_rel,
            "storage": "local",
            "rows": rec_rows,
            "bytes": rec_size,
            "columns": [
                "form",
                "lemma",
                "pos",
                "słowotwórstwo",
                DIVIDER_COLUMN,
            ],
        },
        "relations": {
            "path": rel_out,
            "storage": "local",
            "rows": rel_rows,
            "bytes": rel_size,
            "columns": ["source", "target", "relation_type", DIVIDER_COLUMN],
        },
    }
    return out, rec_rows + rel_rows


_PLWN_REL_SPECS: dict[str, tuple[str, bool]] = {
    "derivation": ("derivation", False),
    "diminutive:plwn:56": ("diminutive", True),
    "augmentative:plwn:57": ("augmentative", True),
    "feminine": ("feminine", True),
    "other:plwn:3587": ("masculine", True),
    "young": ("young", True),
    "simple_aspect_pi": ("simple_aspect_pi", False),
    "secondary_aspect_pi": ("secondary_aspect_pi", False),
    "other:plwn:195": ("pertainym", False),
}
_PLWN_REL_COLS: list[str] = [
    "source",
    "target",
    "relation_type",
    "source_pos",
    "target_pos",
    DIVIDER_COLUMN,
]


def _load_plwn_lookups(
    plwn_dir: Path,
) -> tuple[list[tuple[str, str]], list[int], list[str]]:
    entries: list[tuple[str, str]] = []
    with (plwn_dir / "lexical_entries.tsv").open(encoding="utf-8") as fh:
        hdr = split_tsv_line(fh.readline())
        wi, pi = _uw_col_idx(
            hdr, ("written_form", "part_of_speech"), "lexical_entries.tsv"
        )
        for line in fh:
            if not line.strip():
                continue
            c = split_tsv_line(line)
            pos = POS_LABELS.get(PLWORDNET_POS_MAP.get(c[pi], ""), "")
            entries.append((c[wi], pos))
    senses: list[int] = []
    with (plwn_dir / "senses.tsv").open(encoding="utf-8") as fh:
        hdr = split_tsv_line(fh.readline())
        (ei,) = _uw_col_idx(hdr, ("entry_row",), "senses.tsv")
        for line in fh:
            if not line.strip():
                continue
            senses.append(int(split_tsv_line(line)[ei]))
    rel_types: list[str] = []
    with (plwn_dir / "relation_types.tsv").open(encoding="utf-8") as fh:
        hdr = split_tsv_line(fh.readline())
        (ri,) = _uw_col_idx(hdr, ("relation",), "relation_types.tsv")
        for line in fh:
            if not line.strip():
                continue
            rel_types.append(split_tsv_line(line)[ri])
    return entries, senses, rel_types


def _write_plwn_relations_file(
    src_path: Path,
    target: Path,
    lookups: tuple[list[tuple[str, str]], list[int], list[str]],
) -> tuple[int, int]:
    entries, senses, rel_types = lookups
    target.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    rows = 0
    with (
        src_path.open(encoding="utf-8") as fh,
        target.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        hdr = split_tsv_line(fh.readline())
        si, ri, ti = _uw_col_idx(
            hdr, ("sense_row", "relation_row", "target_row"), str(src_path)
        )
        writer.write("\t".join(_PLWN_REL_COLS) + "\n")
        for line in fh:
            c = split_tsv_line(line)
            raw_rel = rel_types[int(c[ri]) - 1]
            spec = _PLWN_REL_SPECS.get(raw_rel)
            if spec is None:
                continue
            rel_code, reverse = spec
            src_w, src_p = entries[senses[int(c[si]) - 1] - 1]
            tgt_w, tgt_p = entries[senses[int(c[ti]) - 1] - 1]
            if reverse:
                src_w, tgt_w = tgt_w, src_w
                src_p, tgt_p = tgt_p, src_p
            if rel_code == "derivation" and src_w == tgt_w:
                continue
            rlbl = RELATION_TYPE_LABELS[rel_code]
            out = (
                f"{src_w}\t{tgt_w}\t{rlbl}\t{src_p}\t{tgt_p}"
                f"\t{DIVIDER_VALUE}\n"
            )
            if out in seen:
                continue
            seen.add(out)
            writer.write(out)
            rows += 1
    return target.stat().st_size, rows


def _merge_plwordnet_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Emit ``plwordnet`` records and morphological relations TSVs."""
    src_node = node["lexical_entries"]
    dropped, front, ctx, outcome = _copy_own_file(
        src_root, dst_root, src_node, "plwordnet"
    )
    out_rel = str(PurePosixPath(ctx.rel).with_name("records.tsv"))
    (dst_root / ctx.rel).replace(dst_root / out_rel)
    norm_cols = [NORMALIZED_COLUMNS[i] for i in (outcome.norm_idx or ())]
    columns = [*norm_cols, DIVIDER_COLUMN]
    entry: dict[str, Any] = {
        "path": out_rel,
        "rows": outcome.rows,
        "bytes": outcome.size,
        "columns": columns,
    }
    if "storage" in src_node:
        entry["storage"] = src_node["storage"]
    sample = src_node.get("sample_file")
    if isinstance(sample, dict) and isinstance(
        spath := sample.get("path"), str
    ):
        s_out_rel = str(PurePosixPath(spath).with_name("sample_records.tsv"))
        s_ctx = TableContext(
            src_root=src_root,
            source="plwordnet",
            filename=ctx.filename,
            rel=spath,
            full_path=ctx.full_path,
        )
        s_dropped = (
            dropped
            if "sources" in (src_node.get("columns") or ())
            else dropped | frozenset({"sources"})
        )
        s_outcome = _copy_file(
            s_ctx,
            dst_root,
            s_dropped,
            front,
            forced_norm_idx=outcome.norm_idx,
        )
        (dst_root / spath).replace(dst_root / s_out_rel)
        s_entry: dict[str, Any] = {
            "path": s_out_rel,
            "rows": s_outcome.rows,
            "bytes": s_outcome.size,
            "columns": columns,
        }
        if "storage" in sample:
            s_entry["storage"] = sample["storage"]
        entry["sample_file"] = s_entry
    out: dict[str, Any] = {"records": entry}
    total_rows = outcome.rows
    plwn_dir = src_root / "plwordnet"
    req_rel = (
        plwn_dir / "sense_relations.tsv",
        plwn_dir / "senses.tsv",
        plwn_dir / "relation_types.tsv",
    )
    if all(p.exists() for p in req_rel):
        lookups = _load_plwn_lookups(plwn_dir)
        rel_out = str(PurePosixPath(out_rel).with_name("relations.tsv"))
        rsize, rrows = _write_plwn_relations_file(
            req_rel[0], dst_root / rel_out, lookups
        )
        rel_entry: dict[str, Any] = {
            "path": rel_out,
            "rows": rrows,
            "bytes": rsize,
            "columns": _PLWN_REL_COLS,
        }
        if "storage" in src_node:
            rel_entry["storage"] = src_node["storage"]
        samp_sr = plwn_dir / "sample_sense_relations.tsv"
        if samp_sr.exists():
            srel_out = str(
                PurePosixPath(out_rel).with_name("sample_relations.tsv")
            )
            ssize, srows = _write_plwn_relations_file(
                samp_sr, dst_root / srel_out, lookups
            )
            sr_entry: dict[str, Any] = {
                "path": srel_out,
                "rows": srows,
                "bytes": ssize,
                "columns": _PLWN_REL_COLS,
            }
            if isinstance(sample, dict) and "storage" in sample:
                sr_entry["storage"] = sample["storage"]
            rel_entry["sample_file"] = sr_entry
        out["relations"] = rel_entry
        total_rows += rrows
    return out, total_rows


def _read_affix_example_triples(
    src_path: Path, lemma_col: str
) -> list[tuple[str, str, str]]:
    """Read ``example`` and suffix ``variant`` triples."""
    rel = str(src_path)
    triples: list[tuple[str, str, str]] = []
    with src_path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        li, ei = _uw_col_idx(header, (lemma_col, "examples"), rel)
        mi = (
            header.index("meaning_en")
            if lemma_col == "suffix" and "meaning_en" in header
            else None
        )
        for line in fh:
            cells = split_tsv_line(line)
            lemma = normalize_affix_text(cells[li])
            raw_ex = cells[ei]
            if raw_ex:
                for item in raw_ex.split(","):
                    target = item.strip()
                    if target:
                        triples.append((lemma, target, "example"))
            if mi is not None and cells[mi]:
                triples.extend(
                    (lemma, normalize_affix_text(base), "variant")
                    for base in extract_suffix_variants(cells[mi])
                )
    return triples


def _build_affix_relations_entry(
    dst_root: Path,
    rec_rel: str,
    rec_src_path: Path,
    lemma_col: str,
    sample_info: tuple[Path, str | None] | None = None,
) -> tuple[dict[str, Any], int]:
    rel_out = str(PurePosixPath(rec_rel).with_name("relations.tsv"))
    rel_cols = ["source", "target", "relation_type", DIVIDER_COLUMN]
    triples = _read_affix_example_triples(rec_src_path, lemma_col)
    rsize, rrows = _write_uw_relations_file(dst_root / rel_out, triples)
    entry: dict[str, Any] = {
        "path": rel_out,
        "rows": rrows,
        "bytes": rsize,
        "columns": rel_cols,
    }
    if sample_info is not None:
        sample_src_path, sample_storage = sample_info
        srel_out = str(
            PurePosixPath(rec_rel).with_name("sample_relations.tsv")
        )
        striples = _read_affix_example_triples(sample_src_path, lemma_col)
        ssize, srows = _write_uw_relations_file(dst_root / srel_out, striples)
        s_entry: dict[str, Any] = {
            "path": srel_out,
            "rows": srows,
            "bytes": ssize,
            "columns": rel_cols,
        }
        if sample_storage is not None:
            s_entry["storage"] = sample_storage
        entry["sample_file"] = s_entry
    return entry, rrows


def _build_prefixes_affixes_file(
    target: Path, src_path: Path
) -> tuple[int, int]:
    target.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    rows = 0
    with (
        src_path.open(encoding="utf-8") as fh,
        target.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        header = split_tsv_line(fh.readline())
        (pi,) = _uw_col_idx(header, ("prefix",), str(src_path))
        writer.write(f"affix\taffix_type\t{DIVIDER_COLUMN}\n")
        for line in fh:
            prefix = normalize_affix_text(split_tsv_line(line)[pi])
            out = f"{prefix}\tprefiks\t{DIVIDER_VALUE}\n"
            if out in seen:
                continue
            seen.add(out)
            writer.write(out)
            rows += 1
    return target.stat().st_size, rows


def _merge_wiktionary_prefixes_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Emit ``wiktionary_prefixes`` as ``affixes`` and ``relations``."""
    rec_node = node["records"]
    rec_rel = cast("str", rec_node["path"])
    rec_src = src_root / rec_rel
    aff_rel = str(PurePosixPath(rec_rel).with_name("affixes.tsv"))
    size, rows = _build_prefixes_affixes_file(dst_root / aff_rel, rec_src)
    cols = ["affix", "affix_type", DIVIDER_COLUMN]
    aff_entry: dict[str, Any] = {
        "path": aff_rel,
        "rows": rows,
        "bytes": size,
        "columns": cols,
    }
    if "storage" in rec_node:
        aff_entry["storage"] = rec_node["storage"]
    rsample = rec_node.get("sample_file")
    sample_src: Path | None = None
    sample_storage: str | None = None
    if isinstance(rsample, dict) and isinstance(
        srel := rsample.get("path"), str
    ):
        sample_src = src_root / srel
        saff_rel = str(PurePosixPath(srel).with_name("sample_affixes.tsv"))
        sample_storage = (
            cast("str", rsample["storage"]) if "storage" in rsample else None
        )
        ssize, srows = _build_prefixes_affixes_file(
            dst_root / saff_rel, sample_src
        )
        s_entry: dict[str, Any] = {
            "path": saff_rel,
            "rows": srows,
            "bytes": ssize,
            "columns": cols,
        }
        if sample_storage is not None:
            s_entry["storage"] = sample_storage
        aff_entry["sample_file"] = s_entry
    rel_entry, rel_rows = _build_affix_relations_entry(
        dst_root,
        rec_rel,
        rec_src,
        "prefix",
        (sample_src, sample_storage) if sample_src is not None else None,
    )
    return {"affixes": aff_entry, "relations": rel_entry}, rows + rel_rows


_SUF_TAIL_COLS: list[str] = [DIVIDER_COLUMN, "kind"]


def _emit_suffix_row(
    writer: IO[str],
    seen: set[str],
    active: list[bool],
    lead: tuple[str, str, str, str],
    ctag_and_tail: tuple[str, str],
) -> int:
    ctag, tail = ctag_and_tail
    form_v, aff_v, atype, target_pos = lead
    written = 0
    for feat_cols in split_ctag_columns(ctag):
        out = f"{form_v}\t{aff_v}\t{atype}\t{target_pos}\t{feat_cols}{tail}"
        if out in seen:
            continue
        seen.add(out)
        _mark_active(active, lead, feat_cols)
        writer.write(out)
        written += 1
    return written


def _write_suffixes_affixes_part(
    writer: IO[str],
    src_path: Path,
    seen: set[str],
    active: list[bool],
) -> int:
    rel = str(src_path)
    written = 0
    with src_path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        si, ki = _uw_col_idx(header, ("suffix", "kind"), rel)
        mi = header.index("meaning_en") if "meaning_en" in header else None
        for line in fh:
            cells = split_tsv_line(line)
            suffix = normalize_affix_text(cells[si])
            kind = cells[ki]
            meaning = cells[mi] if mi is not None else ""
            base_target_pos = infer_suffix_target_pos(meaning)
            base_tail = f"\t{DIVIDER_VALUE}\t{kind}\n"
            written += _emit_suffix_row(
                writer,
                seen,
                active,
                ("", suffix, "sufiks", base_target_pos),
                ("", base_tail),
            )
            if "suffix_form" in kind and meaning:
                ftail = f"\t{DIVIDER_VALUE}\tsuffix_form\n"
                for lemma, pos, ctag in expand_suffix_meaning_entries(meaning):
                    fv = suffix if lemma else ""
                    av = normalize_affix_text(lemma) if lemma else suffix
                    written += _emit_suffix_row(
                        writer,
                        seen,
                        active,
                        (fv, av, "sufiks", pos),
                        (ctag, ftail),
                    )
    return written


def _write_suffix_forms_part(
    writer: IO[str],
    src_path: Path,
    seen: set[str],
    active: list[bool],
) -> int:
    rel = str(src_path)
    written = 0
    with src_path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        si, mi = _uw_col_idx(header, ("suffix", "meaning_en"), rel)
        tail = f"\t{DIVIDER_VALUE}\tsuffix_form\n"
        for line in fh:
            cells = split_tsv_line(line)
            suffix = normalize_affix_text(cells[si])
            meaning = cells[mi]
            entries = expand_suffix_meaning_entries(meaning) or [("", "", "")]
            for lemma, pos, ctag in entries:
                fv = suffix if lemma else ""
                av = normalize_affix_text(lemma) if lemma else suffix
                written += _emit_suffix_row(
                    writer,
                    seen,
                    active,
                    (fv, av, "sufiks", pos),
                    (ctag, tail),
                )
    return written


def _build_suffixes_merged_file(
    target: Path,
    records_path: Path,
    forms_path: Path | None,
    forced_idx: list[int] | None = None,
) -> _FileOutcome:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(f"{target.suffix}.tmp")
    full_header = [*AFFIX_NORMALIZED_COLUMNS, *_SUF_TAIL_COLS]
    seen: set[str] = set()
    active = [False] * len(AFFIX_NORMALIZED_COLUMNS)
    rows = 0
    with tmp_path.open("w", encoding="utf-8", newline="\n") as writer:
        writer.write("\t".join(full_header) + "\n")
        rows += _write_suffixes_affixes_part(
            writer, records_path, seen, active
        )
        if forms_path is not None:
            rows += _write_suffix_forms_part(writer, forms_path, seen, active)
    return _finalize_norm_file(
        tmp_path,
        target,
        full_header,
        (active, forced_idx, AFFIX_NORMALIZED_COLUMNS, rows, 0),
    )


def _merge_wiktionary_suffixes_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Emit ``wiktionary_suffixes`` as ``affixes`` and ``relations``."""
    rec_node = node["records"]
    rec_rel = cast("str", rec_node["path"])
    rec_src = src_root / rec_rel
    aff_rel = str(PurePosixPath(rec_rel).with_name("affixes.tsv"))
    forms_node = _pl_edge_node(node, ("suffix_forms",))
    forms_path = (
        src_root / cast("str", forms_node["path"])
        if forms_node is not None
        else None
    )
    outcome = _build_suffixes_merged_file(
        dst_root / aff_rel, rec_src, forms_path
    )
    cols = [
        *(AFFIX_NORMALIZED_COLUMNS[i] for i in (outcome.norm_idx or ())),
        *_SUF_TAIL_COLS,
    ]
    entry: dict[str, Any] = {
        "path": aff_rel,
        "rows": outcome.rows,
        "bytes": outcome.size,
        "columns": cols,
    }
    if "storage" in rec_node:
        entry["storage"] = rec_node["storage"]
    rsample = rec_node.get("sample_file")
    sample_src: Path | None = None
    sample_storage: str | None = None
    if isinstance(rsample, dict) and isinstance(
        srel := rsample.get("path"), str
    ):
        sample_src = src_root / srel
        saff_rel = str(PurePosixPath(srel).with_name("sample_affixes.tsv"))
        sample_storage = (
            cast("str", rsample["storage"]) if "storage" in rsample else None
        )
        fsample = forms_node.get("sample_file") if forms_node else None
        sforms_path = (
            src_root / cast("str", fsample["path"])
            if isinstance(fsample, dict)
            and isinstance(fsample.get("path"), str)
            else None
        )
        s_outcome = _build_suffixes_merged_file(
            dst_root / saff_rel, sample_src, sforms_path, outcome.norm_idx
        )
        s_entry: dict[str, Any] = {
            "path": saff_rel,
            "rows": s_outcome.rows,
            "bytes": s_outcome.size,
            "columns": cols,
        }
        if sample_storage is not None:
            s_entry["storage"] = sample_storage
        entry["sample_file"] = s_entry
    rel_entry, rel_rows = _build_affix_relations_entry(
        dst_root,
        rec_rel,
        rec_src,
        "suffix",
        (sample_src, sample_storage) if sample_src is not None else None,
    )
    return {"affixes": entry, "relations": rel_entry}, outcome.rows + rel_rows


_MORPHYNET_AFFIX_RELATIONS: dict[str, str] = {
    "suffix": RELATION_TYPE_LABELS["derivation_suffix"],
    "prefix": RELATION_TYPE_LABELS["derivation_prefix"],
}


def _build_morphynet_files(
    src_path: Path,
    rec_target: Path,
    rel_target: Path,
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Split MorphyNet derivational rows into records and relations."""
    rel = str(src_path)
    rec_target.parent.mkdir(parents=True, exist_ok=True)
    seen_rec: set[str] = set()
    seen_rel: set[str] = set()
    rec_rows = 0
    rel_rows = 0
    req = (
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
    )
    with (
        src_path.open(encoding="utf-8") as fh,
        rec_target.open("w", encoding="utf-8", newline="\n") as rec_out,
        rel_target.open("w", encoding="utf-8", newline="\n") as rel_out,
    ):
        header = split_tsv_line(fh.readline())
        sw, tw, sp, tp, mi, ai = _uw_col_idx(header, req, rel)
        rec_out.write(f"lemma\tpos\t{DIVIDER_COLUMN}\n")
        rel_out.write(
            "\t".join((*RELATION_NORMALIZED_COLUMNS, DIVIDER_COLUMN)) + "\n"
        )
        for line in fh:
            cells = split_tsv_line(line)
            affix = cells[ai]
            rel_type = _MORPHYNET_AFFIX_RELATIONS.get(affix)
            if rel_type is None:
                msg = f"Unknown MorphyNet affix_type {affix!r} in {rel}"
                raise ValueError(msg)
            src_word, tgt_word = cells[sw], cells[tw]
            src_pos = normalize_morphynet_pos(cells[sp])
            tgt_pos = normalize_morphynet_pos(cells[tp])
            for lemma, pos in ((src_word, src_pos), (tgt_word, tgt_pos)):
                rec_line = f"{lemma}\t{pos}\t{DIVIDER_VALUE}\n"
                if rec_line not in seen_rec:
                    seen_rec.add(rec_line)
                    rec_out.write(rec_line)
                    rec_rows += 1
            norm_affix = normalize_affix_text(cells[mi])
            rel_line = (
                f"{src_word}\t{tgt_word}\t{rel_type}\t"
                f"{src_pos}\t{tgt_pos}\t{norm_affix}\t{DIVIDER_VALUE}\n"
            )
            if rel_line not in seen_rel:
                seen_rel.add(rel_line)
                rel_out.write(rel_line)
                rel_rows += 1
    return (
        (rec_target.stat().st_size, rec_rows),
        (rel_target.stat().st_size, rel_rows),
    )


def _merge_morphynet_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Restructure ``morphynet`` into records and relations TSVs."""
    rec_node = node["records"]
    rec_rel = cast("str", rec_node["path"])
    rel_out = str(PurePosixPath(rec_rel).with_name("relations.tsv"))
    (rec_size, rec_rows), (rel_size, rel_rows) = _build_morphynet_files(
        src_root / rec_rel, dst_root / rec_rel, dst_root / rel_out
    )
    rec_cols = ["lemma", "pos", DIVIDER_COLUMN]
    rel_cols = [*RELATION_NORMALIZED_COLUMNS, DIVIDER_COLUMN]
    rec_entry: dict[str, Any] = {
        "path": rec_rel,
        "rows": rec_rows,
        "bytes": rec_size,
        "columns": rec_cols,
    }
    rel_entry: dict[str, Any] = {
        "path": rel_out,
        "rows": rel_rows,
        "bytes": rel_size,
        "columns": rel_cols,
    }
    if "storage" in rec_node:
        rec_entry["storage"] = rec_node["storage"]
        rel_entry["storage"] = rec_node["storage"]
    rsample = rec_node.get("sample_file")
    if isinstance(rsample, dict) and isinstance(
        srec_rel := rsample.get("path"), str
    ):
        srel_out = str(
            PurePosixPath(srec_rel).with_name("sample_relations.tsv")
        )
        (srec_size, srec_rows), (srel_size, srel_rows) = (
            _build_morphynet_files(
                src_root / srec_rel, dst_root / srec_rel, dst_root / srel_out
            )
        )
        srec_entry: dict[str, Any] = {
            "path": srec_rel,
            "rows": srec_rows,
            "bytes": srec_size,
            "columns": rec_cols,
        }
        srel_entry: dict[str, Any] = {
            "path": srel_out,
            "rows": srel_rows,
            "bytes": srel_size,
            "columns": rel_cols,
        }
        if "storage" in rsample:
            srec_entry["storage"] = rsample["storage"]
            srel_entry["storage"] = rsample["storage"]
        rec_entry["sample_file"] = srec_entry
        rel_entry["sample_file"] = srel_entry
    return {"records": rec_entry, "relations": rel_entry}, rec_rows + rel_rows


def _read_wfn_word_map(src_path: Path) -> dict[str, str]:
    """Read ``node_id -> word`` map; fail on conflicting duplicates."""
    rel = str(src_path)
    word_by_id: dict[str, str] = {}
    with src_path.open(encoding="utf-8") as fh:
        header = split_tsv_line(fh.readline())
        ni, wi = _uw_col_idx(header, ("node_id", "word"), rel)
        for line in fh:
            cells = split_tsv_line(line)
            node_id, word = cells[ni], cells[wi]
            existing = word_by_id.get(node_id)
            if existing is not None and existing != word:
                msg = (
                    f"Conflicting node_id {node_id!r} in {rel}: "
                    f"{existing!r} vs {word!r}"
                )
                raise ValueError(msg)
            word_by_id[node_id] = word
    return word_by_id


def _norm_wfn_node(word: str) -> str:
    return (
        normalize_affix_text(word)
        if normalize_polish_wfn_pos(word) == POS_LABELS["affix"]
        else word
    )


def _build_polish_wfn_files(
    src_path: Path,
    targets: tuple[Path, Path, Path],
    word_by_id: dict[str, str],
) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    """Split Polish WFN into records, affixes, and relations TSVs."""
    rec_target, aff_target, rel_target = targets
    rel = str(src_path)
    rec_target.parent.mkdir(parents=True, exist_ok=True)
    seen_rec: set[str] = set()
    seen_aff: set[str] = set()
    seen_rel: set[str] = set()
    counts = [0, 0, 0]
    affix_label = POS_LABELS["affix"]
    deriv_label = RELATION_TYPE_LABELS["derivation"]
    with (
        src_path.open(encoding="utf-8") as fh,
        rec_target.open("w", encoding="utf-8", newline="\n") as rec_out,
        aff_target.open("w", encoding="utf-8", newline="\n") as aff_out,
        rel_target.open("w", encoding="utf-8", newline="\n") as rel_out,
    ):
        header = split_tsv_line(fh.readline())
        _ni, wi, pi = _uw_col_idx(
            header, ("node_id", "word", "parent_id"), rel
        )
        rec_out.write(f"lemma\t{DIVIDER_COLUMN}\n")
        aff_out.write(f"affix\taffix_type\t{DIVIDER_COLUMN}\n")
        rel_out.write(f"source\ttarget\trelation_type\t{DIVIDER_COLUMN}\n")
        for line in fh:
            cells = split_tsv_line(line)
            word, parent_id = cells[wi], cells[pi]
            is_aff = normalize_polish_wfn_pos(word) == affix_label
            tgt_word = normalize_affix_text(word) if is_aff else word
            if is_aff:
                out_line = (
                    f"{tgt_word}\t{infer_affix_type(word)}\t{DIVIDER_VALUE}\n"
                )
                if out_line not in seen_aff:
                    seen_aff.add(out_line)
                    aff_out.write(out_line)
                    counts[1] += 1
            else:
                out_line = f"{word}\t{DIVIDER_VALUE}\n"
                if out_line not in seen_rec:
                    seen_rec.add(out_line)
                    rec_out.write(out_line)
                    counts[0] += 1
            if not parent_id:
                continue
            parent_word = word_by_id.get(parent_id)
            if parent_word is None:
                msg = f"Unknown parent_id {parent_id!r} in {rel}"
                raise ValueError(msg)
            src_word = _norm_wfn_node(parent_word)
            rline = f"{src_word}\t{tgt_word}\t{deriv_label}\t{DIVIDER_VALUE}\n"
            if rline not in seen_rel:
                seen_rel.add(rline)
                rel_out.write(rline)
                counts[2] += 1
    if counts[1] == 0:
        aff_target.unlink()
        aff_meta = (0, 0)
    else:
        aff_meta = (aff_target.stat().st_size, counts[1])
    return (
        (rec_target.stat().st_size, counts[0]),
        aff_meta,
        (rel_target.stat().st_size, counts[2]),
    )


def _merge_polish_wfn_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
) -> tuple[dict[str, Any], int]:
    """Restructure ``polish_wfn`` into records, affixes, relations."""
    rec_node = node["records"]
    rec_rel = cast("str", rec_node["path"])
    aff_out = str(PurePosixPath(rec_rel).with_name("affixes.tsv"))
    rel_out = str(PurePosixPath(rec_rel).with_name("relations.tsv"))
    full_src = src_root / rec_rel
    word_by_id = _read_wfn_word_map(full_src)
    (
        (rec_size, rec_rows),
        (aff_size, aff_rows),
        (rel_size, rel_rows),
    ) = _build_polish_wfn_files(
        full_src,
        (dst_root / rec_rel, dst_root / aff_out, dst_root / rel_out),
        word_by_id,
    )
    rec_cols = ["lemma", DIVIDER_COLUMN]
    aff_cols = ["affix", "affix_type", DIVIDER_COLUMN]
    rel_cols = ["source", "target", "relation_type", DIVIDER_COLUMN]
    rec_entry: dict[str, Any] = {
        "path": rec_rel,
        "rows": rec_rows,
        "bytes": rec_size,
        "columns": rec_cols,
    }
    rel_entry: dict[str, Any] = {
        "path": rel_out,
        "rows": rel_rows,
        "bytes": rel_size,
        "columns": rel_cols,
    }
    out: dict[str, Any] = {"records": rec_entry}
    aff_entry: dict[str, Any] | None = None
    if aff_rows > 0:
        aff_entry = {
            "path": aff_out,
            "rows": aff_rows,
            "bytes": aff_size,
            "columns": aff_cols,
        }
        out["affixes"] = aff_entry
    out["relations"] = rel_entry
    if "storage" in rec_node:
        for item in out.values():
            item["storage"] = rec_node["storage"]
    rsample = rec_node.get("sample_file")
    if isinstance(rsample, dict) and isinstance(
        srec_rel := rsample.get("path"), str
    ):
        saff_out = str(PurePosixPath(srec_rel).with_name("sample_affixes.tsv"))
        srel_out = str(
            PurePosixPath(srec_rel).with_name("sample_relations.tsv")
        )
        (
            (srec_size, srec_rows),
            (saff_size, saff_rows),
            (srel_size, srel_rows),
        ) = _build_polish_wfn_files(
            src_root / srec_rel,
            (dst_root / srec_rel, dst_root / saff_out, dst_root / srel_out),
            word_by_id,
        )
        srec_entry: dict[str, Any] = {
            "path": srec_rel,
            "rows": srec_rows,
            "bytes": srec_size,
            "columns": rec_cols,
        }
        srel_entry: dict[str, Any] = {
            "path": srel_out,
            "rows": srel_rows,
            "bytes": srel_size,
            "columns": rel_cols,
        }
        if "storage" in rsample:
            srec_entry["storage"] = rsample["storage"]
            srel_entry["storage"] = rsample["storage"]
        rec_entry["sample_file"] = srec_entry
        rel_entry["sample_file"] = srel_entry
        if aff_entry is not None and saff_rows > 0:
            saff_entry: dict[str, Any] = {
                "path": saff_out,
                "rows": saff_rows,
                "bytes": saff_size,
                "columns": aff_cols,
            }
            if "storage" in rsample:
                saff_entry["storage"] = rsample["storage"]
            aff_entry["sample_file"] = saff_entry
    return out, rec_rows + aff_rows + rel_rows


def _should_merge_polish_wfn(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "polish_wfn"
        and not has_path
        and ("polish_wfn", "records.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _should_merge_morphynet(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "morphynet"
        and not has_path
        and ("morphynet", "records.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _should_merge_wiktionary_prefixes(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "wiktionary_prefixes"
        and not has_path
        and ("wiktionary_prefixes", "records.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _should_merge_wiktionary_suffixes(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "wiktionary_suffixes"
        and not has_path
        and ("wiktionary_suffixes", "records.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _should_merge_plwordnet(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "plwordnet"
        and not has_path
        and ("plwordnet", "lexical_entries.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("lexical_entries"), dict)
        and isinstance(node["lexical_entries"].get("path"), str)
    )


def _should_merge_obserwatorium_uw(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "obserwatorium_uw"
        and not has_path
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _should_merge_kaikki_pl(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "kaikki_plwiktionary"
        and not has_path
        and ("kaikki_plwiktionary", "records.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _should_merge_kaikki_en(
    source: str, node: dict[str, Any], *, has_path: bool
) -> bool:
    return (
        source == "kaikki_enwiktionary"
        and not has_path
        and ("kaikki_enwiktionary", "records.tsv") in TABLE_DIVIDERS
        and isinstance(node.get("records"), dict)
        and isinstance(node["records"].get("path"), str)
    )


def _copy_own_if_kept(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    source: str,
    *,
    should_copy: bool,
) -> tuple[
    frozenset[str], tuple[str, ...] | None, TableContext | None, _FileOutcome
]:
    if not should_copy:
        return frozenset(), None, None, _FileOutcome(0, 0, 0, None)
    return _copy_own_file(src_root, dst_root, node, source)


def _maybe_merge_container(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    source: str,
    *,
    has_path: bool,
) -> tuple[dict[str, Any], int] | None:
    handlers = (
        (_should_merge_kaikki_en, _merge_kaikki_en_container),
        (_should_merge_kaikki_pl, _merge_kaikki_pl_container),
        (_should_merge_obserwatorium_uw, _merge_obserwatorium_uw_container),
        (_should_merge_plwordnet, _merge_plwordnet_container),
        (
            _should_merge_wiktionary_prefixes,
            _merge_wiktionary_prefixes_container,
        ),
        (
            _should_merge_wiktionary_suffixes,
            _merge_wiktionary_suffixes_container,
        ),
        (_should_merge_morphynet, _merge_morphynet_container),
        (_should_merge_polish_wfn, _merge_polish_wfn_container),
    )
    for pred, handler in handlers:
        if pred(source, node, has_path=has_path):
            return handler(src_root, dst_root, node)
    return None


def _copy_node(
    src_root: Path,
    dst_root: Path,
    node: dict[str, Any],
    *,
    source: str,
    allowed_files: frozenset[str] | None = None,
) -> tuple[dict[str, Any] | None, int]:
    """Copy or normalize non-deferred Stage 00b files under ``node``."""
    raw_path = node.get("path")
    has_path = isinstance(raw_path, str)
    if (
        merged := _maybe_merge_container(
            src_root, dst_root, node, source, has_path=has_path
        )
    ) is not None:
        return merged
    keep_own = not isinstance(raw_path, str) or _is_kept_path(
        raw_path, allowed_files
    )
    dropped, front, ctx, outcome = _copy_own_if_kept(
        src_root, dst_root, node, source, should_copy=has_path and keep_own
    )
    rows = outcome.rows
    copied: dict[str, Any] = {}
    for key, value in node.items():
        if key.startswith("deferred_") or (
            key == "derived_row_families"
            and front is not None
            and source in ("polimorf", "sgjp")
        ):
            continue
        if key == "sample_file" and isinstance(value, dict):
            if keep_own:
                copied[key] = _copy_sample(
                    ctx, dst_root, value, (dropped, front, outcome.norm_idx)
                )
        elif isinstance(value, dict):
            child, child_rows = _copy_node(
                src_root,
                dst_root,
                value,
                source=source,
                allowed_files=allowed_files,
            )
            if child is not None:
                copied[key] = child
                rows += 0 if has_path else child_rows
        elif keep_own:
            copied[key] = value
    if not copied:
        return None, 0
    _attach_deferred(copied, dst_root, ctx, outcome.deferred)
    final_outcome = _FileOutcome(
        outcome.size, rows, outcome.deferred, outcome.norm_idx
    )
    return (
        (_update_columns(copied, dropped, front, final_outcome), rows)
        if dropped or front is not None
        else (copied, rows)
    )


@dataclass(frozen=True, slots=True)
class ParsedSources(SourceTableResult):
    """Summary of the parsed source exports."""

    @staticmethod
    @atomic_stage(ParsedSourcesOptions)
    def parse(
        options: ParsedSourcesOptions | None = None,
    ) -> ParsedSources:
        """Normalize Stage 00b tables into Stage 00c TSV outputs."""
        t0 = time.perf_counter()
        opts = options if options is not None else ParsedSourcesOptions()
        summary_path = prepare_output_dir(opts.output_dir)
        summary = cast(
            "dict[str, Any]",
            load_yaml(
                (opts.source_words_dir / SUMMARY_FILENAME).read_text(
                    encoding="utf-8"
                )
            ),
        )
        available = summary["tables"]
        selected = (
            set(available) if opts.source_ids is None else opts.source_ids
        )
        SourceManifest.require_supported(selected)
        if opts.source_ids is not None:
            SourceManifest.select(opts.sources_dir, opts.source_ids)
        if missing := selected - available.keys():
            msg = f"Missing Stage 00b sources: {', '.join(sorted(missing))}"
            raise ValueError(msg)
        tables: dict[str, dict[str, Any]] = {}
        counts: dict[str, int] = {}
        enabled = COPIED_SOURCES | COPIED_SOURCE_TABLES.keys()
        for source in sorted(selected & enabled):
            allowed = COPIED_SOURCE_TABLES.get(source)
            copied, rows = _copy_node(
                opts.source_words_dir,
                opts.output_dir,
                available[source],
                source=source,
                allowed_files=allowed,
            )
            if copied is not None:
                tables[source] = copied
                counts[source] = rows
        write_summary_yaml(
            summary_path,
            {
                "stage": PARSED_SOURCES_DIRNAME,
                "description": (
                    "Stage 00c normalized TSV tables (records.tsv,"
                    " affixes.tsv, relations.tsv) with type-specific"
                    " normalized columns, single DIVIDER, and remaining"
                    " RAW columns."
                ),
                "tables": tables,
                "stats": {
                    "per_source": counts,
                    "total_records": sum(counts.values()),
                },
            },
            public_keys=("stats",),
        )
        return ParsedSources(
            summary_path=summary_path,
            sources=len(tables),
            records=sum(counts.values()),
            elapsed_seconds=round(time.perf_counter() - t0, 2),
        )
