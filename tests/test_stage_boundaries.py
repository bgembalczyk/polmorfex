"""Tests for the stage DAG of the pipeline."""

import pytest

from polmorfex.pipeline.runner import (
    DEPENDENCIES,
    STAGE_BY_NAME,
    STAGE_DIRS,
    STAGE_SPECS,
    STAGES,
    StageDefinition,
    validate_stage_specs,
)


def test_stage_specs_derive_tables_and_reject_invalid_dag() -> None:
    """``STAGE_SPECS`` is the single source of truth for stage DAG."""
    validate_stage_specs()
    assert len(STAGE_SPECS) == len(STAGES) == len(STAGE_DIRS)
    assert len(DEPENDENCIES) == len(STAGE_SPECS)
    assert STAGE_BY_NAME["00c"].depends_on == ("00b",)
    assert STAGE_BY_NAME["00d"].depends_on == ("00c",)
    for idx, spec in enumerate(STAGE_SPECS):
        assert tuple(STAGES[i] for i in DEPENDENCIES[idx]) == spec.depends_on

    with pytest.raises(ValueError, match="Duplicate stage name"):
        validate_stage_specs(
            (StageDefinition("00a", "a", ()), StageDefinition("00a", "b", ()))
        )
    with pytest.raises(ValueError, match="unknown or later stage"):
        validate_stage_specs(
            (
                StageDefinition("00a", "a", ("00b",)),
                StageDefinition("00b", "b", ()),
            )
        )
