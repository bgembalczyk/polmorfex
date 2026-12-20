"""The Stage 00b table of CCPL: a row for each token of a sentence.

A Stage 00a record of CCPL is a sentence, or a document without
sentences, as a tree. Stage 00b spreads the tags directly under it over
columns: ``ns`` (the tokens followed by no space) and ``chunk``, and
for the tokens (the ``tok`` tags) the columns of their content, below.
``token_rows`` gives every token a row, without the number of the
sentence or the token: the rows of a sentence follow one another, and
the row that is not a token has no analyses (``lex.base``). A document
that is not well-formed XML keeps its ``parse_error`` and ``raw_xml``.
The document, layer, path, tag and ``id`` of the record are not kept.

A token holds one ``orth`` (the form), one or more ``lex`` (an analysis
with its ``base`` and ``ctag``, always marked ``disamb="1"``) and any
number of ``ann`` (a ``chan`` of proper names, maybe the ``head``, and
a number as ``text``), in this order. The columns are ``orth``,
``lex.base`` and ``lex.ctag``, the last two lists with one element for
each ``lex``. The ``ann`` elements and the ``lex`` directly under the
sentence are accepted but not kept, as nothing reads them. The
whitespace between elements is not kept, and nothing else is accepted.

The tokens that make up one past or conditional form of a verb are
merged into one token before the rows are made: ``kupiła`` + ``m``
(``praet`` + ``aglt``), ``chciał`` + ``by`` (``praet`` + ``qub``) and
``chciał`` + ``by`` + ``m``. The merged token has the joined ``orth``,
the lemma of the verb, an SGJP tag ``praet:number:gender:person:aspect``
(or ``cond:...``; the person is ``ter`` without an agglutinant) and the
``ns`` of its last segment. Its ``segments`` hold the original tokens
(``orth``, ``lex.base``, ``lex.ctag``, ``ns``); other tokens have
``[]``. A group is merged only if each token but the last is followed
by no space, each token has one analysis, and the verb and the
agglutinant agree in number; otherwise every token stays as it was.
"""

import json
from typing import Any, NamedTuple

from polmorfex.pipeline.token_rows import TokenRows

SENTENCE_COLUMNS = (
    "orth",
    "lex.base",
    "lex.ctag",
    "segments",
    "ns",
    "chunk",
    "parse_error",
    "raw_xml",
    "dataset",
)
COLUMNS = SENTENCE_COLUMNS
JSON_COLUMNS = tuple(name for name in COLUMNS if name != "dataset")
# What a token says, and the tokens it was merged from.
CONTENT_COLUMNS = ("orth", "lex.base", "lex.ctag")
SEGMENTS = "segments"
# The columns of the content of a token: one element for each token.
TOKEN_COLUMNS = (*CONTENT_COLUMNS, SEGMENTS)
# Each token has a row: its content, and whether a space follows it.
TOKEN_ROWS = TokenRows(
    TOKEN_COLUMNS, positions=("ns",), shared=("dataset",), numbered=False
)
# The tags whose elements are listed in a column of their own.
LISTED = ("tok", "lex", "chunk")
NS = "ns"
ERROR_KEYS = frozenset({"parse_error", "raw_xml"})
RECORD_KEYS = frozenset({"tag", "attributes", "text", "tail", "children"})
CHILD_KEYS = frozenset({"tag", "tail"})
TOKEN_KEYS = frozenset({"tag", "text", "tail", "children"})
DISAMBIGUATED = {"disamb": "1"}
# The agglutinants of the verb "być": the form, its number and person.
AGLUTINANTS = {
    "m": ("sg", "pri"),
    "em": ("sg", "pri"),
    "ś": ("sg", "sec"),
    "eś": ("sg", "sec"),
    "śmy": ("pl", "pri"),
    "ście": ("pl", "sec"),
}
NUMBERS = frozenset({"sg", "pl"})
PAST_FIELDS = (4, 5)
AGLT_FIELDS = 3  # aglt:number:person, then aspect and "wok"
PAST_MARKS = frozenset({"agl", "nagl"})
CONDITIONAL_PERSON = "ter"


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def check(*, valid: bool, record: dict[str, Any]) -> None:
    """Refuse a record whose content the columns would not keep."""
    if not valid:
        msg = f"CCPL record has content outside the columns: {record}"
        raise ValueError(msg)


def blank(value: object) -> bool:
    """Tell whether ``value`` is missing or only white space."""
    return value is None or (isinstance(value, str) and not value.strip())


def text_of(element: dict[str, Any], keys: frozenset[str]) -> str | None:
    """Return the text of an ``element`` with only the ``keys``."""
    check(
        valid=element.keys() <= keys and blank(element.get("tail")),
        record=element,
    )
    text = element.get("text")
    check(valid=text is None or isinstance(text, str), record=element)
    return text


def split_token(token: dict[str, Any]) -> dict[str, Any]:
    """Return the content of a CCPL ``token`` as its columns."""
    check(
        valid=token.keys() <= TOKEN_KEYS
        and token.get("tag") == "tok"
        and blank(token.get("text"))
        and blank(token.get("tail")),
        record=token,
    )
    elements = token.get("children") or []
    tags = [element.get("tag") for element in elements]
    rest = tags[1:]
    check(
        valid=tags[:1] == ["orth"]
        and all(tag in {"lex", "ann"} for tag in rest)
        and rest == sorted(rest, key=("lex", "ann").index),
        record=token,
    )
    columns: dict[str, Any] = {
        "orth": text_of(elements[0], frozenset({"tag", "text", "tail"})),
        "lex.base": [],
        "lex.ctag": [],
        SEGMENTS: [],
    }
    for element in elements[1:]:
        if element["tag"] == "lex":
            check(
                valid=element.keys()
                <= {"tag", "attributes", "children", "tail"}
                and element.get("attributes") == DISAMBIGUATED
                and blank(element.get("tail"))
                and [c.get("tag") for c in element.get("children", [])]
                == ["base", "ctag"],
                record=element,
            )
            base, ctag = element["children"]
            keys = frozenset({"tag", "text"})
            columns["lex.base"].append(text_of(base, keys))
            columns["lex.ctag"].append(text_of(ctag, keys))
        else:
            attributes = element.get("attributes", {})
            check(
                valid=isinstance(attributes.get("chan"), str)
                and attributes.keys() <= {"chan", "head"},
                record=element,
            )
            text_of(element, frozenset({"tag", "attributes", "text", "tail"}))
    return columns


def build_token(cells: dict[str, str]) -> dict[str, Any]:
    """Return the token that the cells of a row of tokens hold."""
    value = {name: json.loads(cells[name]) for name in TOKEN_COLUMNS}
    orth: dict[str, Any] = {"tag": "orth"}
    if value["orth"] is not None:
        orth["text"] = value["orth"]
    children = [orth]
    for base, ctag in zip(value["lex.base"], value["lex.ctag"], strict=True):
        children.append(
            {
                "tag": "lex",
                "attributes": dict(DISAMBIGUATED),
                "children": [
                    {"tag": "base", "text": base},
                    {"tag": "ctag", "text": ctag},
                ],
            }
        )
    token: dict[str, Any] = {"tag": "tok", "children": children}
    if value[SEGMENTS]:
        token[SEGMENTS] = value[SEGMENTS]
    return token


class Analysis(NamedTuple):
    """The one analysis of a token: its form, lemma and tag."""

    orth: str
    base: str
    ctag: str


class Past(NamedTuple):
    """The grammar of a past form of a verb, and its lemma."""

    number: str
    gender: str
    aspect: str
    base: str


def analysis_of(token: dict[str, Any]) -> Analysis | None:
    """Return the only analysis of ``token``, or ``None``.

    Repeated analyses that are the same count as one.
    """
    pairs = set(zip(token["lex.base"], token["lex.ctag"], strict=True))
    orth = token["orth"]
    if len(pairs) != 1 or not isinstance(orth, str):
        return None
    base, ctag = next(iter(pairs))
    if not isinstance(base, str) or not isinstance(ctag, str):
        return None
    return Analysis(orth, base, ctag)


def past_of(token: dict[str, Any]) -> Past | None:
    """Return the grammar of ``token`` if it is a ``praet`` form."""
    found = analysis_of(token)
    if found is None:
        return None
    fields = found.ctag.split(":")
    if (
        fields[0] != "praet"
        or len(fields) not in PAST_FIELDS
        or (len(fields) == PAST_FIELDS[1] and fields[4] not in PAST_MARKS)
        or fields[1] not in NUMBERS
        or not all(fields[1:4])
    ):
        return None
    return Past(fields[1], fields[2], fields[3], found.base)


def is_particle(token: dict[str, Any]) -> bool:
    """Tell whether ``token`` is the particle ``by`` (``qub``)."""
    found = analysis_of(token)
    return found is not None and found[1:] == ("by", "qub")


def is_agglutinant(token: dict[str, Any]) -> bool:
    """Tell whether any analysis of ``token`` is an ``aglt``."""
    return any(
        ctag == "aglt" or str(ctag).startswith("aglt:")
        for ctag in token["lex.ctag"]
    )


def person_of(token: dict[str, Any], number: str) -> str | None:
    """Return the person of an agglutinant that agrees with ``number``.

    The form, the lemma ``być`` and the tag must agree with each other.
    """
    found = analysis_of(token)
    if found is None or found.base != "być":
        return None
    fields = found.ctag.split(":")
    expected = AGLUTINANTS.get(found.orth.casefold())
    if fields[0] != "aglt" or len(fields) < AGLT_FIELDS:
        return None
    if expected != (fields[1], fields[2]) or fields[1] != number:
        return None
    return fields[2]


def segment_of(token: dict[str, Any], *, attached: bool) -> dict[str, Any]:
    """Return the content and the ``ns`` of a token for ``segments``."""
    return {
        **{name: token[name] for name in CONTENT_COLUMNS},
        NS: attached,
    }


def merged_token(
    group: list[dict[str, Any]],
    past: Past,
    person: str,
    *,
    conditional: bool,
    attached: list[bool],
) -> dict[str, Any]:
    """Return the token that the tokens of ``group`` make together."""
    kind = "cond" if conditional else "praet"
    ctag = f"{kind}:{past.number}:{past.gender}:{person}:{past.aspect}"
    return {
        "orth": "".join(token["orth"] for token in group),
        "lex.base": [past.base],
        "lex.ctag": [ctag],
        SEGMENTS: [
            segment_of(token, attached=flag)
            for token, flag in zip(group, attached, strict=True)
        ],
    }


def merge_at(
    tokens: list[dict[str, Any]], follows: set[int], start: int
) -> tuple[int, dict[str, Any]] | None:
    """Merge the verb form that starts at ``start``, if there is one.

    Return the number of tokens in it and the merged token. The
    longest form comes first: the verb, ``by`` and an agglutinant.
    ``None`` means that the tokens must stay as they are, including a
    ``by`` that an agglutinant follows without a space, but does not
    agree with the verb.
    """
    past = past_of(tokens[start])
    if past is None or start not in follows or start + 2 > len(tokens):
        return None
    group = tokens[start : start + 2]
    conditional = is_particle(group[1])
    if conditional and (
        start + 1 in follows
        and start + 2 < len(tokens)
        and is_agglutinant(tokens[start + 2])
    ):
        group = tokens[start : start + 3]
        person_found = person_of(group[2], past.number)
    elif conditional:
        person_found = CONDITIONAL_PERSON
    else:
        person_found = person_of(group[1], past.number)
    if person_found is None:
        return None
    attached = [start + offset in follows for offset in range(len(group))]
    return len(group), merged_token(
        group, past, person_found, conditional=conditional, attached=attached
    )


def merge_verbs(
    tokens: list[dict[str, Any]], follows: list[int]
) -> tuple[list[dict[str, Any]], list[int]]:
    """Merge the tokens of past and conditional forms of verbs.

    ``follows`` has the numbers of the tokens that are followed by an
    ``ns``; it is returned for the merged tokens. The ``ns`` inside a
    merged token is dropped, as ``segments`` keeps it.
    """
    after = set(follows)
    merged: list[dict[str, Any]] = []
    renumbered: dict[int, int] = {-1: -1}
    inside: set[int] = set()
    start = 0
    while start < len(tokens):
        found = merge_at(tokens, after, start)
        size, token = found or (1, tokens[start])
        for old in range(start, start + size):
            renumbered[old] = len(merged)
        inside.update(range(start, start + size - 1))
        merged.append(token)
        start += size
    return merged, [
        renumbered[number] for number in follows if number not in inside
    ]


def split_record(cells: dict[str, str]) -> dict[str, str]:
    """Spread the record of one Stage 00a CCPL row over the columns.

    ``ns`` lists, for each ``ns`` element, the number (from 0) of the
    token it follows, or -1 if it comes first.
    """
    record = json.loads(cells["record"])
    row = dict.fromkeys(SENTENCE_COLUMNS, "")
    row["dataset"] = cells["dataset"]
    if record.keys() >= ERROR_KEYS:
        check(valid=record.keys() == ERROR_KEYS, record=record)
        row["parse_error"] = json_text(record["parse_error"])
        row["raw_xml"] = json_text(record["raw_xml"])
        return row
    check(
        valid=record.keys() <= RECORD_KEYS
        and set(record.get("attributes", {})) <= {"id"}
        and not (record.get("text") or "").strip()
        and not (record.get("tail") or "").strip(),
        record=record,
    )
    found: dict[str, list[Any]] = {tag: [] for tag in LISTED}
    follows: list[int] = []
    for child in record.get("children", []):
        tag = child["tag"]
        if tag == NS:
            check(
                valid=child.keys() <= CHILD_KEYS
                and not (child.get("tail") or "").strip(),
                record=child,
            )
            follows.append(len(found["tok"]) - 1)
        else:
            check(valid=tag in found, record=child)
            found[tag].append(child)
    tokens, follows = merge_verbs(
        [split_token(node) for node in found["tok"]], follows
    )
    for name in TOKEN_COLUMNS:
        if tokens:
            row[name] = json_text([token[name] for token in tokens])
    if found["chunk"]:
        row["chunk"] = json_text(found["chunk"])
    row[NS] = json_text(follows) if follows else ""
    return row
