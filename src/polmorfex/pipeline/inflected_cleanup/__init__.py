"""Stage 00b normalization for Kaikki EN ``inflected_forms.tsv``.

Removes the redundant ``head_templates.{name,args.1,args.2}`` columns
from ``inflected_forms.tsv``:
- ``head_templates.args.2`` is predicted from ``(pos, senses.tags)``
  for >99.4% of rows; exceptions are stored keyed by ``senses.id`` in
  ``inflected_forms_head_args2_exceptions.tsv``.
- ``head_templates.name`` and ``head_templates.args.1`` are
  deterministically derived from ``head_templates.args.2`` and
  ``senses.tags`` (``head`` + ``pl`` when ``args.2`` is non-empty,
  otherwise ``pl-participle`` with participle type mapped from tags).

Re-exports the public API of the
:mod:`polmorfex.pipeline.inflected_cleanup` package.
"""

from polmorfex.pipeline.inflected_cleanup.constants import (
    DERIVED_HEAD_COLUMNS,
    DERIVED_HEAD_RULES,
    DERIVED_HEAD_TEMPLATES_KEY,
    HEAD_ARGS2_EXCEPTION_COLUMNS,
    HEAD_ARGS2_EXCEPTION_TABLE,
    HEAD_ARGS2_OVERRIDES,
    LEMMA_HEAD_ARGS2,
    LEMMA_HEAD_COLUMNS,
    PARTICIPLE_ARG1_MAP,
    POS_HEAD_ARGS2_DEFAULTS,
)
from polmorfex.pipeline.inflected_cleanup.derived_head_rule import (
    DerivedHeadRule,
)
from polmorfex.pipeline.inflected_cleanup.functions import (
    derive_head_name_and_arg1,
    derived_head_rules_for,
    derived_head_summary,
    extract_inflected_head_templates,
    extract_lemma_head_args2,
    predict_head_args2,
    predict_lemma_head_args2,
)
from polmorfex.pipeline.inflected_cleanup.head_template_restorer import (
    HeadTemplateRestorer,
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
    "DerivedHeadRule",
    "HeadTemplateRestorer",
    "derive_head_name_and_arg1",
    "derived_head_rules_for",
    "derived_head_summary",
    "extract_inflected_head_templates",
    "extract_lemma_head_args2",
    "predict_head_args2",
    "predict_lemma_head_args2",
]
