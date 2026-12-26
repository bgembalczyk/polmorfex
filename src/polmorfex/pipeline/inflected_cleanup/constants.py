"""Constants of the derived-head-templates cleanup package."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.inflected_cleanup.derived_head_rule import (
        DerivedHeadRule,
    )

DERIVED_HEAD_TEMPLATES_KEY = "derived_head_templates"
HEAD_ARGS2_EXCEPTION_TABLE = "inflected_forms_head_args2_exceptions"
HEAD_ARGS2_EXCEPTION_COLUMNS: tuple[str, str] = (
    "inflected_row",
    "head_templates.args.2",
)
DERIVED_HEAD_COLUMNS: tuple[str, str, str] = (
    "head_templates.name",
    "head_templates.args.1",
    "head_templates.args.2",
)
PARTICIPLE_ARG1_MAP: dict[str, str] = {
    "active": "act",
    "anterior": "ant-adv",
    "contemporary": "cont-adv",
    "passive": "pass",
}
POS_HEAD_ARGS2_DEFAULTS: dict[str, str] = {
    "adj": "adjective form",
    "adv": "comparative adverb",
    "det": "determiner form",
    "name": "proper noun form",
    "noun": "noun form",
    "num": "numeral form",
    "pron": "pronoun form",
    "suffix": "suffix form",
    "verb": "verb form",
}
# Ordered overrides take precedence over the part-of-speech defaults.
HEAD_ARGS2_OVERRIDES: dict[str, tuple[tuple[tuple[str, ...], str], ...]] = {
    "adj": (
        (("comparative",), "comparative adjective"),
        (("superlative",), "superlative adjective"),
    ),
    "adv": ((("superlative",), "superlative adverb"),),
    "pron": ((("masculine", "personal", "plural"), "pronoun"),),
    "verb": (
        *((("participle", tag), "") for tag in PARTICIPLE_ARG1_MAP),
        (("participle", "adverbial"), "verb form"),
        (("participle",), "participle form"),
    ),
}


# A lemma keeps its name and args.1; args.2 follows from ``pos``.
LEMMA_HEAD_COLUMNS: tuple[str, ...] = ("head_templates.args.2",)
LEMMA_HEAD_ARGS2: dict[str, str] = {
    "intj": "interjection",
    "conj": "conjunction",
    "pron": "pronoun",
    "num": "numeral",
    "det": "determiner",
    **{
        pos: pos
        for pos in (
            "prefix",
            "suffix",
            "particle",
            "prep",
            "phrase",
            "proverb",
        )
    },
}


DERIVED_HEAD_RULES: SourceRegistry[tuple[DerivedHeadRule, ...]] = (
    SourceRegistry(
        "DERIVED_HEAD_RULES",
        {},
    )
)

__all__ = [
    "DERIVED_HEAD_COLUMNS",
    "DERIVED_HEAD_RULES",
    "DERIVED_HEAD_TEMPLATES_KEY",
    "HEAD_ARGS2_EXCEPTION_COLUMNS",
    "HEAD_ARGS2_EXCEPTION_TABLE",
    "HEAD_ARGS2_OVERRIDES",
    "LEMMA_HEAD_ARGS2",
    "LEMMA_HEAD_COLUMNS",
    "PARTICIPLE_ARG1_MAP",
    "POS_HEAD_ARGS2_DEFAULTS",
]
