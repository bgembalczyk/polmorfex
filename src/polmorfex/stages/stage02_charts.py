"""Interactive Plotly HTML dashboards for Stage 02 relation tables."""

import html
import time
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import plotly.graph_objects as go

from polmorfex.stages.stage02_word_relations import (
    DEFAULT_OUTPUT_DIR as DEFAULT_STAGE02_DIR,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

DEFAULT_CHARTS_DIR = DEFAULT_STAGE02_DIR / "charts"

_TOP_MORPHEMES = 25
_TOP_PRODUCTIVE_LEMMAS = 20
_TOP_PARADIGMS = 25
_TOP_ENDINGS = 25
_HIST_MIN_DIFF = -10
_HIST_MAX_DIFF = 12
_MAX_WORD_LEN_PLOT = 35
_MAX_PARADIGM_HIST = 80
_MAX_DERIV_PER_LEMMA_HIST = 15
_SANKEY_MIN_COUNT = 5
_MIN_MULTI_SOURCES = 2

_POS_LABELS: dict[str, str] = {
    "N": "Noun (N)",
    "V": "Verb (V)",
    "J": "Adjective (J)",
    "R": "Adverb (R)",
    "U": "Participle / Other (U)",
}

_SOURCE_NAMES: tuple[str, ...] = (
    "unisegments_metamorphosis",
    "sgjp",
    "polimorf",
    "nkjp1m",
)

_SOURCE_SHORT: tuple[str, ...] = (
    "metamorphosis",
    "sgjp",
    "polimorf",
    "nkjp1m",
)

_PALETTE_PRIMARY = "#2563eb"
_PALETTE_SECONDARY = "#0d9488"
_PALETTE_ACCENT = "#d97706"
_PALETTE_MUTED = "#64748b"

_DASHBOARD_CSS = """
body {
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  margin: 0;
  padding: 24px 32px 48px;
  background: #f8fafc;
  color: #0f172a;
}
header {
  max-width: 1280px;
  margin: 0 auto 24px;
}
h1 {
  margin: 0 0 6px;
  font-size: 1.75rem;
}
.subtitle {
  margin: 0;
  color: #475569;
  font-size: 0.95rem;
}
.kpi-grid {
  max-width: 1280px;
  margin: 0 auto 24px;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px;
}
.kpi-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 14px 16px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.kpi-label {
  font-size: 0.8rem;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.kpi-value {
  font-size: 1.45rem;
  font-weight: 700;
  margin-top: 4px;
  color: #0f172a;
}
.chart-section {
  max-width: 1280px;
  margin: 0 auto 24px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 18px 20px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
}
.chart-section h2 {
  margin: 0 0 4px;
  font-size: 1.15rem;
}
.chart-note {
  margin: 0 0 12px;
  color: #475569;
  font-size: 0.9rem;
}
"""


@dataclass(frozen=True, slots=True)
class DerivationsStats:
    """Aggregated distributions extracted from ``derivations.tsv``."""

    total_pairs: int
    unique_words: int
    unique_base_lemmas: int
    affix_types: Counter[str]
    pos_transitions: Counter[tuple[str, str]]
    morpheme_counts: Counter[tuple[str, str]]
    morpheme_examples: dict[tuple[str, str], tuple[str, str]]
    morpheme_top_pos: dict[tuple[str, str], Counter[tuple[str, str]]]
    derivations_per_lemma: Counter[str]
    len_diff_by_affix: dict[str, Counter[int]]


@dataclass(frozen=True, slots=True)
class InflectionsStats:
    """Aggregated distributions extracted from ``inflections.tsv``."""

    total_pairs: int
    unique_base_lemmas: int
    source_combos: Counter[str]
    source_counts: Counter[int]
    per_source: Counter[str]
    forms_per_lemma: Counter[str]
    word_lengths: Counter[int]
    lemma_lengths: Counter[int]
    length_diffs: Counter[int]
    ending_rules: Counter[str]
    ending_examples: dict[str, tuple[str, str]]


@dataclass(frozen=True, slots=True)
class Stage02ChartsResult:
    """Summary of generated interactive HTML dashboards."""

    derivations_html: Path
    inflections_html: Path
    derivations_pairs: int
    inflections_pairs: int
    elapsed_seconds: float


def _ending_rule(base_lemma: str, word: str) -> str:
    limit = min(len(base_lemma), len(word))
    idx = 0
    while idx < limit and base_lemma[idx] == word[idx]:
        idx += 1
    base_tail = base_lemma[idx:] or "∅"
    word_tail = word[idx:] or "∅"
    return f"-{base_tail} → -{word_tail}"


def collect_derivations_stats(tsv_path: Path) -> DerivationsStats:
    """Stream ``derivations.tsv`` and compute chart distributions."""
    words: set[str] = set()
    affix_types: Counter[str] = Counter()
    pos_transitions: Counter[tuple[str, str]] = Counter()
    morpheme_counts: Counter[tuple[str, str]] = Counter()
    morpheme_examples: dict[tuple[str, str], tuple[str, str]] = {}
    morpheme_top_pos: dict[tuple[str, str], Counter[tuple[str, str]]] = {}
    derivations_per_lemma: Counter[str] = Counter()
    len_diff_by_affix: dict[str, Counter[int]] = {
        "suffix": Counter(),
        "prefix": Counter(),
    }
    total_pairs = 0

    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            parts = line.rstrip("\r\n").split("\t")
            word, lemma, morph, atype, src_pos, tgt_pos = parts[:6]
            total_pairs += 1
            words.add(word)
            affix_types[atype] += 1
            pos_pair = (src_pos, tgt_pos)
            pos_transitions[pos_pair] += 1
            mkey = (atype, morph)
            morpheme_counts[mkey] += 1
            if mkey not in morpheme_examples:
                morpheme_examples[mkey] = (lemma, word)
                morpheme_top_pos[mkey] = Counter()
            morpheme_top_pos[mkey][pos_pair] += 1
            derivations_per_lemma[lemma] += 1
            diff_bucket = len_diff_by_affix.setdefault(atype, Counter())
            diff_bucket[len(word) - len(lemma)] += 1

    return DerivationsStats(
        total_pairs=total_pairs,
        unique_words=len(words),
        unique_base_lemmas=len(derivations_per_lemma),
        affix_types=affix_types,
        pos_transitions=pos_transitions,
        morpheme_counts=morpheme_counts,
        morpheme_examples=morpheme_examples,
        morpheme_top_pos=morpheme_top_pos,
        derivations_per_lemma=derivations_per_lemma,
        len_diff_by_affix=len_diff_by_affix,
    )


def collect_inflections_stats(tsv_path: Path) -> InflectionsStats:
    """Stream ``inflections.tsv`` and compute chart distributions."""
    source_combos: Counter[str] = Counter()
    source_counts: Counter[int] = Counter()
    per_source: Counter[str] = Counter()
    forms_per_lemma: Counter[str] = Counter()
    word_lengths: Counter[int] = Counter()
    lemma_lengths: Counter[int] = Counter()
    length_diffs: Counter[int] = Counter()
    ending_rules: Counter[str] = Counter()
    ending_examples: dict[str, tuple[str, str]] = {}
    total_pairs = 0

    with tsv_path.open("r", encoding="utf-8") as handle:
        handle.readline()
        for line in handle:
            word, lemma, f_meta, f_sgjp, f_poli, f_nkjp, cnt = line.rstrip(
                "\r\n"
            ).split("\t")
            total_pairs += 1
            flags = (
                f_meta == "1",
                f_sgjp == "1",
                f_poli == "1",
                f_nkjp == "1",
            )
            combo_parts: list[str] = []
            for is_set, full_name, short_name in zip(
                flags,
                _SOURCE_NAMES,
                _SOURCE_SHORT,
                strict=True,
            ):
                if is_set:
                    per_source[full_name] += 1
                    combo_parts.append(short_name)
            source_combos[" + ".join(combo_parts)] += 1
            source_counts[int(cnt)] += 1
            forms_per_lemma[lemma] += 1
            wlen = len(word)
            llen = len(lemma)
            word_lengths[wlen] += 1
            lemma_lengths[llen] += 1
            length_diffs[wlen - llen] += 1
            rule = _ending_rule(lemma, word)
            ending_rules[rule] += 1
            if rule not in ending_examples:
                ending_examples[rule] = (lemma, word)

    return InflectionsStats(
        total_pairs=total_pairs,
        unique_base_lemmas=len(forms_per_lemma),
        source_combos=source_combos,
        source_counts=source_counts,
        per_source=per_source,
        forms_per_lemma=forms_per_lemma,
        word_lengths=word_lengths,
        lemma_lengths=lemma_lengths,
        length_diffs=length_diffs,
        ending_rules=ending_rules,
        ending_examples=ending_examples,
    )


def _format_int(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def _pos_label(code: str) -> str:
    return _POS_LABELS.get(code, code)


def _apply_base_layout(
    fig: go.Figure,
    title: str,
    height: int = 440,
) -> None:
    fig.update_layout(
        title={"text": title, "font": {"size": 15}},
        height=height,
        template="plotly_white",
        margin={"l": 60, "r": 30, "t": 56, "b": 54},
        hovermode="closest",
    )


def _deriv_sankey_fig(stats: DerivationsStats) -> go.Figure:
    edges = [
        (src, tgt, cnt)
        for (src, tgt), cnt in stats.pos_transitions.most_common()
        if cnt >= _SANKEY_MIN_COUNT
    ]
    if not edges:
        edges = [
            (src, tgt, cnt)
            for (src, tgt), cnt in stats.pos_transitions.most_common()
        ]
    src_codes = sorted({src for src, _, _ in edges})
    tgt_codes = sorted({tgt for _, tgt, _ in edges})
    labels = [f"Source: {_pos_label(c)}" for c in src_codes] + [
        f"Target: {_pos_label(c)}" for c in tgt_codes
    ]
    src_idx = {c: i for i, c in enumerate(src_codes)}
    tgt_idx = {c: len(src_codes) + i for i, c in enumerate(tgt_codes)}

    fig = go.Figure(
        data=[
            go.Sankey(
                arrangement="snap",
                node={
                    "pad": 18,
                    "thickness": 20,
                    "label": labels,
                    "color": [_PALETTE_PRIMARY] * len(src_codes)
                    + [_PALETTE_SECONDARY] * len(tgt_codes),
                },
                link={
                    "source": [src_idx[src] for src, _, _ in edges],
                    "target": [tgt_idx[tgt] for _, tgt, _ in edges],
                    "value": [cnt for _, _, cnt in edges],
                    "hovertemplate": (
                        "%{source.label} → %{target.label}<br>"
                        "Pairs: %{value:,}<extra></extra>"
                    ),
                },
            )
        ]
    )
    _apply_base_layout(fig, "POS Transitions (Source → Target)", 460)
    return fig


def _morpheme_bar_data(
    stats: DerivationsStats,
    items: list[tuple[tuple[str, str], int]],
) -> tuple[list[str], list[int], list[str], list[str]]:
    ordered = list(reversed(items))
    labels: list[str] = []
    counts: list[int] = []
    colors: list[str] = []
    hovers: list[str] = []
    for (atype, morph), cnt in ordered:
        display = f"-{morph}" if atype == "suffix" else f"{morph}-"
        labels.append(display)
        counts.append(cnt)
        colors.append(
            _PALETTE_PRIMARY if atype == "suffix" else _PALETTE_ACCENT
        )
        base, derived = stats.morpheme_examples[(atype, morph)]
        top_pos_pair, _ = stats.morpheme_top_pos[(atype, morph)].most_common(
            1
        )[0]
        hovers.append(
            f"<b>{display}</b> ({atype})<br>"
            f"Pairs: {_format_int(cnt)}<br>"
            f"Main POS: {top_pos_pair[0]} → {top_pos_pair[1]}<br>"
            f"Example: {base} → {derived}"
        )
    return labels, counts, colors, hovers


def _deriv_top_morphemes_fig(stats: DerivationsStats) -> go.Figure:
    all_top = stats.morpheme_counts.most_common(_TOP_MORPHEMES)
    suf_top = [
        item
        for item in stats.morpheme_counts.most_common()
        if item[0][0] == "suffix"
    ][:_TOP_MORPHEMES]
    pre_top = [
        item
        for item in stats.morpheme_counts.most_common()
        if item[0][0] == "prefix"
    ][:_TOP_MORPHEMES]

    fig = go.Figure()
    for idx, (name, group) in enumerate(
        (
            ("All affixes", all_top),
            ("Suffixes only", suf_top),
            ("Prefixes only", pre_top),
        )
    ):
        labels, counts, colors, hovers = _morpheme_bar_data(stats, group)
        fig.add_trace(
            go.Bar(
                x=counts,
                y=labels,
                orientation="h",
                name=name,
                marker={"color": colors},
                hovertext=hovers,
                hovertemplate="%{hovertext}<extra></extra>",
                visible=(idx == 0),
            )
        )

    _apply_base_layout(
        fig,
        f"Top {_TOP_MORPHEMES} Productive Morphemes (Filterable)",
        height=640,
    )
    fig.update_layout(
        xaxis_title="Number of derivational pairs",
        yaxis_title="Morpheme",
        updatemenus=[
            {
                "type": "buttons",
                "direction": "right",
                "x": 1.0,
                "xanchor": "right",
                "y": 1.12,
                "buttons": [
                    {
                        "label": "All",
                        "method": "update",
                        "args": [{"visible": [True, False, False]}],
                    },
                    {
                        "label": "Suffixes",
                        "method": "update",
                        "args": [{"visible": [False, True, False]}],
                    },
                    {
                        "label": "Prefixes",
                        "method": "update",
                        "args": [{"visible": [False, False, True]}],
                    },
                ],
            }
        ],
    )
    return fig


def _deriv_pos_heatmap_fig(stats: DerivationsStats) -> go.Figure:
    codes = sorted(
        {c for pair in stats.pos_transitions for c in pair},
    )
    z_values = [
        [stats.pos_transitions.get((src, tgt), 0) for tgt in codes]
        for src in codes
    ]
    text_values = [
        [f"{val:,}" if val > 0 else "" for val in row] for row in z_values
    ]
    x_labels = [_pos_label(c) for c in codes]
    y_labels = [_pos_label(c) for c in codes]

    fig = go.Figure(
        data=[
            go.Heatmap(
                z=z_values,
                x=x_labels,
                y=y_labels,
                text=text_values,
                texttemplate="%{text}",
                colorscale="Blues",
                hovertemplate=(
                    "Source: %{y}<br>Target: %{x}<br>"
                    "Pairs: %{z:,}<extra></extra>"
                ),
            )
        ]
    )
    _apply_base_layout(fig, "POS Transition Matrix (Source vs Target)", 430)
    fig.update_layout(
        xaxis_title="Target POS",
        yaxis_title="Source POS",
    )
    return fig


def _deriv_productivity_fig(stats: DerivationsStats) -> go.Figure:
    top_lemmas = list(
        reversed(
            stats.derivations_per_lemma.most_common(_TOP_PRODUCTIVE_LEMMAS)
        )
    )
    fig = go.Figure(
        data=[
            go.Bar(
                x=[cnt for _, cnt in top_lemmas],
                y=[lemma for lemma, _ in top_lemmas],
                orientation="h",
                marker={"color": _PALETTE_SECONDARY},
                hovertemplate=(
                    "Base lemma: <b>%{y}</b><br>"
                    "Direct derivatives: %{x}<extra></extra>"
                ),
            )
        ]
    )
    _apply_base_layout(
        fig,
        f"Top {_TOP_PRODUCTIVE_LEMMAS} Most Productive Base Lemmas",
        height=540,
    )
    fig.update_layout(
        xaxis_title="Direct derivational children",
        yaxis_title="Base lemma",
    )
    return fig


def _deriv_len_diff_fig(stats: DerivationsStats) -> go.Figure:
    xs = list(range(_HIST_MIN_DIFF, _HIST_MAX_DIFF + 1))
    fig = go.Figure()
    for atype, color, label in (
        ("suffix", _PALETTE_PRIMARY, "Suffix derivations"),
        ("prefix", _PALETTE_ACCENT, "Prefix derivations"),
    ):
        counts = stats.len_diff_by_affix.get(atype, Counter())
        fig.add_trace(
            go.Bar(
                x=xs,
                y=[counts.get(val, 0) for val in xs],
                name=label,
                marker={"color": color},
                hovertemplate=(
                    f"{label}<br>len(word) - len(base_lemma) = %{{x}}<br>"
                    "Pairs: %{y:,}<extra></extra>"
                ),
            )
        )
    _apply_base_layout(
        fig,
        "Word Length Change: len(word) - len(base_lemma)",
        height=420,
    )
    fig.update_layout(
        barmode="group",
        xaxis_title="Length difference (characters)",
        yaxis_title="Pairs",
    )
    return fig


def _deriv_fanout_hist_fig(stats: DerivationsStats) -> go.Figure:
    buckets: Counter[int] = Counter()
    for cnt in stats.derivations_per_lemma.values():
        buckets[min(cnt, _MAX_DERIV_PER_LEMMA_HIST)] += 1
    xs = list(range(1, _MAX_DERIV_PER_LEMMA_HIST + 1))
    labels = [
        f"{x}+" if x == _MAX_DERIV_PER_LEMMA_HIST else str(x) for x in xs
    ]
    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=[buckets.get(x, 0) for x in xs],
                marker={"color": _PALETTE_PRIMARY},
                hovertemplate=(
                    "Derivatives per base lemma: <b>%{x}</b><br>"
                    "Base lemmas: %{y:,}<extra></extra>"
                ),
            )
        ]
    )
    _apply_base_layout(fig, "Distribution of Derivatives per Base Lemma", 400)
    fig.update_layout(
        xaxis_title="Direct derivatives per base lemma",
        yaxis_title="Number of base lemmas",
        updatemenus=_lin_log_buttons(),
    )
    return fig


def _lin_log_buttons() -> list[dict[str, object]]:
    return [
        {
            "type": "buttons",
            "direction": "right",
            "x": 1.0,
            "xanchor": "right",
            "y": 1.14,
            "buttons": [
                {
                    "label": "Linear",
                    "method": "relayout",
                    "args": [{"yaxis.type": "linear"}],
                },
                {
                    "label": "Log",
                    "method": "relayout",
                    "args": [{"yaxis.type": "log"}],
                },
            ],
        }
    ]


def _x_lin_log_buttons() -> list[dict[str, object]]:
    return [
        {
            "type": "buttons",
            "direction": "right",
            "x": 1.0,
            "xanchor": "right",
            "y": 1.14,
            "buttons": [
                {
                    "label": "Log X",
                    "method": "relayout",
                    "args": [{"xaxis.type": "log"}],
                },
                {
                    "label": "Linear X",
                    "method": "relayout",
                    "args": [{"xaxis.type": "linear"}],
                },
            ],
        }
    ]


def _infl_source_combos_fig(stats: InflectionsStats) -> go.Figure:
    combos = list(reversed(stats.source_combos.most_common()))
    fig = go.Figure(
        data=[
            go.Bar(
                x=[cnt for _, cnt in combos],
                y=[name for name, _ in combos],
                orientation="h",
                marker={"color": _PALETTE_PRIMARY},
                hovertemplate=(
                    "Sources: <b>%{y}</b><br>Pairs: %{x:,}<extra></extra>"
                ),
            )
        ]
    )
    _apply_base_layout(
        fig,
        "Source Overlap Combinations (Log / Linear Scale)",
        height=420,
    )
    fig.update_layout(
        xaxis={"title": "Inflectional pairs", "type": "log"},
        yaxis_title="Source combination",
        updatemenus=_x_lin_log_buttons(),
    )
    return fig


def _infl_source_coverage_fig(stats: InflectionsStats) -> go.Figure:
    src_x = list(_SOURCE_NAMES)
    src_y = [stats.per_source.get(name, 0) for name in _SOURCE_NAMES]
    cnt_keys = sorted(stats.source_counts)
    cnt_x = [f"{k} source{'s' if k != 1 else ''}" for k in cnt_keys]
    cnt_y = [stats.source_counts[k] for k in cnt_keys]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=src_x,
            y=src_y,
            name="By source",
            marker={"color": _PALETTE_SECONDARY},
            hovertemplate="Source: %{x}<br>Pairs: %{y:,}<extra></extra>",
            visible=True,
        )
    )
    fig.add_trace(
        go.Bar(
            x=cnt_x,
            y=cnt_y,
            name="By source count",
            marker={"color": _PALETTE_ACCENT},
            hovertemplate="Agreement: %{x}<br>Pairs: %{y:,}<extra></extra>",
            visible=False,
        )
    )
    _apply_base_layout(
        fig,
        "Per-Source Coverage & Multi-Source Agreement",
        420,
    )
    fig.update_layout(
        yaxis={"title": "Pairs", "type": "log"},
        updatemenus=[
            {
                "type": "buttons",
                "direction": "right",
                "x": 1.0,
                "xanchor": "right",
                "y": 1.14,
                "buttons": [
                    {
                        "label": "Per Source",
                        "method": "update",
                        "args": [{"visible": [True, False]}],
                    },
                    {
                        "label": "Source Count",
                        "method": "update",
                        "args": [{"visible": [False, True]}],
                    },
                    {
                        "label": "Log Y",
                        "method": "relayout",
                        "args": [{"yaxis.type": "log"}],
                    },
                    {
                        "label": "Linear Y",
                        "method": "relayout",
                        "args": [{"yaxis.type": "linear"}],
                    },
                ],
            }
        ],
    )
    return fig


def _infl_paradigm_hist_fig(stats: InflectionsStats) -> go.Figure:
    buckets: Counter[int] = Counter()
    for cnt in stats.forms_per_lemma.values():
        buckets[min(cnt, _MAX_PARADIGM_HIST)] += 1
    xs = list(range(1, _MAX_PARADIGM_HIST + 1))
    labels = [f"{x}+" if x == _MAX_PARADIGM_HIST else str(x) for x in xs]
    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=[buckets.get(x, 0) for x in xs],
                marker={"color": _PALETTE_PRIMARY},
                hovertemplate=(
                    "Forms per base lemma: <b>%{x}</b><br>"
                    "Base lemmas: %{y:,}<extra></extra>"
                ),
            )
        ]
    )
    _apply_base_layout(
        fig,
        "Paradigm Size Distribution (Forms per Base Lemma)",
        height=430,
    )
    fig.update_layout(
        xaxis_title="Inflected forms per base lemma",
        yaxis_title="Number of base lemmas",
        updatemenus=_lin_log_buttons(),
    )
    return fig


def _infl_top_paradigms_fig(stats: InflectionsStats) -> go.Figure:
    top = list(reversed(stats.forms_per_lemma.most_common(_TOP_PARADIGMS)))
    fig = go.Figure(
        data=[
            go.Bar(
                x=[cnt for _, cnt in top],
                y=[lemma for lemma, _ in top],
                orientation="h",
                marker={"color": _PALETTE_SECONDARY},
                hovertemplate=(
                    "Base lemma: <b>%{y}</b><br>"
                    "Unambiguous inflected forms: %{x}<extra></extra>"
                ),
            )
        ]
    )
    _apply_base_layout(
        fig,
        f"Top {_TOP_PARADIGMS} Largest Inflectional Paradigms",
        height=620,
    )
    fig.update_layout(
        xaxis_title="Unambiguous inflected forms",
        yaxis_title="Base lemma",
    )
    return fig


def _infl_lengths_fig(stats: InflectionsStats) -> go.Figure:
    xs = list(range(1, _MAX_WORD_LEN_PLOT + 1))
    diff_xs = list(range(_HIST_MIN_DIFF, _HIST_MAX_DIFF + 1))

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=[stats.word_lengths.get(x, 0) for x in xs],
            mode="lines+markers",
            name="Inflected word length",
            line={"color": _PALETTE_PRIMARY, "width": 2.5},
            visible=True,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=[stats.lemma_lengths.get(x, 0) for x in xs],
            mode="lines+markers",
            name="Base lemma length",
            line={"color": _PALETTE_SECONDARY, "width": 2.5},
            visible=True,
        )
    )
    fig.add_trace(
        go.Bar(
            x=diff_xs,
            y=[stats.length_diffs.get(x, 0) for x in diff_xs],
            name="len(word) - len(base_lemma)",
            marker={"color": _PALETTE_ACCENT},
            visible=False,
        )
    )
    _apply_base_layout(
        fig,
        "Length Distributions: Inflected Word vs Base Lemma",
        height=430,
    )
    fig.update_layout(
        xaxis_title="Characters",
        yaxis_title="Pairs",
        updatemenus=[
            {
                "type": "buttons",
                "direction": "right",
                "x": 1.0,
                "xanchor": "right",
                "y": 1.14,
                "buttons": [
                    {
                        "label": "Word vs Lemma Length",
                        "method": "update",
                        "args": [{"visible": [True, True, False]}],
                    },
                    {
                        "label": "Length Difference",
                        "method": "update",
                        "args": [{"visible": [False, False, True]}],
                    },
                ],
            }
        ],
    )
    return fig


def _infl_top_endings_fig(stats: InflectionsStats) -> go.Figure:
    top = list(reversed(stats.ending_rules.most_common(_TOP_ENDINGS)))
    hovers: list[str] = []
    for rule, cnt in top:
        base, word = stats.ending_examples[rule]
        hovers.append(
            f"<b>{rule}</b><br>"
            f"Pairs: {_format_int(cnt)}<br>"
            f"Example: {base} → {word}"
        )
    fig = go.Figure(
        data=[
            go.Bar(
                x=[cnt for _, cnt in top],
                y=[rule for rule, _ in top],
                orientation="h",
                marker={"color": _PALETTE_ACCENT},
                hovertext=hovers,
                hovertemplate="%{hovertext}<extra></extra>",
            )
        ]
    )
    _apply_base_layout(
        fig,
        f"Top {_TOP_ENDINGS} Inflectional Ending Alternations",
        height=640,
    )
    fig.update_layout(
        xaxis_title="Pairs",
        yaxis_title="Ending rule (base → inflected)",
    )
    return fig


def _render_dashboard_html(
    title: str,
    subtitle: str,
    kpis: Iterable[tuple[str, str]],
    sections: Iterable[tuple[str, str, go.Figure]],
    *,
    include_plotlyjs: str | bool = True,
) -> str:
    kpi_html = "\n".join(
        (
            '<div class="kpi-card">'
            f'<div class="kpi-label">{html.escape(label)}</div>'
            f'<div class="kpi-value">{html.escape(val)}</div>'
            "</div>"
        )
        for label, val in kpis
    )
    section_blocks: list[str] = []
    for idx, (heading, note, fig) in enumerate(sections):
        js_mode: str | bool = include_plotlyjs if idx == 0 else False
        chart_div = fig.to_html(
            full_html=False,
            include_plotlyjs=js_mode,
            config={"responsive": True, "displaylogo": False},
        )
        section_blocks.append(
            '<section class="chart-section">'
            f"<h2>{html.escape(heading)}</h2>"
            f'<p class="chart-note">{html.escape(note)}</p>'
            f"{chart_div}"
            "</section>"
        )
    body_sections = "\n".join(section_blocks)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" '
        'content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n"
        f"<style>{_DASHBOARD_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        "<header>\n"
        f"<h1>{html.escape(title)}</h1>\n"
        f'<p class="subtitle">{html.escape(subtitle)}</p>\n'
        "</header>\n"
        f'<div class="kpi-grid">{kpi_html}</div>\n'
        f"{body_sections}\n"
        "</body>\n"
        "</html>\n"
    )


def build_derivations_dashboard(
    stats: DerivationsStats,
    *,
    include_plotlyjs: str | bool = True,
) -> str:
    """Build interactive HTML dashboard for ``derivations.tsv``."""
    suffix_cnt = stats.affix_types.get("suffix", 0)
    prefix_cnt = stats.affix_types.get("prefix", 0)
    suffix_pct = (
        f"{(suffix_cnt / stats.total_pairs) * 100:.1f}%"
        if stats.total_pairs
        else "0.0%"
    )
    kpis = [
        ("Derivational pairs", _format_int(stats.total_pairs)),
        ("Unique derived words", _format_int(stats.unique_words)),
        ("Unique base lemmas", _format_int(stats.unique_base_lemmas)),
        ("Distinct morphemes", _format_int(len(stats.morpheme_counts))),
        ("Suffixes / Prefixes", f"{_format_int(suffix_cnt)} ({suffix_pct})"),
        ("Prefix pairs", _format_int(prefix_cnt)),
    ]
    sections = [
        (
            "1. POS Flow (Source → Target)",
            "Hover links to inspect derivational category transitions.",
            _deriv_sankey_fig(stats),
        ),
        (
            "2. Most Productive Morphemes",
            (
                "Use the buttons above the chart to switch All / Suffixes / "
                "Prefixes. Hover bars for examples."
            ),
            _deriv_top_morphemes_fig(stats),
        ),
        (
            "3. POS Transition Matrix",
            "Exact pair counts across all source and target POS tags.",
            _deriv_pos_heatmap_fig(stats),
        ),
        (
            "4. Derivational Fan-Out Distribution",
            "How many direct derivatives originate from a single base lemma.",
            _deriv_fanout_hist_fig(stats),
        ),
        (
            "5. Most Productive Base Lemmas",
            "Base lemmas with the highest number of direct derivatives.",
            _deriv_productivity_fig(stats),
        ),
        (
            "6. Length Delta by Affix Type",
            (
                "Character difference len(word) - len(base_lemma) for "
                "suffixes and prefixes."
            ),
            _deriv_len_diff_fig(stats),
        ),
    ]
    return _render_dashboard_html(
        title="Stage 02 — Derivations Explorer (derivations.tsv)",
        subtitle=(
            "Interactive Plotly report built from "
            "data/stages/02_word_relations/derivations.tsv"
        ),
        kpis=kpis,
        sections=sections,
        include_plotlyjs=include_plotlyjs,
    )


def build_inflections_dashboard(
    stats: InflectionsStats,
    *,
    include_plotlyjs: str | bool = True,
) -> str:
    """Build interactive HTML dashboard for ``inflections.tsv``."""
    avg_paradigm = (
        stats.total_pairs / stats.unique_base_lemmas
        if stats.unique_base_lemmas
        else 0.0
    )
    multi_src = sum(
        cnt
        for k, cnt in stats.source_counts.items()
        if k >= _MIN_MULTI_SOURCES
    )
    multi_pct = (
        f"{(multi_src / stats.total_pairs) * 100:.1f}%"
        if stats.total_pairs
        else "0.0%"
    )
    kpis = [
        ("Unambiguous pairs", _format_int(stats.total_pairs)),
        ("Unique base lemmas", _format_int(stats.unique_base_lemmas)),
        ("Avg forms / lemma", f"{avg_paradigm:.1f}"),
        ("2+ source agreement", f"{_format_int(multi_src)} ({multi_pct})"),
        ("Distinct ending rules", _format_int(len(stats.ending_rules))),
    ]
    sections = [
        (
            "1. Source Combinations",
            (
                "Exact overlap between SGJP, PoliMorf, NKJP1M, and "
                "UniSegments Metamorphosis."
            ),
            _infl_source_combos_fig(stats),
        ),
        (
            "2. Source Coverage & Agreement",
            "Switch between individual source totals and multi-source counts.",
            _infl_source_coverage_fig(stats),
        ),
        (
            "3. Paradigm Size Distribution",
            (
                "Number of unambiguous inflected forms per base lemma "
                f"(capped at {_MAX_PARADIGM_HIST}+)."
            ),
            _infl_paradigm_hist_fig(stats),
        ),
        (
            "4. Largest Inflectional Paradigms",
            "Base lemmas with the most unambiguous inflected forms.",
            _infl_top_paradigms_fig(stats),
        ),
        (
            "5. Character Lengths & Length Delta",
            (
                "Toggle between inflected/base length curves and "
                "len(word) - len(base_lemma)."
            ),
            _infl_lengths_fig(stats),
        ),
        (
            "6. Top Inflectional Ending Alternations",
            "Most frequent suffix alternations after longest common prefix.",
            _infl_top_endings_fig(stats),
        ),
    ]
    return _render_dashboard_html(
        title="Stage 02 — Inflections Explorer (inflections.tsv)",
        subtitle=(
            "Interactive Plotly report built from "
            "data/stages/02_word_relations/inflections.tsv"
        ),
        kpis=kpis,
        sections=sections,
        include_plotlyjs=include_plotlyjs,
    )


def build_stage02_charts(
    stage02_dir: Path = DEFAULT_STAGE02_DIR,
    output_dir: Path | None = None,
    *,
    include_plotlyjs: str | bool = True,
) -> Stage02ChartsResult:
    """Generate interactive HTML dashboards for Stage 02 TSV tables."""
    t0 = time.perf_counter()
    target_dir = (
        output_dir if output_dir is not None else stage02_dir / "charts"
    )
    target_dir.mkdir(parents=True, exist_ok=True)

    deriv_stats = collect_derivations_stats(stage02_dir / "derivations.tsv")
    infl_stats = collect_inflections_stats(stage02_dir / "inflections.tsv")

    deriv_path = target_dir / "derivations.html"
    infl_path = target_dir / "inflections.html"
    deriv_path.write_text(
        build_derivations_dashboard(
            deriv_stats,
            include_plotlyjs=include_plotlyjs,
        ),
        encoding="utf-8",
        newline="\n",
    )
    infl_path.write_text(
        build_inflections_dashboard(
            infl_stats,
            include_plotlyjs=include_plotlyjs,
        ),
        encoding="utf-8",
        newline="\n",
    )
    return Stage02ChartsResult(
        derivations_html=deriv_path,
        inflections_html=infl_path,
        derivations_pairs=deriv_stats.total_pairs,
        inflections_pairs=infl_stats.total_pairs,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
