"""Stage 00b extraction of inflection-table headers from ``forms.*``.

In Kaikki EN, nearly every inflection table begins with two redundant
technical entries (``no-table-tags`` with ``["table-tags"]`` and the
template name matching ``inflection_templates.name`` with
``["inflection-template"]``). This package strips all table-header items
(``table-tags``, ``inflection-template``, ``class``) from active
``forms.{form,source,tags}``, records standard headers once in
``SUMMARY.yaml`` metadata, writes non-standard headers to
``form_table_headers.tsv``, and streams them back in Stage 00c.

Re-exports the public API of the :mod:`polmorfex.pipeline.form_headers`
package.
"""

from polmorfex.pipeline.form_headers.constants import (
    DEFAULT_CONJUGATION_SOURCE,
    DEFAULT_CONJUGATION_TEMPLATE,
    DEFAULT_HEADER_SOURCE,
    DEFAULT_TABLE_TAG,
    FORM_HEADER_COLUMNS,
    FORM_HEADER_JSON_COLUMNS,
    FORM_HEADER_RULES,
    FORM_HEADERS_KEY,
    NO_HEADERS_SENTINEL,
    VERB_ASPECT_TABLE_TAGS,
)
from polmorfex.pipeline.form_headers.form_header_merger import (
    FormHeaderMerger,
)
from polmorfex.pipeline.form_headers.form_header_row import FormHeaderRow
from polmorfex.pipeline.form_headers.form_header_rule import FormHeaderRule
from polmorfex.pipeline.form_headers.functions import (
    conjugation_headers,
    decode_template_name,
    default_headers,
    default_rule_summary,
    extract_form_headers,
    form_header_rule_for,
)

__all__ = [
    "DEFAULT_CONJUGATION_SOURCE",
    "DEFAULT_CONJUGATION_TEMPLATE",
    "DEFAULT_HEADER_SOURCE",
    "DEFAULT_TABLE_TAG",
    "FORM_HEADERS_KEY",
    "FORM_HEADER_COLUMNS",
    "FORM_HEADER_JSON_COLUMNS",
    "FORM_HEADER_RULES",
    "NO_HEADERS_SENTINEL",
    "VERB_ASPECT_TABLE_TAGS",
    "FormHeaderMerger",
    "FormHeaderRow",
    "FormHeaderRule",
    "conjugation_headers",
    "decode_template_name",
    "default_headers",
    "default_rule_summary",
    "extract_form_headers",
    "form_header_rule_for",
]
