"""Text normalization, cleaning, and routing for Stage 00c TSVs."""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import IO, TYPE_CHECKING, Any, Literal

from polmorfex.core.filters.functions import (
    contains_non_latin_letter,
    has_reserved_character,
    is_code_or_id,
    is_combining_form,
    is_multiword,
    is_number_with_unit,
    is_url_or_email,
)
from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.parsed_sources.constants import (
    AFFIX_NORMALIZED_COLUMNS,
    DIVIDER_COLUMN,
    NORMALIZED_COLUMNS,
    POS_FEATURE_ALLOWED,
    POS_FEATURE_FORBIDDEN,
    POS_LABELS,
    RELATION_NORMALIZED_COLUMNS,
    RELATION_TYPE_LABELS,
)

if TYPE_CHECKING:
    from pathlib import Path

TableKind = Literal["records", "affixes", "relations"]

_ALLOWED_LETTERS_STR = (
    "aąbcćdeęfghijklłmnńoóprsśtuwyzźżqvxAĄBCĆDEĘFGHIJKLŁMNŃOÓPRSŚTUWYZŹŻQVX"
)
ALLOWED_LETTERS: frozenset[str] = frozenset(_ALLOWED_LETTERS_STR)
_CLEAN_WORD_RE = re.compile(rf"^[{_ALLOWED_LETTERS_STR}]+$")
_PLACEHOLDER_RE = re.compile(r"_[A-ZĄĆĘŁŃÓŚŹŻ]{2,}")
_BAD_UNICODE_CATS: frozenset[str] = frozenset({"Mn", "Mc", "Me", "Cf", "Cc"})
_ASCII_DEL = 127
_ASCII_SPACE = 32
_DEFERRED_RELATION_TYPES: dict[str, str] = {
    **dict.fromkeys(
        (
            RELATION_TYPE_LABELS["etymology_bor"],
            RELATION_TYPE_LABELS["etymology_lbor"],
            RELATION_TYPE_LABELS["etymology_ubor"],
            RELATION_TYPE_LABELS["etymology_calque"],
        ),
        "foreign_etymon",
    ),
    RELATION_TYPE_LABELS["phrase"]: "phrase_residue",
}
_LEXICAL_PUNCT: frozenset[str] = frozenset("-'.")
_DASH_TABLE = str.maketrans(
    dict.fromkeys(
        ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"),
        "-",
    )
)

NON_WORD_POS: frozenset[str] = frozenset(
    {
        POS_LABELS["interp"],
        POS_LABELS["sym"],
        POS_LABELS["dig"],
    }
)

_LEXICAL_NORM_COLS: dict[TableKind, tuple[str, ...]] = {
    "records": ("form", "lemma"),
    "affixes": ("form", "affix"),
    "relations": ("source", "target", "affix"),
}
_CLASSIFY_COLS: dict[TableKind, tuple[str, ...]] = {
    "records": ("form", "lemma"),
    "affixes": ("form", "affix"),
    "relations": ("source", "target"),
}
_CANONICAL_COLS: dict[TableKind, frozenset[str]] = {
    "records": frozenset(NORMALIZED_COLUMNS),
    "affixes": frozenset(AFFIX_NORMALIZED_COLUMNS),
    "relations": frozenset(RELATION_NORMALIZED_COLUMNS),
}
_SUBST_LABEL = POS_LABELS["subst"]


def _is_normalized_header(header: list[str], kind: TableKind) -> bool:
    """Return True if a header without DIVIDER matches a 00c schema."""
    if not header:
        return False
    header_set = set(header)
    if not header_set <= _CANONICAL_COLS[kind]:
        return False
    if kind == "records":
        return bool(header_set & {"form", "lemma"})
    if kind == "affixes":
        return "affix" in header_set
    return {"source", "target"} <= header_set


class RowDeduper:
    """Exact line deduplicator with low-RAM lemma-block mode."""

    def __init__(self, multi_block: frozenset[str] | None = None) -> None:
        """Create a deduplicator; block mode activates if provided."""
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


def normalize_lexical_text(text: str) -> str:
    """Unify apostrophe and dashes; apply NFC for non-ASCII."""
    if text.isascii():
        return text
    if "\u2019" in text:
        text = text.replace("\u2019", "'")
    text = text.translate(_DASH_TABLE)
    return unicodedata.normalize("NFC", text)


def maybe_lower_form(source: str, form: str, lemma: str, pos: str) -> str:
    """Lowercase sentence-cased corpus forms when lemma is lower."""
    if not form or not lemma or not lemma.islower():
        return form
    if source == "ccpl" and pos != _SUBST_LABEL:
        return form.lower()
    if source == "obserwatorium_uw":
        return form.lower()
    return form


def _is_multiword_val(val: str) -> bool:
    return is_multiword(val) or any(ch.isspace() for ch in val)


def _is_markup_or_artifact(val: str, *, is_relations: bool) -> bool:
    if "[[" in val or "]]" in val or val.startswith("*") or "\\" in val:
        return True
    if "_" in val and _PLACEHOLDER_RE.search(val) is not None:
        return not is_url_or_email(val)
    if "/" in val and (not is_relations or not _is_multiword_val(val)):
        return not is_url_or_email(val)
    return False


def _has_non_latin_or_bad_cat(val: str) -> bool:
    if val.isascii():
        return any(
            ord(ch) < _ASCII_SPACE or ord(ch) == _ASCII_DEL for ch in val
        )
    return contains_non_latin_letter(val) or any(
        unicodedata.category(ch) in _BAD_UNICODE_CATS for ch in val
    )


def _is_code_or_unit(val: str) -> bool:
    if not any(ch.isdigit() for ch in val):
        return False
    low = val.lower()
    return is_code_or_id(low) or is_number_with_unit(low)


def _is_disallowed_char(ch: str) -> bool:
    """Return True for a symbol that no lexical value may contain."""
    return not (
        ch.isalnum() or ch.isspace() or ch == "_" or ch in _LEXICAL_PUNCT
    )


_EARLY_DEFERRED: tuple[tuple[str, Any], ...] = (
    ("chemical_or_parenthesized", lambda v: "(" in v or ")" in v),
    (
        "comma_compound",
        lambda v: "," in v and any(ch.isalpha() for ch in v),
    ),
)
_DISALLOWED: tuple[tuple[str, Any], ...] = (
    ("disallowed_char", lambda v: any(map(_is_disallowed_char, v))),
)


def _first_matching_rule(
    values: list[tuple[str, str]],
    rules: tuple[tuple[str, Any], ...],
) -> tuple[str, str] | None:
    for reason, pred in rules:
        cols = [name for name, val in values if pred(val)]
        if cols:
            return reason, ",".join(cols)
    return None


def _prefilter(
    kind: TableKind,
    named_values: list[tuple[str, str]],
    pos: str,
    rel_type: str,
) -> tuple[str, str, str] | None:
    """Return a verdict decided by POS or relation type alone."""
    if kind == "relations":
        pair_len = 2
        if len(named_values) == pair_len:
            src_val = named_values[0][1]
            if src_val and src_val == named_values[1][1]:
                return "removed", "self_loop", "source,target"
        if rel_type in _DEFERRED_RELATION_TYPES:
            reason = _DEFERRED_RELATION_TYPES[rel_type]
            return "deferred", reason, "relation_type"
    if pos in NON_WORD_POS:
        return "removed", "non_word_pos", "pos"
    return None


def classify_row(
    kind: TableKind,
    named_values: list[tuple[str, str]],
    pos: str,
    rel_type: str = "",
) -> tuple[str, str, str] | None:
    """Classify a row into ``removed``, ``deferred``, or active."""
    if (early := _prefilter(kind, named_values, pos, rel_type)) is not None:
        return early
    is_rel = kind == "relations"
    non_empty = [(name, val) for name, val in named_values if val]
    if not non_empty or all(
        _CLEAN_WORD_RE.fullmatch(val) is not None for _, val in non_empty
    ):
        return None

    removed_rules: tuple[tuple[str, Any], ...] = (
        ("no_letters", lambda v: not any(ch.isalpha() for ch in v)),
        (
            "markup_or_artifact",
            lambda v: _is_markup_or_artifact(v, is_relations=is_rel),
        ),
        ("url_or_email", is_url_or_email),
        ("reserved_char", has_reserved_character),
        ("non_latin_script", _has_non_latin_or_bad_cat),
        ("code_or_id", _is_code_or_unit),
    )
    if (hit := _first_matching_rule(non_empty, removed_rules)) is not None:
        return "removed", hit[0], hit[1]
    if (hit := _first_matching_rule(non_empty, _EARLY_DEFERRED)) is not None:
        return "deferred", hit[0], hit[1]
    if (hit := _first_matching_rule(non_empty, _DISALLOWED)) is not None:
        return "removed", hit[0], hit[1]

    deferred_rules: list[tuple[str, Any]] = [
        ("multiword", _is_multiword_val),
        ("number_compound", lambda v: any(ch.isdigit() for ch in v)),
        (
            "foreign_latin_diacritic",
            lambda v: any(
                ch.isalpha() and ch not in ALLOWED_LETTERS for ch in v
            ),
        ),
    ]
    if kind != "affixes":
        deferred_rules.append(("combining_form", is_combining_form))
    hit = _first_matching_rule(non_empty, tuple(deferred_rules))
    return ("deferred", hit[0], hit[1]) if hit is not None else None


class _BucketWriter:
    """Lazily open a ``deferred/`` or ``removed/`` TSV output."""

    def __init__(
        self,
        path: Path,
        header: list[str],
        prefix: str,
        *,
        enabled: bool,
    ) -> None:
        self._path = path
        self._header = header
        self._prefix = prefix
        self._enabled = enabled
        self._handle: IO[str] | None = None
        self.rows = 0

    def write(self, cells: list[str], reason: str, columns: str) -> None:
        if not self._enabled:
            return
        if self._handle is None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._handle = self._path.open("w", encoding="utf-8", newline="\n")
            self._handle.write(
                "\t".join(
                    [
                        *self._header,
                        f"{self._prefix}_reason",
                        f"{self._prefix}_columns",
                    ]
                )
                + "\n"
            )
        self._handle.write("\t".join([*cells, reason, columns]) + "\n")
        self.rows += 1

    def size(self) -> int:
        if self._handle is not None:
            self._handle.close()
            self._handle = None
        return self._path.stat().st_size if self.rows > 0 else 0

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None


@dataclass(frozen=True, slots=True)
class CleanOutcome:
    """Stats and columns returned after cleaning one TSV file."""

    size: int
    rows: int
    columns: list[str]
    kept_norm_cols: list[str]
    deferred_rows: int = 0
    deferred_bytes: int = 0
    removed_rows: int = 0
    removed_bytes: int = 0


def _table_kind_from_path(rel_path: str) -> TableKind:
    name = PurePosixPath(rel_path).name
    if name in ("affixes.tsv", "sample_affixes.tsv"):
        return "affixes"
    if name in ("relations.tsv", "sample_relations.tsv"):
        return "relations"
    return "records"


def _find_multi_block_norm_lemmas(
    path: Path, lemma_idx: int
) -> frozenset[str]:
    """Find normalized lemmas appearing in non-adjacent blocks."""
    seen: set[str] = set()
    multi: set[str] = set()
    prev: str | None = None
    with path.open(encoding="utf-8") as fh:
        fh.readline()
        for line in fh:
            cells = split_tsv_line(line)
            lemma = normalize_lexical_text(cells[lemma_idx])
            if lemma == prev:
                continue
            if lemma in seen:
                multi.add(lemma)
            else:
                seen.add(lemma)
            prev = lemma
    return frozenset(multi)


def _prune_norm_cols(
    tmp_path: Path,
    target: Path,
    header: list[str],
    div_idx: int,
    kept_idx: list[int],
) -> None:
    pruned_header = [*(header[i] for i in kept_idx), *header[div_idx:]]
    with (
        tmp_path.open(encoding="utf-8") as reader,
        target.open("w", encoding="utf-8", newline="\n") as writer,
    ):
        reader.readline()
        writer.write("\t".join(pruned_header) + "\n")
        for line in reader:
            cells = split_tsv_line(line)
            writer.write(
                "\t".join([*(cells[i] for i in kept_idx), *cells[div_idx:]])
                + "\n"
            )
    tmp_path.unlink()


@dataclass(frozen=True, slots=True)
class _CleanPlan:
    source: str
    kind: TableKind
    div_idx: int
    norm_idx: list[int]
    classify_spec: list[tuple[str, int]]
    form_idx: int | None
    lemma_idx: int | None
    pos_idx: int | None
    rel_type_idx: int | None
    feature_idx: tuple[tuple[str, int], ...]
    affix_type_idx: int | None
    dedup_idx: int


def _make_clean_plan(
    source: str, kind: TableKind, header: list[str], div_idx: int
) -> _CleanPlan:
    norm_names = header[:div_idx]
    idx_by_name = {name: i for i, name in enumerate(norm_names)}
    norm_idx = [
        idx_by_name[name]
        for name in _LEXICAL_NORM_COLS[kind]
        if name in idx_by_name
    ]
    classify_spec = [
        (name, idx_by_name[name])
        for name in _CLASSIFY_COLS[kind]
        if name in idx_by_name
    ]
    dedup_idx = idx_by_name.get(
        "lemma", idx_by_name.get("affix", idx_by_name.get("source", 0))
    )
    return _CleanPlan(
        source=source,
        kind=kind,
        div_idx=div_idx,
        norm_idx=norm_idx,
        classify_spec=classify_spec,
        form_idx=idx_by_name.get("form"),
        lemma_idx=idx_by_name.get("lemma"),
        pos_idx=idx_by_name.get("pos"),
        rel_type_idx=idx_by_name.get("relation_type"),
        affix_type_idx=(
            idx_by_name.get("affix_type") if kind == "affixes" else None
        ),
        feature_idx=tuple(
            (name, idx_by_name[name])
            for name in (*POS_FEATURE_ALLOWED, *POS_FEATURE_FORBIDDEN)
            if name in idx_by_name and kind == "records"
        ),
        dedup_idx=dedup_idx,
    )


def _normalize_row_cells(cells: list[str], plan: _CleanPlan) -> None:
    for idx in plan.norm_idx:
        if cells[idx]:
            cells[idx] = normalize_lexical_text(cells[idx])
    if (
        plan.kind == "records"
        and plan.form_idx is not None
        and plan.lemma_idx is not None
    ):
        pos_val = cells[plan.pos_idx] if plan.pos_idx is not None else ""
        cells[plan.form_idx] = maybe_lower_form(
            plan.source, cells[plan.form_idx], cells[plan.lemma_idx], pos_val
        )


def _pos_feature_conflict(cells: list[str], pos: str, plan: _CleanPlan) -> str:
    """Return comma-joined feature columns incompatible with ``pos``."""
    if not pos:
        return ""
    cols = [
        name
        for name, idx in plan.feature_idx
        if cells[idx]
        and (
            pos not in POS_FEATURE_ALLOWED[name]
            if name in POS_FEATURE_ALLOWED
            else pos in POS_FEATURE_FORBIDDEN[name]
        )
    ]
    return ",".join(cols)


def _stream_clean(
    reader: IO[str],
    writer: IO[str],
    plan: _CleanPlan,
    dedup: RowDeduper,
    buckets: tuple[_BucketWriter, _BucketWriter],
) -> tuple[int, list[bool]]:
    rem_writer, def_writer = buckets
    active = [False] * plan.div_idx
    rows = 0
    for line in reader:
        cells = split_tsv_line(line)
        _normalize_row_cells(cells, plan)
        named_vals = [(name, cells[idx]) for name, idx in plan.classify_spec]
        pos_val = cells[plan.pos_idx] if plan.pos_idx is not None else ""
        rel_val = (
            cells[plan.rel_type_idx] if plan.rel_type_idx is not None else ""
        )
        verdict = classify_row(plan.kind, named_vals, pos_val, rel_val)
        if verdict is None and (
            bad_cols := _pos_feature_conflict(cells, pos_val, plan)
        ):
            verdict = ("deferred", "pos_feature_conflict", bad_cols)
        if (
            verdict is None
            and plan.affix_type_idx is not None
            and not cells[plan.affix_type_idx]
        ):
            verdict = ("deferred", "unknown_affix_type", "affix_type")
        if verdict is not None:
            bucket, reason, cols = verdict
            if bucket == "removed":
                rem_writer.write(cells, reason, cols)
            else:
                def_writer.write(cells, reason, cols)
            continue
        out_line = "\t".join(cells) + "\n"
        if not dedup.add(cells[plan.dedup_idx], out_line):
            continue
        for i in range(plan.div_idx):
            if cells[i]:
                active[i] = True
        writer.write(out_line)
        rows += 1
    return rows, active


@dataclass(frozen=True, slots=True)
class _CleanConfig:
    route_outputs: bool = True
    forced_norm_cols: list[str] | None = None
    assume_normalized: bool | None = None


def _clean_table_impl(
    dst_root: Path,
    source: str,
    rel_path: str,
    cfg: _CleanConfig,
) -> CleanOutcome | None:
    """Normalize, route, deduplicate, and prune one 00c TSV file.

    Returns ``None`` for non-normalized verbatim copies.
    """
    target = dst_root / rel_path
    with target.open(encoding="utf-8") as fh:
        first = fh.readline()
    if not first:
        return None
    header = split_tsv_line(first)
    kind = _table_kind_from_path(rel_path)
    if DIVIDER_COLUMN in header:
        div_idx = header.index(DIVIDER_COLUMN)
    elif cfg.assume_normalized is False or (
        cfg.assume_normalized is None
        and not _is_normalized_header(header, kind)
    ):
        return None
    else:
        div_idx = len(header)
    plan = _make_clean_plan(source, kind, header, div_idx)
    multi_block = (
        _find_multi_block_norm_lemmas(target, plan.dedup_idx)
        if source in ("polimorf", "sgjp") and kind == "records"
        else None
    )
    dedup = RowDeduper(multi_block)
    tmp_path = target.with_suffix(f"{target.suffix}.clean.tmp")
    rem_writer = _BucketWriter(
        dst_root / "removed" / rel_path,
        header,
        "remove",
        enabled=cfg.route_outputs,
    )
    def_writer = _BucketWriter(
        dst_root / "deferred" / rel_path,
        header,
        "defer",
        enabled=cfg.route_outputs,
    )
    try:
        with (
            target.open(encoding="utf-8") as reader,
            tmp_path.open("w", encoding="utf-8", newline="\n") as writer,
        ):
            reader.readline()
            writer.write("\t".join(header) + "\n")
            rows, active = _stream_clean(
                reader, writer, plan, dedup, (rem_writer, def_writer)
            )
    except Exception:
        rem_writer.close()
        def_writer.close()
        if tmp_path.exists():
            tmp_path.unlink()
        raise
    rem_bytes = rem_writer.size()
    def_bytes = def_writer.size()

    if cfg.forced_norm_cols is not None:
        forced_set = set(cfg.forced_norm_cols)
        kept_idx = [i for i in range(div_idx) if header[i] in forced_set]
    elif rows == 0:
        kept_idx = list(range(div_idx))
    else:
        kept_idx = [i for i, is_on in enumerate(active) if is_on]

    if len(kept_idx) == div_idx:
        tmp_path.replace(target)
    else:
        _prune_norm_cols(tmp_path, target, header, div_idx, kept_idx)

    kept_norm_cols = [header[i] for i in kept_idx]
    out_cols = [*kept_norm_cols, *header[div_idx:]]
    return CleanOutcome(
        size=target.stat().st_size,
        rows=rows,
        columns=out_cols,
        kept_norm_cols=kept_norm_cols,
        deferred_rows=def_writer.rows,
        deferred_bytes=def_bytes,
        removed_rows=rem_writer.rows,
        removed_bytes=rem_bytes,
    )


def clean_table_file(
    dst_root: Path,
    source: str,
    rel_path: str,
    *,
    route_outputs: bool = True,
    forced_norm_cols: list[str] | None = None,
) -> CleanOutcome | None:
    """Normalize, route, deduplicate, and prune one 00c TSV file.

    Returns ``None`` for non-normalized verbatim copies.
    """
    return _clean_table_impl(
        dst_root,
        source,
        rel_path,
        _CleanConfig(
            route_outputs=route_outputs,
            forced_norm_cols=forced_norm_cols,
        ),
    )


def _count_raw_deferred(node: dict[str, Any]) -> int:
    files = node.get("raw_deferred_files")
    if isinstance(files, list):
        return sum(
            int(item["rows"])
            for item in files
            if isinstance(item, dict) and "rows" in item
        )
    single = node.get("raw_deferred_file")
    if isinstance(single, dict) and "rows" in single:
        return int(single["rows"])
    return 0


def _attach_bucket_meta(
    node: dict[str, Any], raw_path: str, outcome: CleanOutcome
) -> None:
    node["rows"] = outcome.rows
    node["bytes"] = outcome.size
    node["columns"] = outcome.columns
    if outcome.deferred_rows > 0:
        node["deferred_file"] = {
            "path": f"deferred/{raw_path}",
            "rows": outcome.deferred_rows,
            "bytes": outcome.deferred_bytes,
        }
    if outcome.removed_rows > 0:
        node["removed_file"] = {
            "path": f"removed/{raw_path}",
            "rows": outcome.removed_rows,
            "bytes": outcome.removed_bytes,
        }


def _clean_sample_entry(
    dst_root: Path,
    source: str,
    node: dict[str, Any],
    kept_norm_cols: list[str],
) -> None:
    sample = node.get("sample_file")
    if not isinstance(sample, dict) or not isinstance(
        spath := sample.get("path"), str
    ):
        return
    s_outcome = _clean_table_impl(
        dst_root,
        source,
        spath,
        _CleanConfig(
            route_outputs=False,
            forced_norm_cols=kept_norm_cols,
            assume_normalized=True,
        ),
    )
    if s_outcome is not None:
        sample["rows"] = s_outcome.rows
        sample["bytes"] = s_outcome.size
        sample["columns"] = s_outcome.columns


def clean_source_summary(
    dst_root: Path,
    source: str,
    node: dict[str, Any],
    *,
    normalized_paths: frozenset[str] | None = None,
) -> tuple[int, int, int, int, bool]:
    """Clean every normalized TSV under a source summary subtree.

    Returns ``(active_rows, deferred_rows, removed_rows,
    raw_deferred_rows, cleaned_any)``.
    """
    raw_path = node.get("path")
    raw_def_total = _count_raw_deferred(node)
    if (
        isinstance(raw_path, str)
        and raw_path.endswith(".tsv")
        and not raw_path.startswith(("deferred/", "removed/"))
    ):
        if normalized_paths is not None and raw_path not in normalized_paths:
            rows = node.get("rows")
            return (
                rows if isinstance(rows, int) else 0,
                0,
                0,
                raw_def_total,
                False,
            )
        outcome = _clean_table_impl(
            dst_root,
            source,
            raw_path,
            _CleanConfig(
                assume_normalized=True
                if normalized_paths is not None
                else None
            ),
        )
        if outcome is not None:
            _attach_bucket_meta(node, raw_path, outcome)
            _clean_sample_entry(dst_root, source, node, outcome.kept_norm_cols)
            return (
                outcome.rows,
                outcome.deferred_rows,
                outcome.removed_rows,
                raw_def_total,
                True,
            )
        if isinstance(rows := node.get("rows"), int):
            return rows, 0, 0, raw_def_total, False
    skip_keys = (
        "sample_file",
        "deferred_file",
        "deferred_files",
        "raw_deferred_file",
        "raw_deferred_files",
        "removed_file",
    )
    active_total = deferred_total = removed_total = 0
    cleaned_any = False
    for key, value in node.items():
        if key in skip_keys or not isinstance(value, dict):
            continue
        a_rows, d_rows, r_rows, rd_rows, c_any = clean_source_summary(
            dst_root, source, value, normalized_paths=normalized_paths
        )
        active_total += a_rows
        deferred_total += d_rows
        removed_total += r_rows
        raw_def_total += rd_rows
        cleaned_any = cleaned_any or c_any
    return (
        active_total,
        deferred_total,
        removed_total,
        raw_def_total,
        cleaned_any,
    )


__all__ = [
    "ALLOWED_LETTERS",
    "NON_WORD_POS",
    "CleanOutcome",
    "RowDeduper",
    "TableKind",
    "classify_row",
    "clean_source_summary",
    "clean_table_file",
    "maybe_lower_form",
    "normalize_lexical_text",
]
