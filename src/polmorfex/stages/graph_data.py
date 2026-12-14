"""Load Stage 02 tables as graphs and rows."""

from dataclasses import dataclass
from operator import itemgetter
from typing import TYPE_CHECKING

import rustworkx as rx

from polmorfex.stages.source_flags import SourceFlag

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class DerivNode:
    """Node payload in the derivations ``rustworkx.PyDiGraph``."""

    word: str
    pos: str


@dataclass(frozen=True, slots=True)
class DerivEdge:
    """Edge payload in the derivations ``rustworkx.PyDiGraph``."""

    morpheme: str
    affix_type: str
    source_pos: str
    target_pos: str
    sources: str


def _read_columns(
    tsv_path: Path,
    names: Sequence[str],
) -> Iterator[tuple[str, ...]]:
    """Yield the requested columns of each row, found by header name."""
    with tsv_path.open("r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\r\n").split("\t")
        missing = [name for name in names if name not in header]
        if missing:
            msg = f"{tsv_path} lacks columns: {', '.join(missing)}"
            raise ValueError(msg)
        pick = itemgetter(*[header.index(name) for name in names])
        for number, line in enumerate(handle, start=2):
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) != len(header):
                msg = f"Malformed row at {tsv_path}:{number}"
                raise ValueError(msg)
            yield pick(parts)


def build_derivations_digraph(
    tsv_path: Path,
) -> rx.PyDiGraph[DerivNode, DerivEdge]:
    """Build a ``rustworkx.PyDiGraph`` (``base_lemma -> word``)."""
    columns = (
        "word",
        "base_lemma",
        "morpheme",
        "affix_type",
        "source_pos",
        "target_pos",
        "sources",
    )
    rows = list(_read_columns(tsv_path, columns))
    # A word's own POS wins over the POS it has as a base; ties are
    # broken alphabetically so row order never matters.
    pos_of: dict[str, str] = {}
    for _, lemma, _, _, src_pos, _, _ in rows:
        pos_of[lemma] = min(src_pos, pos_of.get(lemma, src_pos))
    target_pos: dict[str, str] = {}
    for word, _, _, _, _, tgt_pos, _ in rows:
        target_pos[word] = min(tgt_pos, target_pos.get(word, tgt_pos))
    pos_of.update(target_pos)

    graph: rx.PyDiGraph[DerivNode, DerivEdge] = rx.PyDiGraph()
    node_idx: dict[str, int] = {}

    def node_id(word: str) -> int:
        if word not in node_idx:
            node = DerivNode(word=word, pos=pos_of[word])
            node_idx[word] = graph.add_node(node)
        return node_idx[word]

    for word, lemma, morph, atype, src_pos, tgt_pos, sources in rows:
        graph.add_edge(
            node_id(lemma),
            node_id(word),
            DerivEdge(
                morpheme=morph,
                affix_type=atype,
                source_pos=src_pos,
                target_pos=tgt_pos,
                sources=sources,
            ),
        )
    return graph


@dataclass(frozen=True, slots=True)
class Inflections:
    """Row reader for ``inflections.tsv``."""

    tsv_path: Path
    source_names: tuple[str, ...]

    @classmethod
    def open(cls, tsv_path: Path) -> Inflections:
        """Read the source columns from the header."""
        with tsv_path.open("r", encoding="utf-8") as handle:
            header = handle.readline().rstrip("\r\n").split("\t")
        ids = {source.column: source.source_id for source in SourceFlag}
        names = tuple(ids[column] for column in header if column in ids)
        return cls(tsv_path, names)

    def pairs(self) -> Iterator[tuple[str, ...]]:
        """Yield ``(word, base_lemma)``."""
        return _read_columns(self.tsv_path, ("word", "base_lemma"))

    def rows(self) -> Iterator[tuple[str, str, str]]:
        """Yield ``(word, base_lemma, sources)``."""
        columns = {source.source_id: source.column for source in SourceFlag}
        flags = [columns[name] for name in self.source_names]
        for word, lemma, *values in _read_columns(
            self.tsv_path, ["word", "base_lemma", *flags]
        ):
            sources = ",".join(
                name
                for value, name in zip(values, self.source_names, strict=True)
                if value == "1"
            )
            yield word, lemma, sources
