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

    from polmorfex.pipeline.etymology_cleanup import (
        EtymologyNode,
        EtymologyNodeMerger,
    )
    from polmorfex.pipeline.form_cleanup import LoadedDictionary

KAIKKI_EN_SOURCE = "kaikki_enwiktionary"
MALFORMED_CONJUGATION_REASON = "malformed_conjugation"
MALFORMED_HEAD_ARG_REASON = "malformed_head_arg"
FORM_WITHOUT_LEMMA_REASON = "form_without_lemma"
INCONSISTENT_HEAD_TAGS_REASON = "inconsistent_head_tags"
INCOMPLETE_ETYMOLOGY_REASON = "incomplete_etymology"
INCONSISTENT_DEGREE_REASON = "inconsistent_degree"
CENSORED_SPELLING_REASON = "censored_spelling"
EMPTY_GLOSS_REASON = "empty_gloss"
CONTRADICTORY_GENDER_REASON = "contradictory_gender"
WRONG_SURNAME_DECLENSION_REASON = "wrong_surname_declension"
ETYMOLOGY_TREE_LINK_REASON = "etymology_tree_link"
COMPARISON_LINK_REASON = "comparison_link"
GLOSSARY_LINK_REASON = "glossary_link"
ETYMOLOGY_TEXT_COLUMN = "etymology_text"
_TREE_HEADING = "Etymology tree"
# A tree ends with ``Polish <word>``, then comes one description line.
_TREE_LINES = 3
# A comparison runs from a marker to the first end of it. A closing
# bracket does not end it, as the next language may follow.
_COMPARISON_RE = re.compile(
    r"\b(?:Compare|compare|Cf\.|cf\.|See also|see also|Cognates?"
    r"|Doublet of|doublet of)(?!\w)"
)
_COMPARISON_END_RE = re.compile(
    r"\.(?=\s|$)|;|ultimately|By surface analysis|borrowed|derived"
    r"|inherited|, from"
)
HEAD_NAME_KEY = "derived_head_name"
HEAD_NAME_COLUMN = "head_templates.name"
HEAD_NAME_EXCEPTIONS_TABLE = "records_head_name_exceptions"
HEAD_NAME_EXCEPTIONS_COLUMNS = ("record_row", HEAD_NAME_COLUMN)
# ``head`` goes with ``args.1`` = ``pl``, the others follow ``pos``.
_HEAD_ARG1, _HEAD_NAME = "pl", "head"
_POS_HEAD_NAMES = {
    "adv": "pl-adv",
    "name": "pl-proper noun",
    "noun": "pl-noun",
    "verb": "pl-verb",
}
FORM_VALUES_KEY = "derived_form_values"
FORM_EXCEPTIONS_TABLE = "records_form_exceptions"
FORM_EXCEPTIONS_COLUMNS = ("record_row",)
# ``(tags, args.1, source tags)`` of a form which repeats another
# value: no ``args.1`` means any, no source tags means the word. The
# tags are sorted and no source is itself derived.
_DERIVED_FORMS: tuple[
    tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...
] = (
    (("nominative", "singular"), (), ()),
    (("plural", "vocative"), (), ("nominative", "plural")),
    (("locative", "singular"), ("f",), ("dative", "singular")),
    (("accusative", "plural"), ("f", "m-in", "n"), ("nominative", "plural")),
    (("accusative", "singular"), ("m-in", "n"), ()),
    (("accusative", "plural"), ("m-pr",), ("genitive", "plural")),
)
_SURNAME_CATEGORY = "Polish surnames"
_SURNAME_ENDING = "nia"
# Endings of a feminine surname declined like a foreign word.
_FOREIGN_ENDINGS = ("nii", "nij")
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
HEAD_ARG_TAGS_KEY = "head_arg_tags"
INFLECTION_TEMPLATE_KEY = "derived_inflection_template"
ETYMOLOGY_TEMPLATES_KEY = "etymology_templates_file"
RECORDS_PART = "records"
INFLECTED_PART = "inflected_forms"
INFLECTION_TEMPLATE_COLUMN = "inflection_templates.name"
INFLECTION_EXCEPTIONS_TABLE = "records_inflection_template_exceptions"
INFLECTION_EXCEPTIONS_COLUMNS = ("record_row", INFLECTION_TEMPLATE_COLUMN)
_INFLECTION_PREFIX = "pl-decl-noun-"
_INFLECTION_TAG = "nominative"
ETYMOLOGY_TEMPLATES_TABLE = "etymology_templates"
ETYMOLOGY_TEMPLATE_COLUMNS = (
    "etymology_templates.name",
    "etymology_templates.args.1",
    "etymology_templates.args.2",
    "etymology_templates.args.3",
)
ETYMOLOGY_LONG_COLUMNS = (
    "record_row",
    "template_index",
    "name",
    "args.1",
    "args.2",
    "args.3",
)
_ETYMON_ARG1 = "pl"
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
    if "*" in (_value(row, "word") or ""):
        yield CENSORED_SPELLING_REASON, ("word",)
    if "no-gloss" in tags:
        yield EMPTY_GLOSS_REASON, ("senses.tags",)
    if {"animate", "inanimate"} <= tags:
        yield CONTRADICTORY_GENDER_REASON, ("senses.tags",)


def kaikki_en_deferral_hit(
    row: Mapping[str, str], nodes: Sequence[EtymologyNode]
) -> tuple[str, tuple[str, ...]]:
    """Return ``(reason, columns)`` if the record must be deferred."""
    return next(_checks(row, nodes), ("", ()))


def wrong_surname_forms(row: Mapping[str, str]) -> dict[int, str]:
    """Return ``{index: reason}`` of the wrong forms of a surname.

    A feminine surname ending in ``nia`` with an archaic form is
    declined like a Polish noun, so ``-nii`` and ``-nij`` are wrong.
    """
    tags = _value(row, "forms.tags") or []
    if not (
        (_value(row, "word") or "").endswith(_SURNAME_ENDING)
        and _SURNAME_CATEGORY in (_value(row, "senses.categories.name") or [])
        and any("archaic" in (item or ()) for item in tags)
    ):
        return {}
    return {
        index: WRONG_SURNAME_DECLENSION_REASON
        for index, form in enumerate(_value(row, "forms.form") or [])
        if str(form).endswith(_FOREIGN_ENDINGS)
    }


def _description(word: str, text: str) -> str:
    """Return ``text`` without its etymology tree."""
    if not text.startswith(_TREE_HEADING):
        return text
    lines = text.split("\n")
    if (
        len(lines) < _TREE_LINES
        or lines[0] != _TREE_HEADING
        or lines[-2] != f"Polish {word}"
    ):
        msg = f"Unexpected etymology tree of {word!r}"
        raise ValueError(msg)
    return lines[-1]


def _only_compared(display: str, text: str) -> bool:
    """Return whether ``text`` names ``display`` only to compare."""
    spans: list[tuple[int, int]] = []
    for marker in _COMPARISON_RE.finditer(text):
        end = _COMPARISON_END_RE.search(text, marker.end())
        spans.append((marker.start(), end.start() if end else len(text)))
    return all(
        any(
            start <= found.start() and found.start() + len(display) <= end
            for start, end in spans
        )
        for found in re.finditer(f"(?={re.escape(display)})", text)
    )


def link_reasons(
    row: Mapping[str, str],
    displays: Sequence[str],
    glossary: frozenset[tuple[str, str]],
) -> list[str]:
    """Return why each link is not an origin of the word, or ``""``.

    ``glossary`` holds the ``(word, display)`` pairs of links to
    linguistic terms.
    """
    if not displays:
        return []
    word = str(_value(row, "word"))
    text = str(_value(row, ETYMOLOGY_TEXT_COLUMN) or "")
    description = _description(word, text)
    reasons: list[str] = []
    for display in displays:
        if display not in description:
            if description == text:
                msg = f"Link {display!r} of {word!r} is not in its etymology"
                raise ValueError(msg)
            reasons.append(ETYMOLOGY_TREE_LINK_REASON)
        elif _only_compared(display, description):
            reasons.append(COMPARISON_LINK_REASON)
        elif (word, display) in glossary:
            reasons.append(GLOSSARY_LINK_REASON)
        else:
            reasons.append("")
    return reasons


def head_name_summary() -> dict[str, Any]:
    """Return the rule restoring ``head_templates.name``."""
    return {
        "column": HEAD_NAME_COLUMN,
        "arg_column": "head_templates.args.1",
        "pos_column": "pos",
        "arg_1": _HEAD_ARG1,
        "arg_1_name": _HEAD_NAME,
        "pos_names": dict(_POS_HEAD_NAMES),
    }


def predict_head_name(row: Mapping[str, str], rule: Mapping[str, Any]) -> str:
    """Return the template name cell implied by ``args.1`` and pos."""
    if _value(row, rule["arg_column"]) == rule["arg_1"]:
        name = rule["arg_1_name"]
    else:
        name = rule["pos_names"].get(_value(row, rule["pos_column"]), "")
    return json_text(name) if name else ""


def form_values_summary() -> dict[str, Any]:
    """Return the rules restoring the left out ``forms.form``."""
    return {
        "column": "forms.form",
        "tags_column": "forms.tags",
        "arg_column": "head_templates.args.1",
        "word_column": "word",
        "rules": [
            {
                "tags": list(tags),
                "args_1": list(args),
                "source_tags": list(source),
            }
            for tags, args, source in _DERIVED_FORMS
        ],
    }


def _form_rules(
    row: Mapping[str, str], rule: Mapping[str, Any]
) -> list[tuple[list[str], Mapping[str, Any] | None]]:
    """Return ``(sorted tags, rule of the form or None)`` per form."""
    arg1 = _value(row, rule["arg_column"]) or ""
    rules = [
        item
        for item in rule["rules"]
        if not item["args_1"] or arg1 in item["args_1"]
    ]
    return [
        (tags, next((r for r in rules if r["tags"] == tags), None))
        for tags in (
            sorted(item or ())
            for item in _value(row, rule["tags_column"]) or []
        )
    ]


def fill_form_values(
    row: Mapping[str, str], stored: Sequence[Any], rule: Mapping[str, Any]
) -> list[Any]:
    """Return all forms of ``row``, given the ``stored`` ones."""
    found = _form_rules(row, rule)
    kept = iter(stored)
    forms = [None if item else next(kept) for _, item in found]
    word = _value(row, rule["word_column"])
    for index, (_, item) in enumerate(found):
        if item is None:
            continue
        source = item["source_tags"]
        forms[index] = (
            next(
                (forms[i] for i, (t, _) in enumerate(found) if t == source),
                None,
            )
            if source
            else word
        )
    return forms


def omit_form_values(
    row: Mapping[str, str], rule: Mapping[str, Any]
) -> str | None:
    """Return ``forms.form`` without what the rules restore.

    ``None`` if they would not restore every form of the record.
    """
    cell = row.get(rule["column"], "")
    forms = _value(row, rule["column"])
    if not forms:
        return cell
    stored = [
        form
        for form, (_, item) in zip(forms, _form_rules(row, rule), strict=True)
        if item is None
    ]
    if fill_form_values(row, stored, rule) != forms:
        return None
    return json_text(stored)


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


def strip_head_arg_tags(row: Mapping[str, str]) -> str:
    """Return ``senses.tags`` without what ``args.1`` implies.

    The cell is returned whole if adding the tags back and sorting
    would not rebuild it.
    """
    cell = row.get("senses.tags", "")
    implied = HEAD_ARG1_TAGS.get(_value(row, "head_templates.args.1") or "")
    if not implied or not cell:
        return cell
    tags = json.loads(cell)
    kept = [tag for tag in tags if tag not in implied]
    return json_text(kept) if sorted([*kept, *implied]) == tags else cell


def predict_inflection_template(
    row: Mapping[str, str],
    prefix: str = _INFLECTION_PREFIX,
    tag: str = _INFLECTION_TAG,
) -> str:
    """Return the template cell implied by the forms and ``args.1``."""
    if not any(
        tag in (tags or ()) and _ALTERNATIVE_TAG not in tags
        for tags in _value(row, "forms.tags") or []
    ):
        return ""
    arg1 = _value(row, "head_templates.args.1") or ""
    return json_text(f"{prefix}{arg1}")


def inflection_template_summary() -> dict[str, Any]:
    """Return the rule restoring ``inflection_templates.name``."""
    return {
        "column": INFLECTION_TEMPLATE_COLUMN,
        "prefix": _INFLECTION_PREFIX,
        "form_tag": _INFLECTION_TAG,
        "excluded_form_tag": _ALTERNATIVE_TAG,
    }


def long_etymology_cells(
    row: Mapping[str, str], etymon_name: str
) -> list[tuple[str, ...]]:
    """Return ``(index, name, args.1, args.2, args.3)`` of templates.

    The first template is left out if ``etymology_nodes`` holds all of
    it: ``etymon_name`` is its node's template. An ``args`` cell is
    ``""`` for an empty column and ``null`` for a missing item.
    """
    names = _value(row, ETYMOLOGY_TEMPLATE_COLUMNS[0]) or []
    args = [_value(row, column) for column in ETYMOLOGY_TEMPLATE_COLUMNS[1:]]
    out: list[tuple[str, ...]] = []
    for index, name in enumerate(names):
        items = [None if column is None else column[index] for column in args]
        if (
            index == 0
            and name == etymon_name
            and items == [_ETYMON_ARG1, None, None]
        ):
            continue
        out.append(
            (
                str(index),
                json_text(name),
                *(
                    "" if column is None else json_text(column[index])
                    for column in args
                ),
            )
        )
    return out


def etymology_templates_summary() -> dict[str, Any]:
    """Return the rule restoring templates held by the node table."""
    return {
        "restored_columns": list(ETYMOLOGY_TEMPLATE_COLUMNS),
        "omitted_index": 0,
        "omitted_names": sorted(ETYMON_TEMPLATES),
        "omitted_args_1": _ETYMON_ARG1,
    }


def _rows_by_position(
    table_path: Path, summary: Mapping[str, Any], meta: Mapping[str, Any]
) -> Iterator[tuple[int, list[str]]]:
    """Yield ``(row, other cells)`` of a row-keyed sidecar TSV."""
    path = resolve_dictionary_path(
        table_path, str(summary["path"]), str(meta["path"])
    )
    columns = list(meta["columns"])
    for batch in read_tsv_batches_arrow(path, columns):
        for key, *cells in zip(
            *(str_column(batch, column) for column in columns), strict=True
        ):
            yield int(key), cells


class KaikkiEnFormRestorer:
    """Restore the columns which Stage 00b derives or stores long."""

    def __init__(
        self,
        table_path: Path,
        summary: Mapping[str, Any],
        dictionaries: Mapping[str, LoadedDictionary],
        nodes: EtymologyNodeMerger,
    ) -> None:
        """Load the sidecar tables named by the table summary."""
        self._paradigm = summary.get(PARADIGM_KEY)
        schemas = dictionaries.get("senses.tags")
        self._tag_schemas = schemas.lookup if schemas else {}
        self._nodes = nodes
        self._head_tags = summary.get(HEAD_ARG_TAGS_KEY)
        self._inflection = summary.get(INFLECTION_TEMPLATE_KEY)
        self._etymology = summary.get(ETYMOLOGY_TEMPLATES_KEY)
        self._alternatives: dict[int, list[tuple[Any, Any]]] = {}
        self._inflection_exceptions: dict[int, str] = {}
        self._head_name = summary.get(HEAD_NAME_KEY)
        self._form_values = summary.get(FORM_VALUES_KEY)
        self._head_names: dict[int, str] = {}
        self._whole_forms: set[int] = set()
        self._templates: dict[int, dict[int, list[str]]] = {}
        meta = summary.get(ALTERNATIVES_KEY)
        self._forms = self._paradigm is not None or meta is not None
        if meta is not None:
            for row, (form, tags) in _rows_by_position(
                table_path, summary, meta
            ):
                self._alternatives.setdefault(row, []).append(
                    (json.loads(form), json.loads(tags))
                )
        if exc := (self._inflection or {}).get("exceptions_file"):
            for row, (cell,) in _rows_by_position(table_path, summary, exc):
                self._inflection_exceptions[row] = cell
        if exc := (self._head_name or {}).get("exceptions_file"):
            for row, (cell,) in _rows_by_position(table_path, summary, exc):
                self._head_names[row] = cell
        if exc := (self._form_values or {}).get("exceptions_file"):
            self._whole_forms.update(
                row for row, _ in _rows_by_position(table_path, summary, exc)
            )
        if (moved := self._etymology) and moved.get("path"):
            for row, (index, *cells) in _rows_by_position(
                table_path, summary, moved
            ):
                self._templates.setdefault(row, {})[int(index)] = cells
        # Whether this table has columns to restore.
        self.active = (
            self._forms or self.decodes or self._etymology is not None
        )

    @property
    def decodes(self) -> bool:
        """Return whether ``restore_decoded`` has anything to do."""
        return any(
            rule is not None
            for rule in (
                self._head_tags,
                self._inflection,
                self._head_name,
                self._form_values,
            )
        )

    def restore_into(self, position: int, cells: dict[str, str]) -> None:
        """Rebuild the columns held by other tables, before decoding."""
        if self._etymology is not None:
            self._restore_templates(position, cells)
        if self._forms:
            self._restore_forms(position, cells)

    def restore_decoded(self, position: int, cells: dict[str, str]) -> None:
        """Rebuild what follows from the dictionary-decoded cells."""
        if rule := self._head_name:
            cells[rule["column"]] = self._head_names.get(
                position, predict_head_name(cells, rule)
            )
        if (
            (rule := self._form_values)
            and position not in self._whole_forms
            and _value(cells, rule["tags_column"])
        ):
            stored = _value(cells, rule["column"]) or []
            cells[rule["column"]] = json_text(
                fill_form_values(cells, stored, rule)
            )
        if self._head_tags is not None:
            arg1 = _value(cells, "head_templates.args.1") or ""
            tags = json.loads(cells["senses.tags"])
            if missing := set(self._head_tags.get(arg1, ())) - set(tags):
                cells["senses.tags"] = json_text(sorted([*tags, *missing]))
        if rule := self._inflection:
            cells[rule["column"]] = self._inflection_exceptions.get(
                position,
                predict_inflection_template(
                    cells, rule["prefix"], rule["form_tag"]
                ),
            )

    def _restore_forms(self, position: int, cells: dict[str, str]) -> None:
        """Rebuild ``forms.*`` (and ``pos``) of the 1-based row."""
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
        else:
            # Only records without sourced forms moved to this table.
            cells["forms.source"] = ""
        for form, form_tags in self._alternatives.get(position, ()):
            forms.append(form)
            tags.append(form_tags)
        cells["forms.form"] = json_text(forms) if forms else ""
        cells["forms.tags"] = json_text(tags) if tags else ""

    def _restore_templates(self, position: int, cells: dict[str, str]) -> None:
        """Rebuild ``etymology_templates.*`` of the 1-based row."""
        rows = self._templates.get(position, {})
        etymon = self._nodes.etymon_name(position)
        names: list[Any] = []
        args: list[list[str | None]] = [[], [], []]
        # Deferred templates leave gaps in the indices.
        for index in sorted({*rows, *([0] if etymon else [])}):
            if index in rows:
                name, *values = rows[index]
                names.append(json.loads(name))
            else:
                names.append(etymon)
                values = [json_text(_ETYMON_ARG1), "", ""]
            for items, value in zip(args, values, strict=True):
                items.append(value)
        cells[ETYMOLOGY_TEMPLATE_COLUMNS[0]] = (
            json_text(names) if names else ""
        )
        for column, items in zip(
            ETYMOLOGY_TEMPLATE_COLUMNS[1:], args, strict=True
        ):
            cells[column] = (
                json_text([json.loads(v) if v else None for v in items])
                if any(items)
                else ""
            )
