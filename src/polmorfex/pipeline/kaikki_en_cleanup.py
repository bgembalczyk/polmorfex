"""Stage 00b cleanup of ``kaikki_enwiktionary`` records.

Nothing is repaired: a record matching a deferral condition goes
unchanged to ``deferred/kaikki_enwiktionary/records.tsv``. Columns
dropped from the other records are restored by
``KaikkiEnFormRestorer``.
"""

import json
import re
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.etymology_cleanup import ETYMON_TEMPLATES
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

    from polmorfex.pipeline.etymology_cleanup import EtymologyNode
    from polmorfex.pipeline.form_cleanup import LoadedDictionary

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
PARADIGM_MISMATCH_REASON = "paradigm_mismatch"
PARADIGM_KEY = "paradigm_forms"
ALTERNATIVES_KEY = "form_alternatives_file"
PARADIGM_PART = "declinable_forms"
PARADIGM_COLUMNS = ("pos", "forms.form", "forms.tags")
FORM_COLUMNS = ("forms.form", "forms.tags")
ALTERNATIVES_TABLE = "alternatives"
ALTERNATIVE_COLUMNS = ("form", "tags")
_ALTERNATIVE_TAG = "alternative"
_STEM_SUFFIX = "y"
_DEGREE_TAGS = frozenset({"comparative", "superlative"})
# ``(tags, ending)`` of the leading forms of a paradigm row, in order.
_PARADIGM = (
    ("genitive masculine singular", "ego"),
    ("feminine genitive singular", "ej"),
    ("genitive neuter singular", "ego"),
    ("genitive plural virile", "ych"),
    ("dative masculine singular", "emu"),
    ("dative feminine singular", "ej"),
    ("dative neuter singular", "emu"),
    ("dative plural virile", "ym"),
    ("accusative animate masculine singular", "ego"),
    ("accusative inanimate masculine singular", "y"),
    ("accusative feminine singular", "ą"),
    ("accusative neuter singular", "e"),
    ("accusative plural virile", "ych"),
    ("instrumental masculine singular", "ym"),
    ("feminine instrumental singular", "ą"),
    ("instrumental neuter singular", "ym"),
    ("instrumental plural virile", "ymi"),
    ("locative masculine singular", "ym"),
    ("feminine locative singular", "ej"),
    ("locative neuter singular", "ym"),
    ("locative plural virile", "ych"),
)
_PARADIGM_ENDINGS = tuple(ending for _, ending in _PARADIGM)
_PARADIGM_TAGS = tuple(tags.split() for tags, _ in _PARADIGM)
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


def _paradigm_pos(tags: Sequence[str]) -> str:
    """Return the part of speech of an adjectival form record."""
    return "adj" if _DEGREE_TAGS & set(tags) else "verb"


def _paradigm_forms(word: str) -> list[str]:
    """Inflect ``word`` with the hard adjectival endings."""
    stem = word.removesuffix(_STEM_SUFFIX)
    return [stem + ending for ending in _PARADIGM_ENDINGS]


def paradigm_mismatch(row: Mapping[str, str]) -> tuple[str, ...]:
    """Return the columns which could not be restored after a drop.

    ``row`` has its deferred forms and table headers already removed.
    """
    word = _value(row, "word") or ""
    forms = _value(row, "forms.form") or []
    tags = _value(row, "forms.tags") or []
    size = len(_PARADIGM_ENDINGS)
    bad: list[str] = []
    if not word.endswith(_STEM_SUFFIX) or forms[:size] != _paradigm_forms(
        word
    ):
        bad.append("forms.form")
    if (
        len(tags) != len(forms)
        or tags[:size] != list(_PARADIGM_TAGS)
        or any(_ALTERNATIVE_TAG not in extra for extra in tags[size:])
    ):
        bad.append("forms.tags")
    if _value(row, "pos") != _paradigm_pos(_value(row, "senses.tags") or []):
        bad.append("pos")
    return tuple(bad)


def alternative_cells(
    row: Mapping[str, str], part: str
) -> list[tuple[str, str]]:
    """Return ``(form, tags)`` cells of the forms stored long."""
    start = len(_PARADIGM_ENDINGS) if part == PARADIGM_PART else 0
    forms = (_value(row, "forms.form") or [])[start:]
    tags = (_value(row, "forms.tags") or [])[start:]
    return [
        (json_text(form), json_text(form_tags))
        for form, form_tags in zip(forms, tags, strict=True)
    ]


def paradigm_summary() -> dict[str, Any]:
    """Return the rule restoring the dropped paradigm columns."""
    return {
        "columns": list(PARADIGM_COLUMNS),
        "stem_suffix": _STEM_SUFFIX,
        "endings": list(_PARADIGM_ENDINGS),
        "tags": [list(tags) for tags in _PARADIGM_TAGS],
        "degree_tags": sorted(_DEGREE_TAGS),
        "degree_pos": "adj",
        "default_pos": "verb",
    }


class KaikkiEnFormRestorer:
    """Restore paradigm columns and long-format alternative forms."""

    def __init__(
        self,
        table_path: Path,
        summary: Mapping[str, Any],
        dictionaries: Mapping[str, LoadedDictionary],
    ) -> None:
        """Load the alternatives and keep the ``senses.tags`` ids."""
        self._paradigm = summary.get(PARADIGM_KEY)
        schemas = dictionaries.get("senses.tags")
        self._tag_schemas = schemas.lookup if schemas else {}
        self._alternatives: dict[int, list[tuple[Any, Any]]] = {}
        meta = summary.get(ALTERNATIVES_KEY)
        self._active = self._paradigm is not None or meta is not None
        if meta is None:
            return
        path = resolve_dictionary_path(
            table_path, str(summary["path"]), str(meta["path"])
        )
        key = str(meta["key_column"])
        for batch in read_tsv_batches_arrow(path, list(meta["columns"])):
            for row, form, tags in zip(
                str_column(batch, key),
                str_column(batch, "form"),
                str_column(batch, "tags"),
                strict=True,
            ):
                self._alternatives.setdefault(int(row), []).append(
                    (json.loads(form), json.loads(tags))
                )

    @property
    def active(self) -> bool:
        """Return whether this table has columns to restore."""
        return self._active

    def restore_into(self, position: int, cells: dict[str, str]) -> None:
        """Rebuild ``forms.*`` (and ``pos``) of the 1-based row."""
        if not self._active:
            return
        forms: list[Any] = []
        tags: list[Any] = []
        if rule := self._paradigm:
            stem = str(json.loads(cells["word"])).removesuffix(
                rule["stem_suffix"]
            )
            forms = [stem + ending for ending in rule["endings"]]
            tags = list(rule["tags"])
            sense_cell = cells["senses.tags"]
            sense_tags = json.loads(
                self._tag_schemas.get(sense_cell, sense_cell)
            )
            degree = set(rule["degree_tags"]) & set(sense_tags)
            cells["pos"] = json_text(
                rule["degree_pos" if degree else "default_pos"]
            )
        for form, form_tags in self._alternatives.get(position, ()):
            forms.append(form)
            tags.append(form_tags)
        cells["forms.form"] = json_text(forms) if forms else ""
        cells["forms.tags"] = json_text(tags) if tags else ""
