"""Constants of the Observatory UW reader."""

from polmorfex.core.constants import (
    OBSERVATORIUM_SEE_ALSO_LABEL,
    OBSERVATORIUM_VARIANT_LABEL,
)

UW_ORIGINS = {
    "angielskie": "en",
    "francuskie": "fr",
    "japońskie": "ja",
    "niemieckie": "de",
    "włoskie": "it",
    "rosyjskie": "ru",
    "łacińskie": "la",
}


UW_LINKS = {
    OBSERVATORIUM_SEE_ALSO_LABEL: "see_also",
    OBSERVATORIUM_VARIANT_LABEL: "variant",
}

__all__ = [
    "UW_LINKS",
    "UW_ORIGINS",
]
