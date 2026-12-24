"""Stage 8 - history of the peoples.

The simulation lives in ``worldgen/history``; this module is the pipeline hook.
It reads the finished geography (biomes, rivers, ley flux, volcanoes, geological
provinces) and writes civilisations, sites, figures, dynasties, religions, trade
routes, wars, artifacts, books and dated events into the world.
"""
from __future__ import annotations

from ..history.sim import run

__all__ = ["run"]
