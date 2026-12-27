"""Stage 00b compaction of the UniSegments word table.

``UniSegmentsCompaction.compact`` keeps only what cannot be derived
and ``UniSegmentsCompaction.restore`` rebuilds the lifted cells.
A row which does not survive the round trip is deferred, so the
rules need to fit the data, not Polish in general.
"""

import json
from typing import TYPE_CHECKING, ClassVar

from polmorfex.core.io import escape, json_text, unescape

from .constants import (
    COMPACT_COLUMNS,
    FEATURE_PREFIX,
    INCONSISTENT_ANIMACY_REASON,
    KEPT_COLUMNS,
    MORPH_SEPARATOR,
    OWN_COLUMNS,
    SEGMENTATION_MISMATCH_REASON,
    SPAN_COLUMN,
    STORED_FEATURES,
    UD_FEATURES,
    UNRESTORABLE_FEATURES_REASON,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from polmorfex.pipeline.types import Hit

# Character indices of one morph inside the unescaped segmentation.
type Span = list[int]


class UniSegmentsCompaction:
    """Compact and restore rows of the UniSegments word table."""

    columns: ClassVar[tuple[str, ...]] = COMPACT_COLUMNS

    @staticmethod
    def compact(row: Mapping[str, str]) -> dict[str, str]:
        """Return the table cells of one unwrapped lifted row."""
        feats = {
            name: str(value)
            for name in UD_FEATURES
            if (cell := row.get(f"{FEATURE_PREFIX}{name}", ""))
            and (value := json.loads(cell)) is not None
        }
        derived = UniSegmentsCompaction._verb_features(
            unescape(row["form"]), feats
        )
        other = "|".join(
            f"{name}={value}"
            for name, value in feats.items()
            if name not in STORED_FEATURES and derived.get(name) != value
        )
        gender = ".".join(
            feats[name] for name in ("Gender", "Animacy") if name in feats
        )
        return {
            **{column: row[column] for column in KEPT_COLUMNS},
            "gender": escape(gender),
            **{
                column: escape(feats.get(name, ""))
                for column, name in OWN_COLUMNS.items()
            },
            "other_feats": escape(other),
        }

    @staticmethod
    def restore(
        cells: Mapping[str, str], restored_columns: Sequence[str]
    ) -> dict[str, str]:
        """Return the ``restored_columns`` cells of one table row."""
        feats = {
            name: value
            for column, name in OWN_COLUMNS.items()
            if (value := unescape(cells[column]))
        }
        gender, _, animacy = unescape(cells["gender"]).partition(".")
        if gender:
            feats["Gender"] = gender
        if animacy:
            feats["Animacy"] = animacy
        feats |= UniSegmentsCompaction._verb_features(
            unescape(cells["form"]), feats
        )
        if other := unescape(cells["other_feats"]):
            feats |= dict(pair.split("=", 1) for pair in other.split("|"))
        out: dict[str, str] = {}
        for column in restored_columns:
            if column.startswith(FEATURE_PREFIX):
                name = column.removeprefix(FEATURE_PREFIX)
                out[column] = json_text(feats.get(name))
            elif column == SPAN_COLUMN:
                out[column] = json_text(
                    UniSegmentsCompaction._spans(
                        unescape(cells["segmentation"])
                    )
                )
            else:
                out[column] = cells[column]
        return out

    @staticmethod
    def deferral(row: Mapping[str, str], columns: Sequence[str]) -> Hit:
        """Return ``(reason, columns)`` if ``row`` fails compaction."""
        gender = row.get(f"{FEATURE_PREFIX}Gender", "")
        animacy = row.get(f"{FEATURE_PREFIX}Animacy", "")
        if (gender == '"Masc"') != (animacy not in {"", "null"}):
            return INCONSISTENT_ANIMACY_REASON, (
                f"{FEATURE_PREFIX}Animacy",
                f"{FEATURE_PREFIX}Gender",
            )
        form = unescape(row["form"])
        if (
            "".join(unescape(row["segmentation"]).split(MORPH_SEPARATOR))
            != form
        ):
            return SEGMENTATION_MISMATCH_REASON, ("segmentation",)
        restored = UniSegmentsCompaction.restore(
            UniSegmentsCompaction.compact(row), columns
        )
        bad = tuple(
            column for column in columns if restored[column] != row[column]
        )
        if not bad:
            return "", ()
        if bad == (SPAN_COLUMN,):
            return SEGMENTATION_MISMATCH_REASON, bad
        return UNRESTORABLE_FEATURES_REASON, bad

    @staticmethod
    def _verb_features(
        form: str, feats: Mapping[str, str]
    ) -> Mapping[str, str]:
        """Return the features implied by the stored ones."""
        aspect = feats.get("Aspect")
        if aspect is None:
            return {}
        finite = {"Voice": "Act", "VerbForm": "Fin", "Mood": "Ind"}
        if "Person" in feats and aspect == "Imp":
            return finite | {"Tense": "Pres"}
        if "Person" in feats and aspect == "Perf":
            return finite | {"Tense": "Fut"}
        if "Gender" in feats:
            return finite | {"Tense": "Past"}
        if form.endswith("ąc"):
            return {"Voice": "Act", "VerbForm": "Conv", "Tense": "Pres"}
        return {"Voice": "Act", "VerbForm": "Inf"}

    @staticmethod
    def _spans(segmentation: str) -> list[Span]:
        """Return consecutive character indices of the morphs."""
        spans: list[Span] = []
        start = 0
        for morph in segmentation.split(MORPH_SEPARATOR):
            spans.append(list(range(start, start + len(morph))))
            start += len(morph)
        return spans
