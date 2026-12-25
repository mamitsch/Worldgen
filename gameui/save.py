"""Save games: one file per world, compressed JSON.

Stored is only what play has changed: the party, the clock, the creatures, the calculated cells, the shops,
the portals and the dungeons. The land itself comes from the seed again, so a save fits the world it was made in
and is refused for any other.
"""
from __future__ import annotations

import gzip
import json
import os
import uuid
import zlib
from dataclasses import asdict, fields
from pathlib import Path

import numpy as np

from worldgen import World, WorldConfig, rpg
from worldgen.rpg.actor import Condition
from worldgen.rpg.items import Item
from worldgen.sim import LifeSim

from .game import Game

VERSION = 1
_PLAIN = ("x", "y", "forage", "log", "active", "encounters", "grace", "inside", "game_id")


class SaveError(Exception):
    """A save that cannot be written or read; the text is for the player."""


# ------------------------------------------------------------- places ----
def folder() -> Path:
    return Path(os.environ.get("WORLDGEN_SAVES") or Path.home() / ".worldgen" / "saves")


def path_for(cfg: WorldConfig) -> Path:
    return folder() / f"{cfg.width}x{cfg.height}-seed{cfg.seed}.json.gz"


def newest() -> Path | None:
    """The save written last, over all worlds."""
    found = [p for p in folder().glob("*.json.gz") if not p.name.endswith("-old.json.gz")] if folder().is_dir() else []
    return max(found, key=lambda p: p.stat().st_mtime, default=None)


# ------------------------------------------------------------- values ----
def _pack(v):
    """Any value a character holds, as JSON. Unknown types raise, so nothing is lost silently."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, Item):
        return {"$item": v.key}
    if isinstance(v, Condition):
        return {"$condition": [v.turns, v.strength]}
    if isinstance(v, (set, frozenset)):
        return {"$frozenset" if isinstance(v, frozenset) else "$set": sorted((_pack(x) for x in v), key=str)}
    if isinstance(v, tuple):
        return {"$tuple": [_pack(x) for x in v]}
    if isinstance(v, list):
        return [_pack(x) for x in v]
    if isinstance(v, dict):
        return {"$dict": [[_pack(k), _pack(x)] for k, x in v.items()]}
    raise SaveError(f"cannot save a {type(v).__name__}")


def _unpack(v):
    if isinstance(v, list):
        return [_unpack(x) for x in v]
    if not isinstance(v, dict):
        return v
    (tag, x), = v.items()
    if tag == "$item":
        return rpg.ITEM_BY_KEY[x]
    if tag == "$condition":
        return Condition(*x)
    if tag == "$dict":
        return {_unpack(k): _unpack(y) for k, y in x}
    return {"$set": set, "$frozenset": frozenset, "$tuple": tuple}[tag](_unpack(y) for y in x)


def _character(ch) -> dict:
    return {k: _pack(v) for k, v in vars(ch).items() if k not in ("uid", "rules")}


def _revive_character(d: dict):
    d = {k: _unpack(v) for k, v in d.items()}
    ch = rpg.Character(d["name"], d["race"], d["cls_key"], d["sex"])
    vars(ch).update(d)
    ch.adopt_families()
    return ch


def fingerprint(world: World) -> int:
    """Tells whether the generator still makes the same land and the same places from this seed."""
    places = ";".join(f"{s.id},{s.kind},{s.x},{s.y},{s.name}" for s in world.sites)
    return zlib.crc32(places.encode(), zlib.crc32(np.ascontiguousarray(world.fields["elevation"]).tobytes()))


# --------------------------------------------------------------- save ----
def to_dict(game: Game) -> dict:
    if not game.can_save:
        raise SaveError("The game cannot be saved during a fight, on a journey or before the party sets out.")
    return {"version": VERSION, "config": asdict(game.cfg), "fingerprint": fingerprint(game.world),
            "label": f"{game.clock.label()}, {game.place_name()}",
            "party": [_character(m) for m in game.rpg.members],
            "game": {k: getattr(game, k) for k in _PLAIN}, "gathered": sorted(game.gathered),
            "services": game.book.to_dict(), "sim": game.sim.state(), "frontier": game.frontier.to_dict(),
            "portals": game.portals.to_dict(), "dungeons": game.dungeons.to_dict(),
            "delve": game._delve_site.id if game.delve is not None else None}


def save(game: Game, path: Path | None = None) -> Path:
    """Write the save of this world. The save of another party in the same world is kept beside it as "-old"."""
    path = Path(path) if path is not None else path_for(game.cfg)
    data = json.dumps(to_dict(game), separators=(",", ":"), default=lambda v: v.item())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and not game.owns_save:
            try:
                other = read(path)["game"].get("game_id") != game.game_id
            except SaveError:
                other = True
            if other:
                path.replace(path.with_name(path.name.replace(".json.gz", "-old.json.gz")))
        part = path.with_name(path.name + ".part")          # a crash while writing leaves the last save whole
        with gzip.open(part, "wt", encoding="utf-8", compresslevel=3) as f:
            f.write(data)
        part.replace(path)
    except OSError as err:
        raise SaveError(f"Saving failed: {err.strerror or err}.") from err
    game.owns_save = True
    return path


# --------------------------------------------------------------- load ----
def read(path: Path) -> dict:
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, EOFError, ValueError, zlib.error) as err:
        raise SaveError(f"The saved game cannot be read: {err}.") from err
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise SaveError("The saved game was made by another version of the game.")
    return data


def config_of(data: dict) -> WorldConfig:
    known = {f.name for f in fields(WorldConfig)}
    data = {"config": {"danger_zones": False, **data["config"]}}        # saves from before the zones say nothing of them
    return WorldConfig(**{k: tuple(v) if isinstance(v, list) else v for k, v in data["config"].items() if k in known})


def restore(data: dict, world: World) -> Game:
    """The game as it was saved, in the world made again from the same seed."""
    if fingerprint(world) != data["fingerprint"]:
        raise SaveError("The saved game belongs to another world, or the world generator has changed since.")
    party = rpg.Party([_revive_character(d) for d in data["party"]])
    g = Game(world, party=party, place=False)
    here = data["frontier"]["here"]
    e = world.config.embark_size
    # only the party's own cell is worked out now; the others wake as they come into sight
    g.sim = g.frontier.sim = LifeSim.restore(world, data["sim"], awake={(here[0] * e, here[1] * e, e, e)})
    g.book.load(data["services"])                            # sets the clock, too, without anyone living through it
    g.frontier.load(dict(data["frontier"], awake=[here]))
    g.portals.load(data["portals"])
    g.dungeons.load(data["dungeons"], party)
    for k in _PLAIN:
        setattr(g, k, data["game"][k])
    g.gathered = {tuple(p) for p in data["gathered"]}
    if data["delve"] is not None:
        g._delve_site = world.sites[data["delve"]]
        g.delve = g.dungeons.delves[data["delve"]]
    g._by_cell = None
    g.revision += 1
    g.owns_save = True
    g.refresh()
    return g


def load(path: Path, world: World) -> Game:
    return restore(read(path), world)
