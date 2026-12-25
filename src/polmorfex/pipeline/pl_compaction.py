"""Reversible compaction of Kaikki PL ``records.tsv`` cells.

A compound form is a fixed word added to the headword or to another
form of the record, so it is stored as a recipe instead of its text.
The recipe of a record is a list as long as its full list of forms:
``None`` for a form kept in ``forms.form``, else ``[before, after,
base]``, where ``base`` is 0 for the headword and ``n`` for the n-th
form of the full list.

The kept forms are then stored as a pattern of endings shared by many
words: ``[cut, endings]``, each form being the headword without its
last ``cut`` characters and one of the ``endings``.
"""

import json
import re
from itertools import takewhile
from typing import cast

from polmorfex.core.io import json_text

FORMS_RECIPE_COLUMN = "forms.recipe"
GLOSS_LABEL_COLUMN = "gloss_label"
PL_SYNTHETIC_COLUMNS: tuple[str, ...] = (
    FORMS_RECIPE_COLUMN,
    GLOSS_LABEL_COLUMN,
)

_DERIVATIONS = "|".join(
    map(
        re.escape,
        (
            "rzecz. odczas. od",
            "rzecz. odprzym. od",
            "aspekt dokonany od",
            "aspekt niedokonany od",
            "forma żeńska od",
            "imię męskie od",
            "imię żeńskie od",
            "zdrobn. od",
            "zgrub. od",
        ),
    )
)
# A bare ``od`` is a label only before a single word.
_GLOSS_LABEL_RE = re.compile(
    rf"(?P<label>(?:{_DERIVATIONS}):?"
    r"|od:?(?= \S+(?: się)?\Z)"
    r"|zob\."
    r"|(?:gw|reg)\.(?: \([^()]*\))?) (?P<rest>.+)",
    re.DOTALL,
)

_REFLEXIVE = " się"
_PREFIXES = tuple(
    f"{word} "
    for word in [
        "bardziej",
        "najbardziej",
        "niech",
        "będę",
        "będziesz",
        "będzie",
        "będziemy",
        "będziecie",
        "będą",
        "byłbym",
        "byłabym",
        "byłobym",
        "byłbyś",
        "byłabyś",
        "byłobyś",
        "byłby",
        "byłaby",
        "byłoby",
        "byliby",
        "byłyby",
        "bylibyśmy",
        "byłybyśmy",
        "bylibyście",
        "byłybyście",
    ]
)
_SUFFIXES = (" był", " była", " było", " byli", " były")

type Recipe = list[tuple[str, str, int] | list[object] | None]


def compose(before: str, base: str, after: str) -> str:
    """Build a compound form, moving ``się`` before the base."""
    if before.endswith(f"{_REFLEXIVE} "):
        base = base.removesuffix(_REFLEXIVE)
    return f"{before}{base}{after}"


def _decompose(
    form: str, bases: dict[str, int]
) -> tuple[str, str, int] | None:
    """Return the recipe of ``form`` from one of ``bases``."""
    for before in _PREFIXES:
        if not form.startswith(before):
            continue
        rest = form.removeprefix(before)
        if rest in bases:
            return before, "", bases[rest]
        reflexive = f"{before}się "
        base = f"{form.removeprefix(reflexive)}{_REFLEXIVE}"
        if form.startswith(reflexive) and base in bases:
            return reflexive, "", bases[base]
    for after in _SUFFIXES:
        base = form.removesuffix(after)
        if base != form and base in bases:
            return "", after, bases[base]
    return None


def encode_forms(headword: str, forms: list[str]) -> tuple[list[str], Recipe]:
    """Split ``forms`` into literal forms and the recipe.

    A base is the headword or a literal form, never another compound.
    The recipe is empty if no form is a compound.
    """
    bases = {headword: 0}
    recipe: Recipe = [None] * len(forms)
    # A compound is longer than its base, so bases are known first.
    for index in sorted(range(len(forms)), key=lambda i: len(forms[i])):
        if found := _decompose(forms[index], bases):
            recipe[index] = found
        else:
            bases.setdefault(forms[index], index + 1)
    literal = [f for f, item in zip(forms, recipe, strict=True) if not item]
    return literal, recipe if len(literal) < len(forms) else []


def decode_forms(
    headword: str, literal: list[str], recipe: Recipe
) -> list[str]:
    """Rebuild the full list of forms."""
    stored = iter(literal)
    full = [next(stored) if item is None else "" for item in recipe]
    for index, item in enumerate(recipe):
        if item is None:
            continue
        before, after, base = item
        number = cast("int", base)
        full[index] = compose(
            str(before),
            full[number - 1] if number else headword,
            str(after),
        )
    return full


def encode_endings(headword: str, forms: list[str]) -> list[object]:
    """Return the pattern of ``forms`` as endings of the headword."""
    columns = zip(headword, *forms, strict=False)
    stem = len(list(takewhile(lambda chars: len(set(chars)) == 1, columns)))
    return [len(headword) - stem, [form[stem:] for form in forms]]


def decode_endings(headword: str, pattern: list[object]) -> list[str]:
    """Rebuild the forms of a pattern of endings."""
    cut, endings = cast("tuple[int, list[str]]", pattern)
    stem = headword[: len(headword) - cut]
    return [stem + ending for ending in endings]


def split_gloss_label(gloss: str) -> tuple[str, str]:
    """Split a gloss into its opening label and the rest."""
    if found := _GLOSS_LABEL_RE.fullmatch(gloss):
        return found["label"], found["rest"]
    return "", gloss


def _compact_gloss(row: dict[str, str]) -> None:
    """Move the opening label of the gloss to its own column."""
    row[GLOSS_LABEL_COLUMN] = ""
    cell = row.get("senses.glosses", "")
    gloss = json.loads(cell) if cell else None
    if not isinstance(gloss, str):
        return
    label, rest = split_gloss_label(gloss)
    if label:
        row["senses.glosses"] = json_text(rest)
        row[GLOSS_LABEL_COLUMN] = json_text(label)


def compact_pl_cells(row: dict[str, str]) -> None:
    """Shorten the gloss and the compound forms of ``row``."""
    _compact_gloss(row)
    row[FORMS_RECIPE_COLUMN] = ""
    if not (cell := row.get("forms.form", "")):
        return
    headword = str(json.loads(row.get("word", "") or '""'))
    literal, recipe = encode_forms(headword, json.loads(cell))
    if recipe:
        row[FORMS_RECIPE_COLUMN] = json_text(recipe)
    row["forms.form"] = json_text(encode_endings(headword, literal))


def restore_pl_cells(cells: dict[str, str]) -> None:
    """Rebuild the cells that ``compact_pl_cells`` shortened."""
    if label := cells.get(GLOSS_LABEL_COLUMN, ""):
        rest = json.loads(cells["senses.glosses"])
        cells["senses.glosses"] = json_text(f"{json.loads(label)} {rest}")
    # Only the Kaikki PL rows have the recipe column.
    if FORMS_RECIPE_COLUMN not in cells or not cells.get("forms.form", ""):
        return
    headword = str(json.loads(cells.get("word", "") or '""'))
    forms = json.loads(cells["forms.form"])
    # A list of forms starts with text, a pattern with a number.
    if forms and isinstance(forms[0], int):
        forms = decode_endings(headword, forms)
    if recipe := cells.get(FORMS_RECIPE_COLUMN, ""):
        forms = decode_forms(headword, forms, json.loads(recipe))
    cells["forms.form"] = json_text(forms)
