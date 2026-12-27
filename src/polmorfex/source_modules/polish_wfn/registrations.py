"""Registrations of the ``polish_wfn`` source."""

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.raw_sources.hooks import ZIP_EXPORTERS
from polmorfex.source_modules.polish_wfn.raw_export import export_wfn_archive

SPECS_BY_ID.register(
    "polish_wfn",
    SourceSpec.of("polish_wfn"),
)

SAMPLE_FIELDS.register(
    "polish_wfn",
    ("word",),
)

LIFTS.register(
    "polish_wfn",
    Lift(frozenset({"field_3", "field_4"})),
)


ZIP_EXPORTERS.register("polish_wfn", export_wfn_archive)
