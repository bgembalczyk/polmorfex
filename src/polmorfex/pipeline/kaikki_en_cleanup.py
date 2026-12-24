"""Stage 00b deferral of broken ``kaikki_enwiktionary`` records.

Nothing is repaired: a record matching a condition goes unchanged to
``deferred/kaikki_enwiktionary/records.tsv``.
"""

import json
import re
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.etymology_cleanup import ETYMON_TEMPLATES

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from polmorfex.pipeline.etymology_cleanup import EtymologyNode

KAIKKI_EN_SOURCE = "kaikki_enwiktionary"
MALFORMED_CONJUGATION_REASON = "malformed_conjugation"
MALFORMED_HEAD_ARG_REASON = "malformed_head_arg"
FORM_WITHOUT_LEMMA_REASON = "form_without_lemma"
INCONSISTENT_HEAD_TAGS_REASON = "inconsistent_head_tags"
INCOMPLETE_ETYMOLOGY_REASON = "incomplete_etymology"
INCONSISTENT_DEGREE_REASON = "inconsistent_degree"
# ``senses.tags`` which a ``head_templates.args.1`` value implies.
HEAD_ARG1_TAGS: dict[str, frozenset[str]] = {
    "f": frozenset({"feminine"}),
    "n": frozenset({"neuter"}),
    "m-in": frozenset({"masculine", "inanimate"}),
    "m-pr": frozenset({"masculine", "person"}),
    "m-anml": frozenset({"masculine", "animal-not-person"}),
    "impf": frozenset({"imperfective"}),
    "pf": frozenset({"perfective"}),
    "-": frozenset({"not-comparable"}),
}
_TRUNCATED_ARGS2 = frozenset({"nf", "int", "pronouns"})
_WIKIDATA_ID_RE = re.compile(r"\bQ\d+\b")
_TEMPLATE_ARG_COLUMNS = tuple(
    f"etymology_templates.args.{number}" for number in (1, 2, 3)
)


def _value(row: Mapping[str, str], column: str) -> Any:  # noqa: ANN401
    """Decode one JSON cell, ``None`` if it is empty or absent."""
    cell = row.get(column, "")
    return json.loads(cell) if cell else None


def _incomplete_columns(
    row: Mapping[str, str], nodes: Sequence[EtymologyNode]
) -> Iterator[str]:
    """Yield the columns which make the etymology incomplete."""
    etymon = [n for n in nodes if n.template_name in ETYMON_TEMPLATES]
    if any(not n.relation for n in etymon):
        yield "etymology_nodes.relation"
    if any(
        n.term in {"", "-"} or "//" in n.term or ", " in n.term for n in etymon
    ):
        yield "etymology_nodes.term"
    if any(n.uncertain for n in etymon):
        yield "etymology_nodes.uncertain"
    names = _value(row, "etymology_templates.name") or []
    for column in _TEMPLATE_ARG_COLUMNS:
        if any(
            name not in ETYMON_TEMPLATES
            and isinstance(arg, str)
            and ("//" in arg or _WIKIDATA_ID_RE.search(arg))
            for name, arg in zip(
                names, _value(row, column) or [], strict=False
            )
        ):
            yield column


def _inconsistent_degree(word: str, lemma: str, tags: set[str]) -> bool:
    """Check the degree tags against the superlative prefix.

    ``na`` and ``nej`` also start valid old and dialectal superlatives.
    """
    if "comparative" in tags:
        return word.startswith("naj") and not lemma.startswith("naj")
    return "superlative" in tags and not word.startswith(("na", "nej"))


def _checks(
    row: Mapping[str, str], nodes: Sequence[EtymologyNode]
) -> Iterator[tuple[str, tuple[str, ...]]]:
    """Yield ``(reason, columns)`` of every condition in order."""
    args2 = _value(row, "head_templates.args.2") or ""
    lemma = _value(row, "senses.form_of.word") or ""
    tags = set(_value(row, "senses.tags") or [])
    arg1 = _value(row, "head_templates.args.1") or ""
    if any(
        str(form).startswith("-(e)")
        for form in _value(row, "forms.form") or []
    ):
        yield MALFORMED_CONJUGATION_REASON, ("forms.form",)
    if args2 in _TRUNCATED_ARGS2 or "<" in args2:
        yield MALFORMED_HEAD_ARG_REASON, ("head_templates.args.2",)
    if args2.endswith(" form") and not lemma:
        yield (
            FORM_WITHOUT_LEMMA_REASON,
            ("head_templates.args.2", "senses.form_of.word"),
        )
    if not HEAD_ARG1_TAGS.get(arg1, frozenset()) <= tags:
        yield (
            INCONSISTENT_HEAD_TAGS_REASON,
            ("head_templates.args.1", "senses.tags"),
        )
    if columns := tuple(_incomplete_columns(row, nodes)):
        yield INCOMPLETE_ETYMOLOGY_REASON, columns
    if _inconsistent_degree(_value(row, "word") or "", lemma, tags):
        yield INCONSISTENT_DEGREE_REASON, ("word", "senses.tags")


def kaikki_en_deferral_hit(
    row: Mapping[str, str], nodes: Sequence[EtymologyNode]
) -> tuple[str, tuple[str, ...]]:
    """Return ``(reason, columns)`` if the record must be deferred."""
    return next(_checks(row, nodes), ("", ()))
