"""Canonical pipeline stage names, re-exported for the runner."""

from polmorfex.pipeline.constants import STAGES

# STAGES is the single source of truth for stage names and their order;
# the runner package re-exports it for convenience.
__all__ = ["STAGES"]
