"""Stage-range aliases accepted by the pipeline runner."""

# Inclusive stage-range aliases for PipelineOptions; the "00" alias
# expands to the full 00a-00c block of early stages.
RANGE_START_ALIASES: dict[str, str] = {"00": "00a"}
RANGE_END_ALIASES: dict[str, str] = {"00": "00c"}

__all__ = ["RANGE_END_ALIASES", "RANGE_START_ALIASES"]
