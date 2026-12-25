"""All dungeons of one game: where their entrances are, how dangerous they are, what the party did in them."""
from __future__ import annotations

from .delve import Delve, party_level
from .gen import BOSS_EVERY, CATACOMBS, entrance_of, entrance_site_at, has_dungeon, nearest_entrance, zone_level
from .themes import THEMES


class DungeonBook:
    """Keeps a ``Delve`` per site, so slain monsters and open chests stay that way.

        book = DungeonBook(world, frontier, clock)
        site = book.at(gx, gy)                 # after a step: is there an entrance here?
        if site:
            book.sign(site, party)["text"]     # "Catacombs of ..., an insect hive: 3 floors, recommended from level 2. ..."
            delve, notes = book.enter(site, party)
        ...                                    # until delve.over is "left" or "defeat"

    The surface level is the level of the cell the entrance lies in (``frontier``), so the catacombs of
    the start town begin one level above the start cell. In a world with danger zones every other
    dungeon has the level of its zone, wherever in the tile it lies. It is fixed when the dungeon is first entered.
    """

    def __init__(self, world, frontier=None, clock=None):
        self.world = world
        self.frontier = frontier
        self.clock = clock
        self.levels: dict[int, int] = {}
        self.delves: dict[int, Delve] = {}

    def at(self, gx: int, gy: int, reach: int = 2):
        """The site whose entrance lies within ``reach`` voxel columns, or None."""
        return entrance_site_at(self.world, gx, gy, reach)

    def nearest(self, gx: int, gy: int):
        """(site, distance in voxel columns) of the nearest entrance."""
        return nearest_entrance(self.world, gx, gy)

    def entrance(self, site) -> tuple[int, int]:
        return entrance_of(self.world, site)

    def surface_level(self, site) -> int:
        if site.id in self.levels:
            return self.levels[site.id]
        if self.frontier is None:
            return zone_level(self.world, site)
        if self.world.config.danger_zones:
            home = site.ruined is None and site.rank in CATACOMBS and self.frontier.home is not None and self.frontier.tile(self.frontier.home) == (site.x, site.y)
            return max(1, round(self.world.config.start_level)) if home else zone_level(self.world, site)
        # look only: writing a cell record here would mark land as calculated that nobody has seen
        cell = self.frontier.cell_of(*self.entrance(site))
        rec = self.frontier.records.get(cell)
        if rec is not None:
            return max(1, round(rec.danger))
        level = self.frontier.level_for(cell)
        return max(1, round(level if level else self.frontier.wild_level(cell)))

    def dungeon(self, site):
        if not has_dungeon(site):
            raise ValueError(f"{site.name} has no dungeon")
        return self.world.dungeon(site.id, self.surface_level(site))

    def sign(self, site, party=None) -> dict:
        """What stands at the entrance: name, floors, recommended level, and a line of text for the player.
        ``ready`` is False when the party (average level of the living) is below the recommendation."""
        d = self.dungeon(site)
        level = party_level(party)
        delve = self.delves.get(site.id)
        if delve is not None and party is not None:
            delve.party = party
        beaten = delve.beaten if delve is not None else 0
        done = beaten == d.depth
        need = d.recommended(min(beaten + 1, d.depth))
        theme = THEMES[d.theme]
        text = f"{d.name}, {theme.name}: "
        if done:
            text += f"all {d.depth} floors are beaten. A portal leads to the last hall."
        elif beaten:
            text += f"a portal leads to floor {beaten + 1} of {d.depth}, recommended from level {d.recommended_text(beaten + 1)}."
        else:
            text += f"{d.depth} floors, recommended from level {d.recommended_text(1)}. {theme.omen}"
        return {"name": d.name, "theme": d.theme, "theme_name": theme.name, "omen": theme.omen, "floors": d.depth, "recommended_level": need, "party_level": level,
                "beaten": beaten, "done": done, "ready": done or level is None or level >= need, "visited": delve is not None,
                "bosses_slain": beaten // BOSS_EVERY,
                "levels": [d.recommended(f.depth) for f in d.floors],
                "text": text}

    def enter(self, site, party) -> tuple:
        """Go down. Returns (delve, notes); a dungeon visited before is as the party left it."""
        delve = self.delves.get(site.id)
        if delve is None:
            self.levels[site.id] = self.surface_level(site)
            delve = self.delves[site.id] = Delve(self.dungeon(site), party, clock=self.clock)
        delve.party = party
        return delve, delve.enter()

    def to_dict(self) -> dict:
        return {"levels": {str(k): v for k, v in self.levels.items()},
                "delves": {str(k): d.to_dict() for k, d in self.delves.items()}}

    def load(self, data: dict, party) -> None:
        self.levels = {int(k): v for k, v in data.get("levels", {}).items()}
        self.delves = {int(k): Delve(self.dungeon(self.world.sites[int(k)]), party, clock=self.clock).load(d)
                       for k, d in data.get("delves", {}).items()}
