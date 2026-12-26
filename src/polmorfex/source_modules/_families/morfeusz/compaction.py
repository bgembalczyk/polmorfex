"""Rows and cells that both Morfeusz dictionaries leave out in 00b."""

from polmorfex.pipeline.conditional_defaults import ConditionalDefault
from polmorfex.pipeline.derived_rows import (
    BaseRule,
    DerivedFamily,
    DerivedRow,
)
from polmorfex.readers.base.constants import COMMON_NAME

# Only nouns have a name category; pronouns such as ``kto`` have none.
NAME_CATEGORY = ConditionalDefault(
    column="name_category",
    from_column="tag",
    classes=("subst", "depr"),
    default=COMMON_NAME,
)

# Every negated form is ``nie`` and the affirmative form.
NEGATION = DerivedFamily(
    name="negation",
    derived_pattern=r".+:neg",
    rules=(BaseRule(r"(.+):aff", (DerivedRow(r"\1:neg", prefix="nie"),)),),
    strict=True,
)

# The first group of each pattern is the number and the second the
# gender; the third is the aspect. Base forms that take no personal
# ending are marked ``nagl``, and those that need one ``agl``.
ASPECT = r"(perf|imperf|imperf\.perf)"
STEM = rf"praet:(sg|pl):([^:]+):{ASPECT}(?::nagl)?"
STEM_SG = rf"praet:(sg):([^:]+):{ASPECT}(?::nagl)?"
STEM_PL = rf"praet:(pl):([^:]+):{ASPECT}(?::nagl)?"
AGL_MASC = rf"praet:(sg):(m1\.m2\.m3):{ASPECT}(?::agl)?"
AGL_OTHER = rf"praet:(sg):(f|n):{ASPECT}(?::agl)?"
AGL_PL = rf"praet:(pl):([^:]+):{ASPECT}(?::agl)?"


def past_rule(pattern: str, *endings: tuple[str, str, str]) -> BaseRule:
    """Return the rule for ``(class, person, ending)`` of a stem."""
    return BaseRule(
        pattern,
        tuple(
            DerivedRow(rf"{pos}:\1:\2:{person}:\3", suffix=ending)
            for pos, person, ending in endings
        ),
    )


# The personal past and conditional forms are the base form of the past
# tense and an ending.
PERSONAL_PAST = DerivedFamily(
    name="personal_past",
    derived_pattern=r"(?:praet|cond):[^:]+:[^:]+:(?:pri|sec|ter):.+",
    rules=(
        past_rule(STEM, ("praet", "ter", ""), ("cond", "ter", "by")),
        past_rule(STEM_SG, ("cond", "pri", "bym"), ("cond", "sec", "byś")),
        past_rule(
            STEM_PL, ("cond", "pri", "byśmy"), ("cond", "sec", "byście")
        ),
        past_rule(AGL_MASC, ("praet", "pri", "em"), ("praet", "sec", "eś")),
        past_rule(AGL_OTHER, ("praet", "pri", "m"), ("praet", "sec", "ś")),
        past_rule(AGL_PL, ("praet", "pri", "śmy"), ("praet", "sec", "ście")),
    ),
)
