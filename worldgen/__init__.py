"""Procedural fantasy world generator (logic only, no rendering)."""
from .config import WorldConfig
from .model import World
from .pipeline import generate_world

__all__ = ["WorldConfig", "World", "generate_world"]
