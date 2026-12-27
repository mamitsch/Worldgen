"""Save games: one file per party, compressed JSON.

Stored is only what play has changed: the party, the clock, the creatures, the calculated cells, the shops,
the waystones, the dungeons and the quests. The land itself comes from the seed again, so a save fits the world it was made in
and is refused for any other.

A party has one save, written at waystones. Leaving the game anywhere else writes a second one beside it, the
**pause**: it holds the exact place and is gone once a save of this party is loaded, so it cannot undo a defeat.
"""
from __future__ import annotations

import gzip
import json
import os
import zlib
from dataclasses import asdict, fields
from pathlib import Path

import numpy as np

from worldgen import World, WorldConfig, rpg
from worldgen.play import light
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


def _world_name(cfg: WorldConfig) -> str:
    return f"{cfg.width}x{cfg.height}-seed{cfg.seed}"


def path_for(game: Game) -> Path:
    """Every party has its own file, so no new game can overwrite an older one."""
    return folder() / f"{_world_name(game.cfg)}-{game.game_id[:12]}.json.gz"


def pause_path(game: Game) -> Path:
    """Where the state goes that a player leaves the game in."""
    path = path_for(game)
    return path.with_name(path.name.replace(".json.gz", "-pause.json.gz"))


def settings() -> dict:
    """How the player wants the window to look. Nothing of a game, so it is not part of a save."""
    try:
        found = json.loads((folder() / "window.json").read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def keep_setting(name: str, value) -> None:
    try:
        folder().mkdir(parents=True, exist_ok=True)
        (folder() / "window.json").write_text(json.dumps(settings() | {name: value}), encoding="utf-8")
    except OSError:
        pass                                              # a full disk only means that the choice is not remembered


def files(cfg: WorldConfig | None = None) -> list[Path]:
    """The saves of a world, or of all worlds, newest first."""
    name = _world_name(cfg) if cfg is not None else ""
    found = [p for p in folder().glob("*.json.gz") if not cfg or p.name[:len(name) + 1] in (name + "-", name + ".")] \
        if folder().is_dir() else []
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def newest() -> Path | None:
    """The save written last, over all worlds."""
    return next(iter(files()), None)


def listing(world: World, limit: int = 6) -> list[dict]:
    """The saves that can be played in this world, newest first: path, where and when, and who."""
    out = []
    for path in files(world.config):
        try:
            data = read(path)
            if config_of(data) == world.config and fingerprint(world) != data["fingerprint"]:
                continue
            party = [_unpack(m["name"]) for m in data["party"]]
            level = max(_unpack(m["level"]) for m in data["party"])
        except (SaveError, KeyError, TypeError, ValueError):       # broken, or from another version: nothing to offer
            continue
        out.append({"path": path, "label": data["label"], "party": party, "level": level,
                    "paused": bool(data.get("paused"))})
        if len(out) == limit:
            break
    return out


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
    return {k: _pack(v) for k, v in vars(ch).items() if k not in ("uid", "rules", "new_levels")}


def _revive_character(d: dict):
    d = {k: _unpack(v) for k, v in d.items()}
    ch = rpg.SpiritBeast(d["name"], d["blood"], d["sex"]) if d["race"] == rpg.SPIRIT_BEAST else rpg.Character(d["name"], d["race"], d["cls_key"], d["sex"])
    if "blood" not in d:                    # from before the bloodlines: the character stays as it was
        ch.old_people, ch.blood, ch.blood_stage, ch.techniques = True, None, 0, {}
    vars(ch).update(d)
    ch.adopt_families()
    return ch


def fingerprint(world: World) -> int:
    """Tells whether the generator still makes the same land and the same places from this seed.

    Strongholds are left out: they came later and stand behind all other sites, so older saves still fit."""
    places = ";".join(f"{s.id},{s.kind},{s.x},{s.y},{s.name}" for s in world.sites if s.kind != "stronghold")
    return zlib.crc32(places.encode(), zlib.crc32(np.ascontiguousarray(world.fields["elevation"]).tobytes()))


# --------------------------------------------------------------- save ----
def to_dict(game: Game) -> dict:
    if game.over:
        raise SaveError("The party has fallen. There is nothing left to save.")
    if not game.settled:
        raise SaveError("The game cannot be saved during a fight, on a journey or before the party sets out.")
    return {"version": VERSION, "config": asdict(game.cfg), "fingerprint": fingerprint(game.world),
            "label": f"{game.clock.label()}, {game.place_name()}",
            "party": [_character(m) for m in game.rpg.members],
            "pouch": [_character(m) for m in game.rpg.pouch], "waiting": [_character(m) for m in game.rpg.waiting],
            "made": game.rpg.made, "lit": game.rpg.lit, "lamp": game.rpg.lamp, "fuel": game.rpg.fuel,
            "game": {k: getattr(game, k) for k in _PLAIN}, "gathered": sorted(game.gathered), "mined": sorted(game.mined),
            "services": game.book.to_dict(), "sim": game.sim.state(), "frontier": game.frontier.to_dict(),
            "stones": game.stones.to_dict(), "keeps": game.keeps.to_dict(), "guards": game.guards.to_dict(),
            "reputation": game.reputation.to_dict(),
            "dungeons": game.dungeons.to_dict(),
            "quests": game.quests.to_dict(), "piles": game.piles.to_dict(),
            "delve": game._delve_site.id if game.delve is not None else None}


def save(game: Game, path: Path | None = None, paused: bool = False) -> Path:
    """Write the save of this party. Where the player may do so is for ``Game.can_save`` to say."""
    path = Path(path) if path is not None else path_for(game)
    data = to_dict(game)
    if paused:
        data["paused"] = True
    text = json.dumps(data, separators=(",", ":"), default=lambda v: v.item())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")          # a crash while writing leaves the last save whole
        with gzip.open(part, "wt", encoding="utf-8", compresslevel=3) as f:
            f.write(text)
        part.replace(path)
    except OSError as err:
        raise SaveError(f"Saving failed: {err.strerror or err}.") from err
    if not data.get("paused"):
        game.has_save = True
    return path


def pause(game: Game) -> Path:
    """Keep the exact place of a party whose player leaves. On a journey it leaves the road first."""
    if game.journey is not None and game.can_pause:
        game.halt()
    return save(game, pause_path(game), paused=True)


def resumed(game: Game) -> None:
    """A save of this party goes on: its pause, used now or passed over, is spent."""
    try:
        pause_path(game).unlink(missing_ok=True)
    except OSError as err:
        raise SaveError(f"The paused game cannot be put away: {err.strerror or err}.") from err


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
    data = {"config": {"danger_zones": False, "eastern": False, "retired_peoples": True, "courts": False, "halves": False, **data["config"]}}        # saves from before these say nothing of them
    return WorldConfig(**{k: tuple(v) if isinstance(v, list) else v for k, v in data["config"].items() if k in known})


def restore(data: dict, world: World) -> Game:
    """The game as it was saved, in the world made again from the same seed."""
    if fingerprint(world) != data["fingerprint"]:
        raise SaveError("The saved game belongs to another world, or the world generator has changed since.")
    party = rpg.Party([_revive_character(d) for d in data["party"]])
    if data.get("lamp"):
        party.lamp, party.fuel = data["lamp"], data["fuel"]
    else:                                                 # a save from before light was counted: its first torches are a gift
        light.outfit(party)
    party.lit = data.get("lit", True)
    party.pouch, party.waiting = ([_revive_character(d) for d in data.get(k, ())] for k in ("pouch", "waiting"))     # older saves have none
    party.made = {k: list(v) for k, v in data.get("made", {}).items()}
    g = Game(world, party=party, place=False)
    here = data["frontier"]["here"]
    e = world.config.embark_size
    # only the party's own cell is worked out now; the others wake as they come into sight
    g.sim = g.frontier.sim = LifeSim.restore(world, data["sim"], awake={(here[0] * e, here[1] * e, e, e)})
    g.book.load(data["services"])                            # sets the clock, too, without anyone living through it
    g.frontier.load(dict(data["frontier"], awake=[here]))
    if "stones" in data:
        g.stones.load(data["stones"])
    else:                                                    # from before the waystones: city portals, by site
        found = [(g.stones.of(int(k)), v) for k, v in data["portals"]["attuned"].items()]
        g.stones.load({"touched": {stone.id: when or 0 for stone, when in found if stone is not None}})
    g.dungeons.load(data["dungeons"], party)
    if "quests" in data:                                     # older saves have none
        g.quests.load(data["quests"])
    g.piles.load(data.get("piles", []))                      # older saves have none
    g.keeps.load(data.get("keeps", {}))                      # nothing in saves from before the strongholds
    g.guards.load(data.get("guards", {}))
    g.reputation.load(data.get("reputation", {}))            # older saves have none
    for k in _PLAIN:
        setattr(g, k, data["game"][k])
    g.gathered = {tuple(p) for p in data["gathered"]}
    g.mined = {tuple(p) for p in data.get("mined", ())}
    if data["delve"] is not None:
        g._delve_site = world.sites[data["delve"]]
        g.delve = g.dungeons.delves[data["delve"]]
    g._by_cell = None
    g.revision += 1
    g.has_save = not data.get("paused") or path_for(g).is_file()
    g.refresh()
    return g


def load(path: Path, world: World) -> Game:
    return restore(read(path), world)
