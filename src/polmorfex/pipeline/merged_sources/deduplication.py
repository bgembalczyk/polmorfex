"""Deterministic Level 1-4 deduplication for Stage 00d tables."""

import hashlib
from collections import deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.merged_sources.constants import (
    AFFIX_BLOCKED_NULL_PODKLASA,
    AFFIX_ENRICHABLE_COLUMNS,
    AFFIX_TYPE_COLUMN,
    DATASET_SEPARATOR,
    DERIVATION_TYPE,
    ENRICHABLE_COLUMNS,
    ENRICHABLE_SUBCLASSES,
    ENRICHABLE_TANTUM_VALUES,
    FOREIGN_SUBCLASSES,
    LEMMA_ONLY_ENRICHABLE_COLUMNS,
    N_BUCKETS,
    RECORD_MARKED_SUBCLASSES,
    RECORD_NO_NULL_SUBSUMPTION_COLUMNS,
    RECORD_PODKLASA_HIERARCHY,
    RELATION_TYPE_HIERARCHY,
    TABLE_FOLD_COLUMNS,
    TANTUM_COLUMN,
    UNDIRECTED_DERIVATION_TYPE,
    UNSUBSUMABLE_RELATION_TYPES,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

_EMPTY_FROZEN: frozenset[int] = frozenset()
_DIGEST_SIZE = 4
_PAST_TENSE_SUBCLASS = "czas przeszły"
_MASCULINE_LABEL = "męski"
_ANIMACY_PAIR: frozenset[str] = frozenset({"żywotny", "nieżywotny"})
_PERSONALITY_PAIR: frozenset[str] = frozenset({"osobowy", "nieosobowy"})
_DERIVATION_SUBTYPES: frozenset[str] = RELATION_TYPE_HIERARCHY[DERIVATION_TYPE]


@dataclass(slots=True)
class Candidate:
    """Merged row candidate inside a single group key."""

    payload: tuple[str, ...]
    datasets: set[str]
    private_only_cols: frozenset[int]
    origin_datasets: set[str]


@dataclass(slots=True)
class DedupStats:
    """Row removal counters across Level 1-4 deduplication."""

    exact: int = 0
    subsumed: int = 0
    complementary: int = 0
    folded: int = 0

    @property
    def total_removed(self) -> int:
        """Return total rows removed by all four levels."""
        return self.exact + self.subsumed + self.complementary + self.folded

    def add(self, other: DedupStats) -> None:
        """Accumulate counters from ``other``."""
        self.exact += other.exact
        self.subsumed += other.subsumed
        self.complementary += other.complementary
        self.folded += other.folded

    def to_dict(self) -> dict[str, int]:
        """Serialize counters for ``SUMMARY.yaml``."""
        return {
            "exact": self.exact,
            "subsumed": self.subsumed,
            "complementary": self.complementary,
            "folded": self.folded,
            "total_removed": self.total_removed,
        }


@dataclass(frozen=True, slots=True)
class DedupSpec:
    """Precomputed column indices for deduplicating one table type."""

    table_type: str
    cross_source_only_l2: bool
    pos_idx: int
    podklasa_idx: int
    gender_idx: int
    animacy_idx: int
    personality_idx: int
    person_idx: int
    tantum_idx: int
    rel_type_idx: int
    source_idx: int
    target_idx: int
    src_pos_idx: int
    tgt_pos_idx: int
    affix_type_idx: int
    affix_idx: int
    no_null_cols: frozenset[int]
    blocked_null_podklasa: frozenset[str]
    hierarchies: dict[int, dict[str, frozenset[str]]]
    enrichable_cols: frozenset[int]
    lemma_only_enrichable_cols: frozenset[int]
    enrichable_subclasses: frozenset[str]
    enrichable_tantum_values: frozenset[str]
    fold_indices: tuple[int, ...]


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
        enrichable_subclasses = ENRICHABLE_SUBCLASSES
        enrichable_tantum_values = ENRICHABLE_TANTUM_VALUES
        tantum_idx = col_idx.get(TANTUM_COLUMN, -1)
    elif table_type == "affixes":
        no_null_cols = _EMPTY_FROZEN
        blocked_null_podklasa = AFFIX_BLOCKED_NULL_PODKLASA
        cross_source_only_l2 = False
        enrichable_cols = frozenset(
            col_idx[c] for c in AFFIX_ENRICHABLE_COLUMNS if c in col_idx
        )
        lemma_only_cols = _EMPTY_FROZEN
        enrichable_subclasses = frozenset()
        enrichable_tantum_values = frozenset()
        tantum_idx = -1
    elif table_type == "relations":
        if "relation_type" in col_idx:
            hierarchies[col_idx["relation_type"]] = RELATION_TYPE_HIERARCHY
        no_null_cols = _EMPTY_FROZEN
        blocked_null_podklasa = frozenset()
        cross_source_only_l2 = False
        enrichable_cols = _EMPTY_FROZEN
        lemma_only_cols = _EMPTY_FROZEN
        enrichable_subclasses = frozenset()
        enrichable_tantum_values = frozenset()
        tantum_idx = -1
    else:
        msg = f"Unsupported table type for deduplication: {table_type!r}"
        raise ValueError(msg)
    fold_indices = tuple(
        col_idx[c] for c in TABLE_FOLD_COLUMNS[table_type] if c in col_idx
    )
    return DedupSpec(
        table_type=table_type,
        cross_source_only_l2=cross_source_only_l2,
        pos_idx=col_idx.get("pos", -1),
        podklasa_idx=col_idx.get("podklasa", -1),
        gender_idx=col_idx.get("odm.rodzaj", -1),
        animacy_idx=col_idx.get("odm.żywotność", -1),
        personality_idx=col_idx.get("odm.osobowość", -1),
        person_idx=col_idx.get("czas_zaim.osoba", -1),
        tantum_idx=tantum_idx,
        rel_type_idx=col_idx.get("relation_type", -1),
        source_idx=col_idx.get("source", -1),
        target_idx=col_idx.get("target", -1),
        src_pos_idx=col_idx.get("source_pos", -1),
        tgt_pos_idx=col_idx.get("target_pos", -1),
        affix_type_idx=col_idx.get(AFFIX_TYPE_COLUMN, -1),
        affix_idx=col_idx.get("affix", -1),
        no_null_cols=no_null_cols,
        blocked_null_podklasa=blocked_null_podklasa,
        hierarchies=hierarchies,
        enrichable_cols=enrichable_cols,
        lemma_only_enrichable_cols=lemma_only_cols,
        enrichable_subclasses=enrichable_subclasses,
        enrichable_tantum_values=enrichable_tantum_values,
        fold_indices=fold_indices,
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
        origin_datasets={source},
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
            existing.origin_datasets |= row.origin_datasets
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
        return value in spec.enrichable_subclasses
    if idx == spec.tantum_idx:
        return value in spec.enrichable_tantum_values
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


def _gender_compatible_for_enrichment(
    enricher: Candidate,
    base: Candidate,
    spec: DedupSpec,
) -> bool:
    """Forbid animacy/personality on non-masculine ``odm.rodzaj``."""
    if spec.gender_idx < 0:
        return True
    ep, bp = enricher.payload, base.payload
    merged_gender = bp[spec.gender_idx] or ep[spec.gender_idx]
    if not merged_gender or merged_gender == _MASCULINE_LABEL:
        return True
    for col in (spec.animacy_idx, spec.personality_idx):
        if col >= 0 and (bp[col] or ep[col]):
            return False
    return True


def _enrich_pair_columns(
    enricher: Candidate,
    base: Candidate,
    spec: DedupSpec,
    *,
    is_lemma_row: bool,
) -> tuple[int, ...] | None:
    """Return ``E_only`` indices if ``enricher`` can enrich ``base``."""
    if not enricher.origin_datasets.isdisjoint(base.origin_datasets):
        return None
    if not _pos_compatible_for_enrichment(enricher, base, spec):
        return None
    if not _gender_compatible_for_enrichment(enricher, base, spec):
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
    merged_origin = set(base.origin_datasets)
    for enricher, e_only in applied:
        for col in e_only:
            merged_cells[col] = enricher.payload[col]
        merged_datasets |= enricher.datasets
        merged_origin |= enricher.origin_datasets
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
        origin_datasets=merged_origin,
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
            prev.origin_datasets |= cand.origin_datasets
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


def _relation_pos_compatible(
    a_row: Candidate,
    b_row: Candidate,
    spec: DedupSpec,
) -> bool:
    """Return True if ``source_pos`` and ``target_pos`` agree."""
    ap, bp = a_row.payload, b_row.payload
    for col in (spec.src_pos_idx, spec.tgt_pos_idx):
        if col < 0:
            continue
        av, bv = ap[col], bp[col]
        if av and bv and av != bv:
            return False
    return True


def _merge_relation_pair(
    a_row: Candidate,
    b_row: Candidate,
    spec: DedupSpec,
) -> Candidate:
    """Join derivation-affix ``a_row`` with subtype ``b_row``."""
    ap, bp = a_row.payload, b_row.payload
    merged = list(ap)
    merged[spec.rel_type_idx] = bp[spec.rel_type_idx]
    if spec.src_pos_idx >= 0:
        merged[spec.src_pos_idx] = ap[spec.src_pos_idx] or bp[spec.src_pos_idx]
    if spec.tgt_pos_idx >= 0:
        merged[spec.tgt_pos_idx] = ap[spec.tgt_pos_idx] or bp[spec.tgt_pos_idx]
    merged[spec.affix_type_idx] = ap[spec.affix_type_idx]
    merged[spec.affix_idx] = ap[spec.affix_idx]
    new_private = frozenset(
        col
        for col, val in enumerate(merged)
        if val
        and not (
            (ap[col] == val and col not in a_row.private_only_cols)
            or (bp[col] == val and col not in b_row.private_only_cols)
        )
    )
    return Candidate(
        payload=tuple(merged),
        datasets=a_row.datasets | b_row.datasets,
        private_only_cols=new_private or _EMPTY_FROZEN,
        origin_datasets=a_row.origin_datasets | b_row.origin_datasets,
    )


def _bipartite_components(
    edges: list[tuple[int, int]],
) -> list[tuple[set[int], set[int], list[tuple[int, int]]]]:
    """Return connected components of compatible ``(a, b)`` edges."""
    adj_a: dict[int, list[int]] = {}
    adj_b: dict[int, list[int]] = {}
    for a_idx, b_idx in edges:
        adj_a.setdefault(a_idx, []).append(b_idx)
        adj_b.setdefault(b_idx, []).append(a_idx)
    seen_a: set[int] = set()
    seen_b: set[int] = set()
    components: list[tuple[set[int], set[int], list[tuple[int, int]]]] = []
    for start_a in adj_a:
        if start_a in seen_a:
            continue
        comp_a: set[int] = {start_a}
        comp_b: set[int] = set()
        queue: deque[tuple[bool, int]] = deque([(True, start_a)])
        seen_a.add(start_a)
        while queue:
            is_a, node = queue.popleft()
            if is_a:
                for nxt in adj_a[node]:
                    if nxt not in seen_b:
                        seen_b.add(nxt)
                        comp_b.add(nxt)
                        queue.append((False, nxt))
            else:
                for nxt in adj_b[node]:
                    if nxt not in seen_a:
                        seen_a.add(nxt)
                        comp_a.add(nxt)
                        queue.append((True, nxt))
        comp_edges = [
            (a_idx, b_idx) for a_idx, b_idx in edges if a_idx in comp_a
        ]
        components.append((comp_a, comp_b, comp_edges))
    return components


def _partition_relation_rows(
    rows: list[Candidate],
    spec: DedupSpec,
) -> tuple[list[int], list[int]]:
    """Split rows into derivation-affix (A) and subtype (B) indices."""
    a_indices: list[int] = []
    b_indices: list[int] = []
    for idx, row in enumerate(rows):
        p = row.payload
        rel = p[spec.rel_type_idx]
        has_affix = bool(p[spec.affix_idx])
        has_affix_type = bool(p[spec.affix_type_idx])
        if rel == DERIVATION_TYPE and has_affix and has_affix_type:
            a_indices.append(idx)
        elif (
            rel in _DERIVATION_SUBTYPES
            and not has_affix
            and not has_affix_type
        ):
            b_indices.append(idx)
    return a_indices, b_indices


def _apply_relation_join(
    rows: list[Candidate],
    spec: DedupSpec,
    stats: DedupStats,
) -> list[Candidate]:
    """Level 3 for ``relations.tsv``: join affix with subtype."""
    if (
        len(rows) <= 1
        or spec.rel_type_idx < 0
        or spec.affix_idx < 0
        or spec.affix_type_idx < 0
    ):
        return rows
    a_indices, b_indices = _partition_relation_rows(rows, spec)
    if not a_indices or not b_indices:
        return rows
    edges = [
        (a_idx, b_idx)
        for a_idx in a_indices
        for b_idx in b_indices
        if _relation_pos_compatible(rows[a_idx], rows[b_idx], spec)
    ]
    if not edges:
        return rows
    consumed: set[int] = set()
    joined: list[Candidate] = []
    for comp_a, comp_b, comp_edges in _bipartite_components(edges):
        if len(comp_edges) >= len(comp_a) + len(comp_b):
            continue
        consumed |= comp_a
        consumed |= comp_b
        joined.extend(
            _merge_relation_pair(rows[a_idx], rows[b_idx], spec)
            for a_idx, b_idx in comp_edges
        )
    if not consumed:
        return rows
    combined = [row for idx, row in enumerate(rows) if idx not in consumed]
    combined.extend(joined)
    out = _exact_dedup(combined, DedupStats())
    stats.complementary += len(rows) - len(out)
    return out


def _apply_complementary_enrichment(
    rows: list[Candidate],
    group_key: tuple[str, str],
    spec: DedupSpec,
    stats: DedupStats,
) -> list[Candidate]:
    """Level 3: mutually enrich compatible rows."""
    if spec.table_type == "relations":
        return _apply_relation_join(rows, spec, stats)
    if spec.table_type not in {"records", "affixes"} or len(rows) <= 1:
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


def _fold_column(
    rows: list[Candidate],
    col_idx: int,
    stats: DedupStats,
) -> list[Candidate]:
    """Fold non-empty ``col_idx`` values sharing provenance."""
    out: list[Candidate] = []
    groups: dict[
        tuple[frozenset[str], frozenset[int], tuple[str, ...]],
        list[Candidate],
    ] = {}
    for row in rows:
        val = row.payload[col_idx]
        if not val:
            out.append(row)
            continue
        key = (
            frozenset(row.datasets),
            row.private_only_cols,
            row.payload[:col_idx] + row.payload[col_idx + 1 :],
        )
        groups.setdefault(key, []).append(row)
    for grp in groups.values():
        if len(grp) == 1:
            out.append(grp[0])
            continue
        rep = grp[0]
        merged_val = DATASET_SEPARATOR.join(
            sorted({item.payload[col_idx] for item in grp})
        )
        merged_payload = (
            *rep.payload[:col_idx],
            merged_val,
            *rep.payload[col_idx + 1 :],
        )
        merged_origin: set[str] = set()
        for item in grp:
            merged_origin |= item.origin_datasets
        out.append(
            Candidate(
                payload=merged_payload,
                datasets=set(rep.datasets),
                private_only_cols=rep.private_only_cols,
                origin_datasets=merged_origin,
            )
        )
        stats.folded += len(grp) - 1
    return out


@dataclass(frozen=True, slots=True)
class _MascFoldRule:
    target_col: int
    pair: frozenset[str]
    require_animacy: str | None = None
    require_empty_personality: bool = False


def _fold_masc_binary(
    rows: list[Candidate],
    rule: _MascFoldRule,
    spec: DedupSpec,
    stats: DedupStats,
) -> list[Candidate]:
    """Fold complete masculine binary pair into empty target cell."""
    out: list[Candidate] = []
    groups: dict[
        tuple[frozenset[str], frozenset[int], tuple[str, ...]],
        list[Candidate],
    ] = {}
    target_col = rule.target_col
    g_idx, a_idx, p_idx = (
        spec.gender_idx,
        spec.animacy_idx,
        spec.personality_idx,
    )
    for row in rows:
        p = row.payload
        if (
            p[g_idx] != _MASCULINE_LABEL
            or p[target_col] not in rule.pair
            or (
                rule.require_animacy is not None
                and p[a_idx] != rule.require_animacy
            )
            or (rule.require_empty_personality and p_idx >= 0 and p[p_idx])
        ):
            out.append(row)
            continue
        key = (
            frozenset(row.datasets),
            row.private_only_cols,
            p[:target_col] + p[target_col + 1 :],
        )
        groups.setdefault(key, []).append(row)
    for grp in groups.values():
        if {item.payload[target_col] for item in grp} != rule.pair:
            out.extend(grp)
            continue
        rep = grp[0]
        merged_payload = (
            *rep.payload[:target_col],
            "",
            *rep.payload[target_col + 1 :],
        )
        merged_origin: set[str] = set()
        for item in grp:
            merged_origin |= item.origin_datasets
        priv = (
            rep.private_only_cols - {target_col}
            if target_col in rep.private_only_cols
            else rep.private_only_cols
        )
        out.append(
            Candidate(
                payload=merged_payload,
                datasets=set(rep.datasets),
                private_only_cols=priv or _EMPTY_FROZEN,
                origin_datasets=merged_origin,
            )
        )
        stats.folded += len(grp) - 1
    return out


def _apply_syncretism_folding(
    rows: list[Candidate],
    spec: DedupSpec,
    stats: DedupStats,
) -> list[Candidate]:
    """Level 4: fold masculine tree pairs, then fold with ``|``."""
    out = rows
    if spec.table_type in {"records", "affixes"}:
        if (
            len(out) > 1
            and spec.gender_idx >= 0
            and spec.animacy_idx >= 0
            and spec.personality_idx >= 0
        ):
            out = _fold_masc_binary(
                out,
                _MascFoldRule(
                    spec.personality_idx,
                    _PERSONALITY_PAIR,
                    require_animacy="żywotny",
                ),
                spec,
                stats,
            )
        if len(out) > 1 and spec.gender_idx >= 0 and spec.animacy_idx >= 0:
            out = _fold_masc_binary(
                out,
                _MascFoldRule(
                    spec.animacy_idx,
                    _ANIMACY_PAIR,
                    require_empty_personality=True,
                ),
                spec,
                stats,
            )
    for col_idx in spec.fold_indices:
        if len(out) <= 1:
            break
        out = _fold_column(out, col_idx, stats)
    return out


def _directed_copies(
    src_dataset: str,
    undirected: tuple[str, ...],
    groups: dict[tuple[str, str], list[tuple[str, tuple[str, ...]]]],
    spec: DedupSpec,
) -> list[tuple[tuple[str, str], tuple[str, tuple[str, ...]]]]:
    """Return copies of directed ``derywacja`` rows matching a pair."""
    a_word, b_word = undirected[spec.source_idx], undirected[spec.target_idx]
    a_pos = undirected[spec.src_pos_idx] if spec.src_pos_idx >= 0 else ""
    b_pos = undirected[spec.tgt_pos_idx] if spec.tgt_pos_idx >= 0 else ""
    copies = []
    for key, pos_pair in (
        ((a_word, b_word), (a_pos, b_pos)),
        ((b_word, a_word), (b_pos, a_pos)),
    ):
        for dataset, payload in groups.get(key, ()):
            if (
                dataset == src_dataset
                or payload[spec.rel_type_idx] != DERIVATION_TYPE
            ):
                continue
            cells = list(payload)
            for idx, value in zip(
                (spec.src_pos_idx, spec.tgt_pos_idx), pos_pair, strict=True
            ):
                if idx >= 0 and not cells[idx] and value:
                    cells[idx] = value
            copies.append((key, (src_dataset, tuple(cells))))
    return copies


def subsume_undirected_relations(
    groups: dict[tuple[str, str], list[tuple[str, tuple[str, ...]]]],
    spec: DedupSpec,
    stats: DedupStats,
) -> None:
    """Level 2b: drop undirected derivations covered by directed ones.

    The undirected row's dataset moves to every matching directed row
    (as an extra copy that Level 1 merges into it).
    """
    if min(spec.rel_type_idx, spec.source_idx, spec.target_idx) < 0:
        return
    removals: list[tuple[tuple[str, str], tuple[str, tuple[str, ...]]]] = []
    additions = []
    for key, rows in groups.items():
        for row in rows:
            dataset, payload = row
            if payload[spec.rel_type_idx] != UNDIRECTED_DERIVATION_TYPE:
                continue
            copies = _directed_copies(dataset, payload, groups, spec)
            if copies:
                removals.append((key, row))
                additions.extend(copies)
                stats.subsumed += 1
    for key, row in removals:
        groups[key].remove(row)
    for key, row in additions:
        groups[key].append(row)


def deduplicate_group(
    group_key: tuple[str, str],
    raw_rows: list[tuple[str, tuple[str, ...]]],
    spec: DedupSpec,
    public_ids: frozenset[str],
    stats: DedupStats,
) -> list[Candidate]:
    """Run Level 1 -> Level 2 -> Level 3 -> Level 4 on one group."""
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
    if len(candidates) <= 1:
        return candidates
    candidates = _apply_syncretism_folding(candidates, spec, stats)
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
    "subsume_undirected_relations",
]
