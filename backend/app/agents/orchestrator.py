"""Orchestrator re-exports pipeline entry for agent naming consistency."""

from app.pipeline import run_pipeline

__all__ = ["run_pipeline"]
