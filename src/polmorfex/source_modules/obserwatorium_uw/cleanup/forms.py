"""Defect checks and extraction of attested forms."""

import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.source_modules.obserwatorium_uw.cleanup.html_cells import (
        _Cell,
    )


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _DOUBLE_QUOTES,
    _EDGE,
    _EXTRA_WORDS,
    _FRAGMENT_SHARE,
    _OPENERS,
    _WORD,
    FORM_FRAGMENT_REASON,
    MALFORMED_FORM_REASON,
    PHRASE_NOT_FORM_REASON,
    UNRELATED_FORM_REASON,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import _plain


def _unclosed(form: str, closer: str) -> bool:
    """Tell whether ``form`` opened what ``closer`` closes."""
    openers = _OPENERS.get(closer, "")
    if openers == closer:
        return form.count(closer) % 2 == 1
    opened = sum(map(form.count, openers))
    closed = sum(form.count(c) for c, o in _OPENERS.items() if o == openers)
    return opened > closed


def _form(text: str) -> str:
    """Strip the edges of a form, but not what closes its inside."""
    if not (form := text.strip(_EDGE)):
        return ""
    for char in text[text.index(form) + len(form) :]:
        if _unclosed(form, char):
            form += char
    return form


def _length(text: str) -> int:
    """Count the letters and digits."""
    return sum(map(str.isalnum, text))


def _bare(text: str) -> str:
    """Return the letters and digits without case and diacritics."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(filter(str.isalnum, decomposed))


def _shares_no_letters(form: str, headword: str) -> bool:
    """Tell a form with another start and no trigram of the word."""
    form, headword = _bare(form), _bare(headword)
    return form[:2] != headword[:2] and not any(
        headword[i : i + 3] in form for i in range(len(headword) - 2)
    )


def _unbalanced(form: str) -> bool:
    """Tell a lone quote or bracket, or a doubled comma."""
    return (
        ",," in form
        or len(_DOUBLE_QUOTES.findall(form)) % 2 == 1
        or any(
            form.count(o) != form.count(c)
            for o, c in ("()", "[]", "{}", "\u00ab\u00bb")
        )
    )


def form_defect(form: str, headword: str) -> str:
    """Return why ``form`` is no form of ``headword``, or nothing."""
    words, own = len(_WORD.findall(form)), len(_WORD.findall(headword))
    checks = (
        (
            FORM_FRAGMENT_REASON,
            1 < own > words
            and _length(form) < _FRAGMENT_SHARE * _length(headword),
        ),
        (
            UNRELATED_FORM_REASON,
            own == 1
            and _length(headword) > len("ab")
            and _shares_no_letters(form, headword),
        ),
        (PHRASE_NOT_FORM_REASON, words - own >= _EXTRA_WORDS),
        (MALFORMED_FORM_REASON, _unbalanced(form)),
    )
    return next((reason for reason, hit in checks if hit), "")


def _forms(cell: _Cell, start: int, end: int) -> Iterator[str]:
    """Yield the distinct bold forms between ``start`` and ``end``."""
    found = (
        _form(_plain(cell.text[first:last]))
        for first, last in cell.bold
        if start <= first < end
    )
    yield from dict.fromkeys(filter(None, found))
