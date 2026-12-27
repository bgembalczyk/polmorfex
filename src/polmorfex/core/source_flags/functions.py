"""Functions over the source registry."""

from polmorfex.core.source_flags.constants import (
    PUBLIC_LICENSES,
    SPECS_BY_ID,
)


def public_licenses(source_id: str) -> frozenset[str]:
    """Licenses accepted for ``source_id``.

    ``PUBLIC_LICENSES`` plus the spec's ``extra_licenses``; a source
    without a spec has only ``PUBLIC_LICENSES``.
    """
    spec = SPECS_BY_ID.get(source_id)
    if spec is None:
        return PUBLIC_LICENSES
    return PUBLIC_LICENSES | spec.extra_licenses
