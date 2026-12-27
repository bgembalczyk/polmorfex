"""Deterministic Level 1-3 deduplication for Stage 00d tables."""

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.merged_sources.constants import (
    AFFIX_BLOCKED_NULL_PODKLASA,
    ENRICHABLE_COLUMNS,
    ENRICHABLE_SUBCLASSES,
    FOREIGN_SUBCLASSES,
    LEMMA_ONLY_ENRICHABLE_COLUMNS,
    N_BUCKETS,
    RECORD_MARKED_SUBCLASSES,
    RECORD_NO_NULL_SUBSUMPTION_COLUMNS,
    RECORD_PODKLASA_HIERARCHY,
    RELATION_TYPE_HIERARCHY,
    UNSUBSUMABLE_RELATION_TYPES,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

_EMPTY_FROZEN: frozenset[int] = frozenset()
_DIGEST_SIZE = 4
_PAST_TENSE_SUBCLASS = "czas przeszły"


@dataclass(slots=True)
class Candidate:
    """Merged row candidate inside a single group key."""

    payload: tuple[str, ...]
    datasets: set[str]
    private_only_cols: frozenset[int]


@dataclass(slots=True)
class DedupStats:
    """Row removal counters across Level 1, 2, and 3 deduplication."""

    exact: int = 0
    subsumed: int = 0
    complementary: int = 0

    @property
    def total_removed(self) -> int:
        """Return total rows removed by all three levels."""
        return self.exact + self.subsumed + self.complementary

    def add(self, other: DedupStats) -> None:
        """Accumulate counters from ``other``."""
        self.exact += other.exact
        self.subsumed += other.subsumed
        self.complementary += other.complementary

    def to_dict(self) -> dict[str, int]:
        """Serialize counters for ``SUMMARY.yaml``."""
        return {
            "exact": self.exact,
            "subsumed": self.subsumed,
            "complementary": self.complementary,
            "total_removed": self.total_removed,
        }


@dataclass(frozen=True, slots=True)
class DedupSpec:
    """Precomputed column indices for deduplicating one table type."""

    table_type: str
    cross_source_only_l2: bool
    pos_idx: int
    podklasa_idx: int
    person_idx: int
    rel_type_idx: int
    no_null_cols: frozenset[int]
    blocked_null_podklasa: frozenset[str]
    hierarchies: dict[int, dict[str, frozenset[str]]]
    enrichable_cols: frozenset[int]
    lemma_only_enrichable_cols: frozenset[int]


def bucket_index(
    first_key: str,
    second_key: str,
    n_buckets: int = N_BUCKETS,
) -> int:
    """Return a deterministic bucket index for a two-part key."""
    digest = hashlib.blake2b(
        f"{first_key}\t{second_key}".encode(),
        digest_size=_DIGEST_SIZE,
    ).digest()
    return int.from_bytes(digest, "big") % n_buckets


def build_dedup_spec(
    table_type: str,
    payload_columns: Sequence[str],
) -> DedupSpec:
    """Build column-index rules for ``payload_columns``."""
    col_idx = {name: idx for idx, name in enumerate(payload_columns)}
    hierarchies: dict[int, dict[str, frozenset[str]]] = {}
    if table_type == "records":
        if "podklasa" in col_idx:
            hierarchies[col_idx["podklasa"]] = RECORD_PODKLASA_HIERARCHY
        no_null_cols = frozenset(
            col_idx[c]
            for c in RECORD_NO_NULL_SUBSUMPTION_COLUMNS
            if c in col_idx
        )
        blocked_null_podklasa = RECORD_MARKED_SUBCLASSES
        cross_source_only_l2 = True
        enrichable_cols = frozenset(
            col_idx[c] for c in ENRICHABLE_COLUMNS if c in col_idx
        )
        lemma_only_cols = frozenset(
            col_idx[c] for c in LEMMA_ONLY_ENRICHABLE_COLUMNS if c in col_idx
        )
    elif table_type == "affixes":
        no_null_cols = _EMPTY_FROZEN
        blocked_null_podklasa = AFFIX_BLOCKED_NULL_PODKLASA
        cross_source_only_l2 = True
        enrichable_cols = _EMPTY_FROZEN
        lemma_only_cols = _EMPTY_FROZEN
    elif table_type == "relations":
        if "relation_type" in col_idx:
            hierarchies[col_idx["relation_type"]] = RELATION_TYPE_HIERARCHY
        no_null_cols = _EMPTY_FROZEN
        blocked_null_podklasa = frozenset()
        cross_source_only_l2 = False
        enrichable_cols = _EMPTY_FROZEN
        lemma_only_cols = _EMPTY_FROZEN
    else:
        msg = f"Unsupported table type for deduplication: {table_type!r}"
        raise ValueError(msg)
    return DedupSpec(
        table_type=table_type,
        cross_source_only_l2=cross_source_only_l2,
        pos_idx=col_idx.get("pos", -1),
        podklasa_idx=col_idx.get("podklasa", -1),
        person_idx=col_idx.get("czas_zaim.osoba", -1),
        rel_type_idx=col_idx.get("relation_type", -1),
        no_null_cols=no_null_cols,
        blocked_null_podklasa=blocked_null_podklasa,
        hierarchies=hierarchies,
        enrichable_cols=enrichable_cols,
        lemma_only_enrichable_cols=lemma_only_cols,
    )


def make_candidate(
    source: str,
    payload: tuple[str, ...],
    public_ids: frozenset[str],
) -> Candidate:
    """Create an initial candidate with license-tracked columns."""
    private_cols = (
        _EMPTY_FROZEN
        if source in public_ids
        else frozenset(i for i, val in enumerate(payload) if val)
    )
    return Candidate(
        payload=payload,
        datasets={source},
        private_only_cols=private_cols,
    )


def _exact_dedup(rows: list[Candidate], stats: DedupStats) -> list[Candidate]:
    """Level 1: merge rows with identical ``payload``."""
    by_payload: dict[tuple[str, ...], Candidate] = {}
    for row in rows:
        existing = by_payload.get(row.payload)
        if existing is None:
            by_payload[row.payload] = row
        else:
            existing.datasets |= row.datasets
            if existing.private_only_cols:
                existing.private_only_cols &= row.private_only_cols
            stats.exact += 1
    return list(by_payload.values())


def _pair_blocked_for_subsumption(
    sub: Candidate,
    sup: Candidate,
    spec: DedupSpec,
) -> bool:
    """Return True if pair-level guards forbid ``sub < sup``."""
    if spec.cross_source_only_l2 and not sub.datasets.isdisjoint(sup.datasets):
        return True
    ap, bp = sub.payload, sup.payload
    rel_idx = spec.rel_type_idx
    if rel_idx >= 0 and (
        ap[rel_idx] in UNSUBSUMABLE_RELATION_TYPES
        or bp[rel_idx] in UNSUBSUMABLE_RELATION_TYPES
    ):
        return True
    return (
        spec.pos_idx >= 0
        and spec.podklasa_idx >= 0
        and not ap[spec.pos_idx]
        and bool(bp[spec.pos_idx])
        and ap[spec.podklasa_idx] in FOREIGN_SUBCLASSES
    )


def _cell_refines(
    idx: int,
    av: str,
    bv: str,
    spec: DedupSpec,
    *,
    is_past_tense: bool,
) -> bool:
    """Return True if non-equal ``av`` is strictly refined by ``bv``."""
    if not av:
        return not (
            idx in spec.no_null_cols
            or (idx == spec.person_idx and is_past_tense)
            or (idx == spec.podklasa_idx and bv in spec.blocked_null_podklasa)
        )
    if not bv:
        return False
    hierarchy = spec.hierarchies.get(idx)
    children = hierarchy.get(av) if hierarchy is not None else None
    return children is not None and bv in children


def _is_subsumed(
    sub: Candidate,
    sup: Candidate,
    spec: DedupSpec,
) -> bool:
    """Return True if ``sub`` is strictly subsumed by ``sup``."""
    if _pair_blocked_for_subsumption(sub, sup, spec):
        return False
    ap, bp = sub.payload, sup.payload
    is_past_tense = (
        spec.podklasa_idx >= 0
        and ap[spec.podklasa_idx] == _PAST_TENSE_SUBCLASS
    )
    strict = False
    for idx, (av, bv) in enumerate(zip(ap, bp, strict=True)):
        if av == bv:
            continue
        if not _cell_refines(idx, av, bv, spec, is_past_tense=is_past_tense):
            return False
        strict = True
    return strict


def _reachable_maxima(
    start: int,
    edges: list[list[int]],
    is_maximal: list[bool],
    cache: dict[int, set[int]],
) -> set[int]:
    """Return all maximal nodes reachable from ``start`` in a DAG."""
    if start in cache:
        return cache[start]
    targets: set[int] = set()
    for nxt in edges[start]:
        if is_maximal[nxt]:
            targets.add(nxt)
        else:
            targets |= _reachable_maxima(nxt, edges, is_maximal, cache)
    cache[start] = targets
    return targets


def _propagate_subsumption(sub: Candidate, sup: Candidate) -> None:
    """Copy ``sub`` datasets and public column support into ``sup``."""
    sup.datasets |= sub.datasets
    if not sup.private_only_cols:
        return
    supported = frozenset(
        col
        for col in sup.private_only_cols
        if sub.payload[col] == sup.payload[col]
        and col not in sub.private_only_cols
    )
    if supported:
        sup.private_only_cols -= supported


def _apply_subsumption(
    rows: list[Candidate],
    spec: DedupSpec,
    stats: DedupStats,
) -> list[Candidate]:
    """Level 2: drop subsumed rows and propagate to all maxima."""
    count = len(rows)
    if count <= 1:
        return rows
    edges = [
        [
            j
            for j in range(count)
            if i != j and _is_subsumed(rows[i], rows[j], spec)
        ]
        for i in range(count)
    ]
    is_maximal = [not adj for adj in edges]
    if all(is_maximal):
        return rows
    cache: dict[int, set[int]] = {}
    for i in range(count):
        if is_maximal[i]:
            continue
        for target_idx in _reachable_maxima(i, edges, is_maximal, cache):
            _propagate_subsumption(rows[i], rows[target_idx])
        stats.subsumed += 1
    return [row for idx, row in enumerate(rows) if is_maximal[idx]]


def _is_enrichable_cell(
    idx: int,
    value: str,
    spec: DedupSpec,
    *,
    is_lemma_row: bool,
) -> bool:
    """Return True if ``value`` at ``idx`` can enrich a base row."""
    if idx in spec.enrichable_cols:
        return True
    if idx == spec.podklasa_idx:
        return value in ENRICHABLE_SUBCLASSES
    return is_lemma_row and idx in spec.lemma_only_enrichable_cols


def _pos_compatible_for_enrichment(
    enricher: Candidate,
    base: Candidate,
    spec: DedupSpec,
) -> bool:
    """Return True if ``pos`` allows ``enricher`` to fill ``base``."""
    if spec.pos_idx < 0:
        return True
    e_pos = enricher.payload[spec.pos_idx]
    b_pos = base.payload[spec.pos_idx]
    if not b_pos:
        return False
    if e_pos:
        return e_pos == b_pos
    return (
        spec.podklasa_idx < 0
        or enricher.payload[spec.podklasa_idx] not in FOREIGN_SUBCLASSES
    )


def _enrich_pair_columns(
    enricher: Candidate,
    base: Candidate,
    spec: DedupSpec,
    *,
    is_lemma_row: bool,
) -> tuple[int, ...] | None:
    """Return ``E_only`` indices if ``enricher`` can enrich ``base``."""
    if not enricher.datasets.isdisjoint(base.datasets):
        return None
    if not _pos_compatible_for_enrichment(enricher, base, spec):
        return None
    e_only: list[int] = []
    has_b_only = False
    for idx, (ev, bv) in enumerate(
        zip(enricher.payload, base.payload, strict=True)
    ):
        if ev == bv:
            continue
        if ev and bv:
            return None
        if ev:
            if not _is_enrichable_cell(
                idx, ev, spec, is_lemma_row=is_lemma_row
            ):
                return None
            e_only.append(idx)
        else:
            has_b_only = True
    return tuple(e_only) if e_only and has_b_only else None


def _find_enrichment_targets(
    rows: list[Candidate],
    spec: DedupSpec,
    *,
    is_lemma_row: bool,
) -> dict[int, list[tuple[int, tuple[int, ...]]]]:
    """Find valid ``(base_idx, e_only)`` targets per enricher."""
    count = len(rows)
    targets: dict[int, list[tuple[int, tuple[int, ...]]]] = {}
    for e_idx in range(count):
        enricher = rows[e_idx]
        pairs: list[tuple[int, tuple[int, ...]]] = []
        for b_idx in range(count):
            if e_idx == b_idx:
                continue
            e_only = _enrich_pair_columns(
                enricher, rows[b_idx], spec, is_lemma_row=is_lemma_row
            )
            if e_only is not None:
                pairs.append((b_idx, e_only))
        if not pairs:
            continue
        if spec.pos_idx >= 0 and not enricher.payload[spec.pos_idx]:
            base_pos = {
                rows[b_idx].payload[spec.pos_idx] for b_idx, _ in pairs
            }
            if len(base_pos) != 1:
                continue
        targets[e_idx] = pairs
    return targets


def _merge_enriched_base(
    base: Candidate,
    applied: list[tuple[Candidate, tuple[int, ...]]],
) -> Candidate:
    """Merge non-conflicted enrichers into a copy of ``base``."""
    merged_cells = list(base.payload)
    merged_datasets = set(base.datasets)
    for enricher, e_only in applied:
        for col in e_only:
            merged_cells[col] = enricher.payload[col]
        merged_datasets |= enricher.datasets
    new_private: set[int] = set()
    for col, val in enumerate(merged_cells):
        if not val:
            continue
        supported = (
            bool(base.payload[col]) and col not in base.private_only_cols
        )
        if not supported:
            for enricher, _ in applied:
                if (
                    enricher.payload[col] == val
                    and col not in enricher.private_only_cols
                ):
                    supported = True
                    break
        if not supported:
            new_private.add(col)
    return Candidate(
        payload=tuple(merged_cells),
        datasets=merged_datasets,
        private_only_cols=frozenset(new_private)
        if new_private
        else _EMPTY_FROZEN,
    )


def _resolve_base_enrichments(
    rows: list[Candidate],
    enricher_targets: dict[int, list[tuple[int, tuple[int, ...]]]],
) -> tuple[dict[int, list[tuple[int, tuple[int, ...]]]], set[int]]:
    """Resolve non-conflicted enrichers per base row."""
    by_base: dict[int, list[tuple[int, tuple[int, ...]]]] = {}
    for e_idx, pairs in enricher_targets.items():
        for b_idx, e_only in pairs:
            by_base.setdefault(b_idx, []).append((e_idx, e_only))
    applied_to_base: dict[int, list[tuple[int, tuple[int, ...]]]] = {}
    had_conflict: set[int] = set()
    for b_idx, proposals in by_base.items():
        proposed_vals: dict[int, set[str]] = {}
        for e_idx, e_only in proposals:
            ep = rows[e_idx].payload
            for col in e_only:
                proposed_vals.setdefault(col, set()).add(ep[col])
        conflict_cols = {
            col for col, vals in proposed_vals.items() if len(vals) > 1
        }
        accepted: list[tuple[int, tuple[int, ...]]] = []
        for e_idx, e_only in proposals:
            if conflict_cols.isdisjoint(e_only):
                accepted.append((e_idx, e_only))
            else:
                had_conflict.add(e_idx)
        if accepted:
            applied_to_base[b_idx] = accepted
    return applied_to_base, had_conflict


def _drop_redundant_mutual(
    entries: list[tuple[Candidate, bool]],
) -> list[Candidate]:
    """Drop mutual-enrichment rows strictly covered by another row."""
    by_payload: dict[tuple[str, ...], tuple[Candidate, bool]] = {}
    for cand, is_mutual in entries:
        existing = by_payload.get(cand.payload)
        if existing is None:
            by_payload[cand.payload] = (cand, is_mutual)
        else:
            prev, prev_mutual = existing
            prev.datasets |= cand.datasets
            if prev.private_only_cols:
                prev.private_only_cols &= cand.private_only_cols
            by_payload[cand.payload] = (prev, prev_mutual and is_mutual)
    deduped = list(by_payload.values())
    if len(deduped) <= 1:
        return [cand for cand, _ in deduped]
    keep: list[Candidate] = []
    for idx, (cand, is_mutual) in enumerate(deduped):
        if is_mutual and any(
            j != idx and _covers_candidate(cand, other)
            for j, (other, _) in enumerate(deduped)
        ):
            continue
        keep.append(cand)
    return keep


def _covers_candidate(sub: Candidate, sup: Candidate) -> bool:
    """Return True if ``sup`` covers all data and support of ``sub``."""
    if not sub.datasets <= sup.datasets:
        return False
    strict = False
    for col, (sv, bv) in enumerate(zip(sub.payload, sup.payload, strict=True)):
        if sv == bv:
            if (
                sv
                and col not in sub.private_only_cols
                and col in sup.private_only_cols
            ):
                return False
            continue
        if not sv and bv:
            strict = True
            continue
        return False
    return strict


def _apply_complementary_enrichment(
    rows: list[Candidate],
    group_key: tuple[str, str],
    spec: DedupSpec,
    stats: DedupStats,
) -> list[Candidate]:
    """Level 3: mutually enrich compatible ``records.tsv`` rows."""
    if spec.table_type != "records" or len(rows) <= 1:
        return rows
    enricher_targets = _find_enrichment_targets(
        rows, spec, is_lemma_row=not group_key[0]
    )
    if not enricher_targets:
        return rows
    applied_to_base, had_conflict = _resolve_base_enrichments(
        rows, enricher_targets
    )
    if not applied_to_base:
        return rows
    dropped = {
        e_idx
        for e_idx in enricher_targets
        if e_idx not in had_conflict and e_idx not in applied_to_base
    }
    before_count = len(rows)
    entries: list[tuple[Candidate, bool]] = []
    for idx, row in enumerate(rows):
        if idx in dropped:
            continue
        if idx in applied_to_base:
            merged = _merge_enriched_base(
                row,
                [
                    (rows[e_idx], e_only)
                    for e_idx, e_only in applied_to_base[idx]
                ],
            )
            is_mutual = idx in enricher_targets and idx not in had_conflict
            entries.append((merged, is_mutual))
        else:
            entries.append((row, False))
    out = _drop_redundant_mutual(entries)
    stats.complementary += before_count - len(out)
    return out


def deduplicate_group(
    group_key: tuple[str, str],
    raw_rows: list[tuple[str, tuple[str, ...]]],
    spec: DedupSpec,
    public_ids: frozenset[str],
    stats: DedupStats,
) -> list[Candidate]:
    """Run Level 1 -> Level 2 -> Level 3 on one key group."""
    candidates = [
        make_candidate(source, payload, public_ids)
        for source, payload in raw_rows
    ]
    candidates = _exact_dedup(candidates, stats)
    if len(candidates) <= 1:
        return candidates
    candidates = _apply_subsumption(candidates, spec, stats)
    if len(candidates) <= 1:
        return candidates
    candidates = _apply_complementary_enrichment(
        candidates, group_key, spec, stats
    )
    candidates.sort(key=lambda item: item.payload)
    return candidates


__all__ = [
    "Candidate",
    "DedupSpec",
    "DedupStats",
    "bucket_index",
    "build_dedup_spec",
    "deduplicate_group",
    "make_candidate",
]
