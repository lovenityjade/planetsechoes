"""Offline adapter for the reference writer. No HTTP client or remote paths."""
from engine.patch import replay
from .build import _build_plan


def apply_patch(data, discs, output, *, race_config=None, progress=lambda stage, ratio: None):
    """Consume bytes and three local tracks. Never replace an existing directory."""
    plan, settings = replay(data, race_config=race_config)
    return _build_plan(discs, output, plan, settings, progress)
