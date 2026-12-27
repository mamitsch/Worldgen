"""History simulation: peoples, rulers, faiths, trade, wars, works and ruins.

Three ideas carry the design.

* Dwarf Fortress legends: the world is played forward year by year and
  everything that happens is kept as linked objects (figures, sites, wars,
  artifacts, books) rather than as text.
* Epitaph (Max Kreminski): every civilisation carries a table of yearly event
  odds. Discoveries and events move those odds, so events have implicit
  prerequisites. An arcane calamity is impossible until a people taps the ley
  lines, which is what keeps young realms from dying of one in their first years.
* Caves of Qud (Grinblat and Bucklew): what happens is decided first and the
  reason is found afterwards in the state of the realm. A war gets its cause
  from a stolen artifact, a rival faith or a shared border if one exists.

All randomness comes from one generator seeded with (seed, "history") and the
loops run in a fixed order, so a seed always yields the same history.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass, field

from ..core import py_rng, wrap_delta
from ..data import materials as M
from ..data.cultures import CULTURE_BY_RACE, HEREDITARY
from ..data.races import RACES, RACE_BY_KEY, REALM_FOUNDERS, RETIRED
from ..data.relations import HATED, between, relations_at_first
from ..language import NATURE, QUALITY, SPHERES
from ..model import Civilization, HistoricalEvent, Site, World
from ..stages.biomes import Biome, CATEGORY
from .records import Artifact, Book, Deity, Dynasty, Figure, Religion, TradeRoute, War

_UNINHABITABLE = {"ocean", "lake", "glacier"}
_WATERS = {"ocean", "lake"}
_SUDDEN = {"razed", "arcane_surge", "eruption", "earthquake"}
REACH_FROM = 129                    # width of a map from which on ``Simulation.reach`` grows with it
_TRAITS = ("brave", "cruel", "pious", "greedy", "wise", "reckless", "just", "cunning", "melancholic",
           "generous", "proud", "patient", "zealous", "curious")
_SITE_CAP = {"capital": 6000, "town": 2500, "fortress": 1200, "temple": 400}
_TRAVEL = {"grassland": 1.0, "forest": 1.5, "hills": 2.0, "desert": 2.2, "wetland": 2.5, "tundra": 2.2,
           "mountain": 5.0, "glacier": 9.0}
_GOODS = {"forest": ("timber", "furs", "herbs"), "grassland": ("grain", "livestock", "wool"),
          "hills": ("wool", "wine", "stone"), "mountain": ("stone", "goats"),
          "desert": ("salt", "glass sand", "spices"), "wetland": ("reeds", "peat", "herbs"),
          "tundra": ("furs", "ivory", "amber")}
_METALS = {"granite": ("tin", "gold"), "diorite": ("copper", "silver"), "gabbro": ("iron", "nickel")}
_FINE = ("gold", "silver", "copper", "tin", "iron", "marble", "obsidian", "aether crystal", "ivory", "amber", "timber")
_DEFAULT_MATERIAL = {"stone": "granite", "wood": "heartwood", "earth": "fired clay", "metal": "steel",
                     "crystal": "rock crystal"}
_ARCANE = [m.key.replace("_", " ") for m in M.MATERIALS if m.cls == M.ARCANE and m.key != "adamantine"]
_LANDSCAPE_SPHERE = {"mountain": "earth", "hills": "earth", "forest": "nature", "wetland": "sea",
                     "desert": "sun", "tundra": "moon", "grassland": "harvest"}
_POWERS = {"earth": "cannot be moved against its bearer's will", "forge": "never cools",
           "war": "thirsts for battle", "death": "whispers with the voices of the dead",
           "nature": "puts out green shoots in spring", "sky": "calls the wind", "sun": "shines like noon",
           "moon": "is seen only by moonlight", "stars": "points to the same star at all times",
           "sea": "is always wet with brine", "knowledge": "answers one question a year",
           "trade": "weighs truth and lies", "harvest": "makes barren soil bear", "night": "drinks the light",
           "trickery": "is never where it was left", "law": "burns the hand of an oathbreaker",
           "healing": "closes wounds", "machines": "ticks without being wound", "hunt": "always finds its quarry",
           "dreams": "shows the sleeper other lives"}
_DEVICE_POWERS = ("shows the nearest spirit vein", "stores lightning", "speaks across great distance",
                  "opens the doors of the Ancients", "keeps a hall warm forever", "remembers what it has seen",
                  "lifts stone as if it were down", "turns qi into light")
_TENETS = ("the dead must be burned", "no blade may be drawn at night", "spirit stones are sacred and must not be cut",
           "every child learns the names of the stars", "gold is unclean", "the old vaults are forbidden",
           "debts are forgiven every seventh year", "the forests may not be felled", "machines have souls",
           "the sea must be fed", "rulers must fast before judging", "no roof may stand higher than the temple")
_AILMENT = ("Fever", "Pox", "Wasting", "Cough", "Rot", "Sleep")


@dataclass(frozen=True)
class Tech:
    key: str
    label: str
    needs: tuple[str, ...]
    base: float                     # yearly odds before affinity
    affinity: str                   # tech | magic | scholarship | trade | craft
    text: str
    add: dict = field(default_factory=dict)   # changes to the realm's event odds
    mul: dict = field(default_factory=dict)


TECHS = [
    Tech("writing", "Writing", (), 0.04, "scholarship", "set down their speech in writing"),
    Tech("masonry", "Masonry", (), 0.04, "craft", "learn to raise walls of dressed stone"),
    Tech("metallurgy", "Metallurgy", (), 0.035, "tech", "master the smelting of ores"),
    Tech("seafaring", "Seafaring", (), 0.02, "trade", "build ships that dare the open sea"),
    Tech("coinage", "Coinage", ("writing",), 0.03, "trade", "strike their first coins", mul={"trade": 1.5}),
    Tech("medicine", "Medicine", ("writing",), 0.02, "scholarship", "found a school of healers", mul={"plague_deaths": 0.5}),
    Tech("scriptoria", "Scriptoria", ("writing", "masonry"), 0.025, "scholarship", "open houses for copying books", mul={"book": 2.0}),
    Tech("steel", "Steel", ("metallurgy",), 0.025, "tech", "learn the secret of steel"),
    Tech("siegecraft", "Siegecraft", ("masonry", "metallurgy"), 0.02, "tech", "build their first siege engines"),
    Tech("astronomy", "Astronomy", ("writing",), 0.02, "scholarship", "chart the wandering stars"),
    Tech("ley_tapping", "Vein Tapping", ("writing",), 0.02, "magic", "learn to draw qi from the spirit veins",
         add={"calamity": 0.004}, mul={"artifact": 1.5}),
    Tech("ley_engines", "Spirit Engines", ("ley_tapping", "metallurgy"), 0.015, "tech", "build engines driven by qi",
         add={"calamity": 0.008}),
    Tech("warding", "Warding", ("ley_tapping",), 0.02, "magic", "learn to ward their works against wild magic",
         mul={"calamity_ward": 0.3}),
]
TECH_BY_KEY = {t.key: t for t in TECHS}
_STARFARER_TECHS = ("writing", "metallurgy", "steel", "coinage", "ley_tapping")
_BASE_CHANCES = {"plague": 0.004, "famine": 0.006, "calamity": 0.0, "calamity_ward": 1.0, "trade": 0.10,
                 "book": 0.03, "artifact": 0.008, "prophet": 0.004, "war": 0.03, "plague_deaths": 1.0}


class Simulation:
    def __init__(self, world: World):
        self.w, self.cfg = world, world.config
        self.H, self.W = world.shape
        self.rng = py_rng(self.cfg.seed, "history")
        f = world.fields
        self.cat = [[CATEGORY[Biome(int(b))] for b in row] for row in f["biome"]]
        self.flux = f["arcane_flux"].tolist()
        self.sav = f["savagery"].tolist()
        self.river = (f["water"] == 3).tolist()
        self.stress = f["stress"].tolist()
        flat = sorted(v for row in self.stress for v in row)
        self.stress_high = flat[int(len(flat) * 0.85)]
        # how far peoples trade and fight: on the largest maps they live farther apart, and would never meet otherwise
        self.reach = max(1.0, self.W / REACH_FROM)
        self.occupied: dict[tuple[int, int], int] = {}
        self.living: dict[int, list[int]] = {}          # civ id -> living notable figures
        self.routes_of: dict[int, list[int]] = {}       # site id -> open routes
        self.linked: set[frozenset] = set()             # pairs of sites with an open route
        self.war_state: dict[int, dict] = {}            # war id -> wins and planned length
        self.truce: dict[frozenset, int] = {}
        self.written: dict[int, set] = {}               # civ id -> subjects already written about
        self.vaults: list[Site] = []
        self.strain_reason: dict[int, str] = {}         # civ id -> latest blow to the realm

    # ============================================================ helpers ====
    def dist2(self, ax, ay, bx, by):
        return wrap_delta(ax - bx, self.W, self.cfg.wrap_x) ** 2 + (ay - by) ** 2

    def sdist2(self, a: Site, b: Site):
        return self.dist2(a.x, a.y, b.x, b.y)

    def neighbours(self, x, y, diagonal=True):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) + (((1, 1), (1, -1), (-1, 1), (-1, -1)) if diagonal else ()):
            nx, ny = x + dx, y + dy
            if self.cfg.wrap_x:
                nx %= self.W
            if 0 <= nx < self.W and 0 <= ny < self.H:
                yield nx, ny, dx != 0 and dy != 0

    def coastal(self, x, y):
        return any(self.cat[ny][nx] == "ocean" for nx, ny, _ in self.neighbours(x, y, False))

    def event(self, year, kind, text, civ=None, site=None, figures=(), other=None, war=None, artifact=None, cause=""):
        e = HistoricalEvent(year, kind, text, civ, site, len(self.w.events), list(figures), other, war, artifact, cause)
        self.w.events.append(e)
        for fid in e.figures:
            self.w.figures[fid].events.append(e.id)
        return e

    def strain(self, civ, amount, reason):
        """A blow to the realm's unity. Enough of them and it breaks apart (see ``unrest``)."""
        civ.chances["collapse"] = civ.chances.get("collapse", 0.0) + 1.6 * amount
        self.strain_reason[civ.id] = reason

    def culture(self, civ):
        return CULTURE_BY_RACE[civ.race]

    def lang(self, civ):
        return self.w.language(civ.race)

    def fig(self, fid):
        return self.w.figures[fid]

    def alive(self, fid):
        return fid is not None and self.w.figures[fid].died is None

    def civ_sites(self, civ):
        return [self.w.sites[s] for s in civ.sites]

    def capital(self, civ):
        return self.w.sites[civ.capital]

    def new_figure(self, civ, role, year, age, site=None, **kw):
        name, meaning = self.lang(civ).person(self.rng)
        fig = Figure(len(self.w.figures), name, meaning, civ.race, civ.id, year - age, role,
                     site if site is not None else civ.capital, traits=self.rng.sample(_TRAITS, 2),
                     skill=round(self.rng.random(), 2), **kw)
        self.w.figures.append(fig)
        self.living[civ.id].append(fig.id)
        return fig

    def notable(self, civ, role, year, site=None, reuse=0.6):
        """A living figure of that role, or a new one."""
        pool = [f for f in map(self.fig, self.living[civ.id]) if f.role == role]
        if pool and self.rng.random() < reuse:
            return self.rng.choice(pool)
        cul = self.culture(civ)
        site = site if site is not None else self.rng.choice(civ.sites)
        return self.new_figure(civ, role, year, self.rng.randint(cul.adult, cul.adult + cul.lifespan // 4), site)

    # ------------------------------------------------------------- land ----
    def suitability(self, race, x, y):
        cat = self.cat[y][x]
        if cat in _UNINHABITABLE or (x, y) in self.occupied:
            return -1.0
        score = 2.0 if cat in race.habitats else 0.2
        score += 0.6 if self.river[y][x] else 0.0
        score += race.magic * self.flux[y][x] / 100.0
        score -= self.sav[y][x] / 200.0
        return score

    def resources(self, x, y, cul, capital):
        rng, cat = self.rng, self.cat[y][x]
        base = _GOODS.get(cat, ("stone",))
        out = rng.sample(base, min(2, len(base)))
        if self.river[y][x]:
            out.append(rng.choice(("fish", "clay")))
        if self.coastal(x, y):
            out.append(rng.choice(("fish", "salt", "pearls")))
        if cat in ("mountain", "hills"):
            prov = self.w.provinces[int(self.w.fields["province"][y, x])]
            ores = list(_METALS.get(prov.intrusive, ()))
            if "marble" in prov.metamorphic:
                ores.append("marble")
            if any(r in prov.sedimentary for r in ("limestone", "dolomite", "chalk")):
                ores.append("iron")
            if "rock_salt" in prov.sedimentary:
                ores.append("salt")
            out += rng.sample(ores, min(2, len(ores)))
        if self.flux[y][x] > 60:
            out.append("aether crystal")
        if any(self.dist2(x, y, v.x, v.y) <= 4 for v in self.w.volcanoes):
            out.append("obsidian")
        out += cul.crafts if capital else cul.crafts[:1]
        return list(dict.fromkeys(out))

    def add_site(self, civ, kind, x, y, year, pop, name, meaning):
        cul = self.culture(civ)
        defenses = {"capital": 1, "fortress": 2}.get(kind, 0) + ("masonry" in civ.techs)
        s = Site(len(self.w.sites), name, kind, x, y, civ.id, year, None, pop, "", meaning=meaning, race=civ.race,
                 style=cul.architecture, original_kind=kind, peak_population=pop, defenses=defenses,
                 resources=self.resources(x, y, cul, kind == "capital"), religion=civ.religion, owners=[(year, civ.id)])
        self.w.sites.append(s)
        self.occupied[(x, y)] = s.id
        self.routes_of[s.id] = []
        civ.sites.append(s.id)
        return s

    def path(self, a: Site, b: Site, sea: bool, budget: float = 38.0):
        """Cheapest way between two sites over land (and water for seafarers)."""
        budget *= self.reach
        start, goal = (a.x, a.y), (b.x, b.y)
        best, prev, heap = {start: 0.0}, {}, [(0.0, start)]
        while heap:
            cost, node = heapq.heappop(heap)
            if node == goal:
                break
            if cost > best[node]:
                continue
            for nx, ny, diag in self.neighbours(*node):
                cat = self.cat[ny][nx]
                if cat in _WATERS:
                    if not sea:
                        continue
                    step = 0.6
                else:
                    step = _TRAVEL.get(cat, 2.0) * (0.6 if self.river[ny][nx] else 1.0)
                c = cost + step * (1.4 if diag else 1.0)
                if c < budget and c < best.get((nx, ny), 1e9):
                    best[(nx, ny)] = c
                    prev[(nx, ny)] = node
                    heapq.heappush(heap, (c, (nx, ny)))
        if goal not in prev:
            return None
        tiles, node = [goal], goal
        while node != start:
            node = prev[node]
            tiles.append(node)
        tiles.reverse()
        wet = sum(self.cat[y][x] in _WATERS for x, y in tiles)
        return tiles, round(best[goal], 1), "sea" if wet * 2 > len(tiles) else "land"

    # ========================================================= precursors ====
    def precursors(self):
        rng, cfg = self.rng, self.cfg
        lang = self.w.language("ancient")
        candidates = sorted(((self.flux[y][x], x, y) for y in range(self.H) for x in range(self.W)
                             if self.cat[y][x] not in _UNINHABITABLE), reverse=True)
        for fl, x, y in candidates:
            if len(self.vaults) >= cfg.n_precursor_sites:
                break
            if all(self.dist2(x, y, v.x, v.y) >= (self.W / 10) ** 2 for v in self.vaults):
                name, meaning = lang.place(rng, "", "precursor_vault")
                v = Site(len(self.w.sites), name, "precursor_vault", x, y, None, -rng.randint(2500, 4000), None, 0,
                         f"arcane flux {fl:.0f}", meaning=meaning, race="ancient", style="vault",
                         original_kind="precursor_vault", ruin_cause="cataclysm", defenses=3)
                self.w.sites.append(v)
                self.occupied[(x, y)] = v.id
                self.routes_of[v.id] = []
                self.vaults.append(v)
        if not self.vaults:
            return
        cataclysm = -rng.randint(1200, 2000)
        self.event(cataclysm, "cataclysm",
                   f"The spirit veins run dry; the Ancients ascend and shut the gate of heaven behind them, and {len(self.vaults)} of their vaults fall silent.",
                   cause="the Ancients drew more qi from the spirit veins than the world could give")
        for v in self.vaults:
            v.ruined = cataclysm + rng.randint(0, 40)
            name, meaning = lang.thing(rng, "device")
            art = Artifact(len(self.w.artifacts), name, meaning, "device", rng.choice(_ARCANE), v.founded + rng.randint(50, 900),
                           None, None, v.id, [rng.choice(_DEVICE_POWERS)], site_id=v.id, lost=True)
            art.history.append((v.ruined, f"sealed in {v.name} when the Ancients fell"))
            self.w.artifacts.append(art)

    def nearest_vault(self, x, y, within):
        near = [(self.dist2(x, y, v.x, v.y), v.id) for v in self.vaults]
        d, vid = min(near, default=(1e9, None))
        return self.w.sites[vid] if d <= within ** 2 else None

    # ============================================================ founding ====
    def plan_foundings(self):
        rng, years = self.rng, self.cfg.history_years
        races = [r for r in RACES if r.civilized]
        rng.shuffle(races)
        if not self.cfg.retired_peoples:
            races = [r for r in races if r.key not in RETIRED]
        if self.cfg.courts:
            races = [r for r in races if r.key in REALM_FOUNDERS]
            while len(races) < self.cfg.n_civilizations:            # large worlds: second realms, those of peoples that spread
                races += rng.sample([r for r in races[:len(REALM_FOUNDERS)] if r.key != "kobold"], len(REALM_FOUNDERS) - 1)
        plan: dict[int, list] = {}
        for i, race in enumerate(races[:self.cfg.n_civilizations]):
            if race.starfaring and years >= 40:
                year = rng.randint(int(years * 0.25), int(years * 0.55))
            else:
                year = 1 if i == 0 else rng.randint(1, max(1, min(40, years // 6)))
            plan.setdefault(year, []).append(race)
        return plan

    def first_opinions(self, civ):
        """What a new realm and those before it think of each other because of what they are."""
        for other in self.w.civilizations if self.cfg.halves else ():
            if other.fallen is None and other.id != civ.id and (n := relations_at_first(civ.race, other.race)):
                civ.relations[other.id] = other.relations[civ.id] = n

    def found(self, race, year):
        rng, w = self.rng, self.w
        capitals = [s for s in w.sites if s.original_kind == "capital"]
        best, spot = -1.0, None
        for _ in range(500):
            x, y = rng.randrange(self.W), rng.randrange(self.H)
            s = self.suitability(race, x, y)
            if capitals and min(self.dist2(x, y, c.x, c.y) for c in capitals) < (self.W / 9) ** 2:
                s -= 3.0
            if any(self.dist2(x, y, v.x, v.y) <= 4 for v in w.volcanoes):
                s -= 1.0
            if s > best:
                best, spot = s, (x, y)
        if spot is None or best <= 0:
            return
        x, y = spot
        cul, lang = CULTURE_BY_RACE[race.key], w.language(race.key)
        word, meaning = lang.compound(rng.choice(QUALITY), rng.choice(("oath", "crown", "hearth", "home", "star", "hand")))
        civ = Civilization(len(w.civilizations), f"The {word} {race.name}", race.key, year, meaning=meaning,
                           origin="starfaring" if race.starfaring else "native", language=lang.name,
                           government=cul.government, ruler_title=cul.ruler_title, chances=dict(_BASE_CHANCES))
        self.first_opinions(civ)
        w.civilizations.append(civ)
        self.living[civ.id], self.written[civ.id] = [], set()
        cat = self.cat[y][x]
        vault = self.nearest_vault(x, y, 8)
        domains = [_LANDSCAPE_SPHERE.get(cat, "earth")] + rng.sample(cul.spheres, 2)
        if self.flux[y][x] > 50:
            domains.insert(0, "stars")
        civ.domains = list(dict.fromkeys(domains))[:3]
        # faith: the gods answer to what the people see around them
        deities = []
        for i, sphere in enumerate(civ.domains[:rng.randint(1, 3)]):
            name, epithet = lang.deity(rng, [sphere])
            kind = "god"
            if i == 0 and vault and rng.random() < 0.6:
                kind, epithet = "ancient", f"the Sleeper of {vault.name}"
            elif sphere == "machines":
                kind = "machine_spirit"
            d = Deity(len(w.deities), name, epithet, [sphere, rng.choice(cul.spheres)], kind)
            d.spheres = list(dict.fromkeys(d.spheres))
            w.deities.append(d)
            deities.append(d)
        faith = (f"The Order of {deities[0].name}" if cul.government == "theocracy" else
                 f"The Cult of {deities[0].name}" if len(deities) == 1 else f"The {lang.word(rng).capitalize()} Pantheon")
        rel = Religion(len(w.religions), faith, [d.id for d in deities], year, civ.id)
        w.religions.append(rel)
        civ.religion = rel.id
        name, meaning = lang.place(rng, cat, "capital")
        cap = self.add_site(civ, "capital", x, y, year, rng.randint(200, 500), name, meaning)
        civ.capital, rel.origin_site, rel.holy_site = cap.id, cap.id, cap.id
        founder = self.new_figure(civ, "ruler", year, rng.randint(cul.adult, cul.adult + cul.lifespan // 4), cap.id)
        founder.titles.append(f"{cul.ruler_title} of {civ.name}")
        civ.ruler, civ.rulers = founder.id, [founder.id]
        if civ.origin == "starfaring":
            reason, kind = "Falling from the heavens in a burning vessel", "arrival"
            for key in _STARFARER_TECHS:
                self.apply_tech(civ, TECH_BY_KEY[key])
        else:
            reasons = [f"Following a vision of {deities[0].name}", "After long wandering"]
            if vault:
                reasons.append(f"Drawn by the silent vault of {vault.name}")
            if self.river[y][x]:
                reasons.append("Following the river to its bend")
            if self.flux[y][x] > 50:
                reasons.append("Where the spirit veins sing in the ground")
            reason, kind = rng.choice(reasons), "founding"
        self.event(year, kind, f"{reason}, {founder.name} leads {civ.name} to found {cap.name} (\"{cap.meaning}\").",
                   civ.id, cap.id, [founder.id], cause=reason[0].lower() + reason[1:])
        if cul.government in HEREDITARY:
            self.new_dynasty(civ, founder, year)

    def new_dynasty(self, civ, founder, year):
        name, meaning = self.lang(civ).clan(self.rng)
        dyn = Dynasty(len(self.w.dynasties), f"House {name}", meaning, civ.id, founder.id, year, [founder.id], [founder.id])
        self.w.dynasties.append(dyn)
        civ.dynasty, founder.dynasty_id = dyn.id, dyn.id
        self.event(year, "dynasty", f"{founder.name} founds {dyn.name} (\"{meaning}\") of {civ.name}.", civ.id,
                   civ.capital, [founder.id])
        self.make_artifact(civ, year, self.capital(civ), "regalia", maker=None, holder=founder)

    # ============================================================== people ====
    def die(self, fig, year, cause, site=None):
        if fig.died is not None:
            return
        civ = self.w.civilizations[fig.civ_id]
        fig.died, fig.death_cause = year, cause
        home = site if site is not None else fig.site_id
        if home is None or self.w.sites[home].ruined is not None and cause.split()[0] not in ("slain", "killed", "lost"):
            home = civ.capital if civ.sites else home
        fig.buried_at = home
        if fig.id in self.living[civ.id]:
            self.living[civ.id].remove(fig.id)
        if fig.role == "ruler" or fig.renown >= 2:
            self.event(year, "death", f"{fig.name} of {civ.name} dies: {cause}.", civ.id, home, [fig.id], cause=cause)
        if civ.ruler != fig.id:
            for art in self.w.artifacts:
                if art.holder == fig.id:
                    art.holder, art.site_id = None, home
                    if self.rng.random() < 0.4:
                        art.lost = True
                        art.history.append((year, f"buried with {fig.name}"))
                    else:
                        art.history.append((year, f"left to the treasury of {self.w.sites[home].name}"))

    def people(self, civ, year):
        rng, cul = self.rng, self.culture(civ)
        L = cul.lifespan
        for fid in list(self.living[civ.id]):
            f = self.fig(fid)
            age = year - f.born
            old = age > 0.6 * L
            p = 0.002 + (0.3 * ((age - 0.6 * L) / (0.4 * L)) ** 2 if old else 0.0)
            if rng.random() < p:
                self.die(f, year, "old age" if old else rng.choice(("a fever", "a fall", "a hunting accident", "poison")))
        if civ.fallen is not None:
            return
        if cul.government == "warband" and self.alive(civ.ruler) and rng.random() < 0.012:
            ruler = self.fig(civ.ruler)
            rivals = [f for f in map(self.fig, self.living[civ.id]) if f.role == "general" and f.skill > ruler.skill]
            if rivals:
                usurper = max(rivals, key=lambda f: f.skill)
                self.die(ruler, year, f"slain by {usurper.name} in a coup")
                self.strain(civ, 0.003, f"the coup of {usurper.name}")
                self.succession(civ, year, forced=usurper)
        if not self.alive(civ.ruler):
            self.succession(civ, year)
        ruler = self.fig(civ.ruler)
        if cul.government in HEREDITARY:
            age = year - ruler.born
            if ruler.spouse is None and age >= cul.adult and rng.random() < 0.4:
                consort = self.new_figure(civ, "consort", year, rng.randint(cul.adult, cul.adult + 10), civ.capital)
                ruler.spouse, consort.spouse = consort.id, ruler.id
            fertile = max(8.0, 0.6 * L - cul.adult)
            if (self.alive(ruler.spouse) and cul.adult <= age <= 0.6 * L and len(ruler.children) < 4
                    and rng.random() < min(0.35, 6.0 / fertile)):
                child = self.new_figure(civ, "heir", year, 0, civ.capital, dynasty_id=ruler.dynasty_id,
                                        parents=[ruler.id, ruler.spouse])
                ruler.children.append(child.id)
                self.fig(ruler.spouse).children.append(child.id)
                if ruler.dynasty_id is not None:
                    self.w.dynasties[ruler.dynasty_id].members.append(child.id)

    def succession(self, civ, year, forced=None):
        rng, w, cul = self.rng, self.w, self.culture(civ)
        old = self.fig(civ.ruler) if civ.ruler is not None else None
        heir, how = forced, "seizes power"
        living = [self.fig(f) for f in self.living[civ.id]]
        if heir is None and cul.government in HEREDITARY and civ.dynasty is not None:
            dyn = w.dynasties[civ.dynasty]
            kids = sorted((self.fig(c) for c in (old.children if old else [])
                           if self.alive(c) and self.fig(c).civ_id == civ.id), key=lambda f: f.born)
            claimants = kids or sorted((f for f in living if f.dynasty_id == dyn.id and f.role != "consort"),
                                       key=lambda f: f.born)
            if claimants:
                heir, how = claimants[0], "inherits the throne"
                adults = [c for c in claimants if year - c.born >= cul.adult]
                if len(adults) >= 2 and rng.random() < 0.2:
                    a, b = adults[0], adults[1]
                    heir, loser = (a, b) if rng.random() < 0.6 else (b, a)
                    cap = self.capital(civ)
                    cap.population = int(cap.population * 0.9)
                    self.event(year, "succession_war", f"{a.name} and {b.name} fight for the throne of {civ.name}; "
                               f"{heir.name} prevails.", civ.id, cap.id, [a.id, b.id], cause="two heirs of age and one throne")
                    self.die(loser, year, f"slain in the succession strife against {heir.name}")
                    self.strain(civ, 0.004, f"the war between {a.name} and {b.name} for the throne")
                    how = "wins the throne"
            else:
                dyn.ended, dyn.end_cause = year, "the line died out"
                self.event(year, "dynasty_end", f"{dyn.name} of {civ.name} dies out with {old.name if old else 'its last heir'}.",
                           civ.id, civ.capital, [old.id] if old else [])
                civ.dynasty = None
                self.strain(civ, 0.003, f"the end of {dyn.name}")
        if heir is None:
            want = {"warband": ("general",), "theocracy": ("priest", "prophet"), "magocracy": ("scholar",),
                    "monarchy": ("general", "noble"), "clan": ("general", "noble"), "hive": ("noble",)}.get(cul.government)
            pool = [f for f in living if year - f.born >= cul.adult and f.role != "consort"
                    and (want is None or f.role in want)]
            if pool:
                heir = max(pool, key=lambda f: f.skill + 0.1 * f.renown)
            else:
                heir = self.new_figure(civ, "noble", year, rng.randint(cul.adult + 5, cul.adult + cul.lifespan // 3), civ.capital)
            how = "is chosen" if cul.government not in HEREDITARY else "takes the vacant throne"
        heir.role, heir.site_id = "ruler", civ.capital
        heir.titles.append(f"{cul.ruler_title} of {civ.name}")
        civ.ruler = heir.id
        civ.rulers.append(heir.id)
        child = " as a child; a regent rules in their name" if year - heir.born < cul.adult else ""
        self.event(year, "succession", f"{heir.name} {how} and becomes {cul.ruler_title} of {civ.name}{child}.",
                   civ.id, civ.capital, [heir.id] + ([old.id] if old else []), cause=how)
        if cul.government in HEREDITARY:
            age = year - heir.born
            if not heir.children and age > cul.adult + 4:
                # an heir who waited long for the throne already has a family; history fills it in now
                consort = self.fig(heir.spouse) if heir.spouse is not None else self.new_figure(
                    civ, "consort", year, max(cul.adult, age - rng.randint(0, 6)), civ.capital)
                heir.spouse, consort.spouse = consort.id, heir.id
                for _ in range(rng.randint(0, 3)):
                    years = rng.randint(0, age - cul.adult)
                    if self.cfg.courts:                     # nor older than the consort can have a child; older worlds stay as told
                        years = min(years, max(0, year - consort.born - cul.adult))
                    child = self.new_figure(civ, "heir", year, years, civ.capital,
                                            dynasty_id=civ.dynasty if heir.dynasty_id == civ.dynasty else None,
                                            parents=[heir.id, consort.id])
                    heir.children.append(child.id)
                    consort.children.append(child.id)
                    if child.dynasty_id is not None:
                        w.dynasties[child.dynasty_id].members.append(child.id)
            if civ.dynasty is None:
                self.new_dynasty(civ, heir, year)
            elif heir.dynasty_id != civ.dynasty:
                w.dynasties[civ.dynasty].ended, w.dynasties[civ.dynasty].end_cause = year, f"overthrown by {heir.name}"
                civ.dynasty = None
                self.new_dynasty(civ, heir, year)
            else:
                w.dynasties[civ.dynasty].rulers.append(heir.id)
        if old:
            for art in w.artifacts:
                if art.holder == old.id:
                    if art.kind != "regalia" and rng.random() < 0.2:
                        art.holder, art.site_id, art.lost = None, old.buried_at, True
                        art.history.append((year, f"buried with {old.name}"))
                    else:
                        art.holder = heir.id
                        art.history.append((year, f"passed to {heir.name}"))

    # =============================================================== years ====
    def grow(self, civ, year):
        boost = 1.1 if "ley_tapping" in civ.techs else 1.0
        open_routes = 0
        for s in self.civ_sites(civ):
            routes = len(self.routes_of[s.id])
            open_routes += routes
            cap = _SITE_CAP.get(s.kind, 1500) * (1 + 0.15 * routes) * boost
            s.population += int(s.population * 0.035 * (1 - s.population / cap)) + self.rng.randint(0, 2)
            s.peak_population = max(s.peak_population, s.population)
        civ.wealth += open_routes
        civ.chances["collapse"] = civ.chances.get("collapse", 0.0) * 0.9
        civ.peak_population = max(civ.peak_population, sum(s.population for s in self.civ_sites(civ)))

    def apply_tech(self, civ, tech):
        civ.techs.append(tech.key)
        for k, v in tech.add.items():
            civ.chances[k] = civ.chances.get(k, 0.0) + v
        for k, v in tech.mul.items():
            civ.chances[k] = civ.chances.get(k, 1.0) * v
        if tech.key == "masonry":
            for s in self.civ_sites(civ):
                s.defenses = min(3, s.defenses + 1)

    def partners(self, civ):
        out = set()
        for sid in civ.sites:
            for rid in self.routes_of[sid]:
                r = self.w.trade_routes[rid]
                other = self.w.sites[r.b if r.a == sid else r.a].civ_id
                if other is not None and other != civ.id:
                    out.add(other)
        return sorted(out)

    def discover(self, civ, year):
        race, cul = RACE_BY_KEY[civ.race], self.culture(civ)
        score = {"tech": race.tech, "magic": race.magic, "scholarship": cul.scholarship, "trade": cul.trade, "craft": cul.craft}
        boost = (1.5 if "writing" in civ.techs else 1.0) * (1.3 if "scriptoria" in civ.techs else 1.0)
        partners = [self.w.civilizations[c] for c in self.partners(civ)]
        for t in TECHS:
            if t.key in civ.techs or any(n not in civ.techs for n in t.needs):
                continue
            if t.key == "seafaring" and not any(self.coastal(s.x, s.y) for s in self.civ_sites(civ)):
                continue
            teacher = next((p for p in partners if t.key in p.techs), None)
            p = t.base * (0.4 + score[t.affinity]) * boost * (3.0 if teacher else 1.0) * civ.chances.get(t.key + "_urge", 1.0)
            if self.rng.random() < p:
                self.apply_tech(civ, t)
                text = (f"{civ.name} learn {t.label.lower()} from the traders of {teacher.name}." if teacher
                        else f"{civ.name} {t.text}.")
                self.event(year, "discovery", text, civ.id, civ.capital, other=teacher.id if teacher else None, cause=t.key)
                return

    def expand(self, civ, year):
        rng, race, cul = self.rng, RACE_BY_KEY[civ.race], self.culture(civ)
        sites = self.civ_sites(civ)
        if len(sites) >= 30 or sum(s.population for s in sites) < 250 * len(sites) or rng.random() >= 0.09:
            return
        home = rng.choices(sites, [s.population + 1 for s in sites])[0]
        options = []
        for _ in range(30):
            x, y = home.x + rng.randint(-6, 6), home.y + rng.randint(-6, 6)
            if self.cfg.wrap_x:
                x %= self.W
            if 0 <= x < self.W and 0 <= y < self.H and not any((nx, ny) in self.occupied for nx, ny, _ in self.neighbours(x, y)):
                options.append((self.suitability(race, x, y), x, y))
        if not options:
            return
        s, x, y = max(options)
        if s <= 1.0:
            return
        cat = self.cat[y][x]
        frontier = any(o.civ_id not in (None, civ.id) and o.ruined is None and self.dist2(x, y, o.x, o.y) <= 36
                       for o in self.w.sites)
        if (cat in ("mountain", "hills") or frontier) and rng.random() < 0.6:
            kind = "fortress"
        elif rng.random() < 0.02 + 0.12 * cul.piety:
            kind = "temple"
        else:
            kind = "town"
        pop = rng.randint(30, 90)
        if home.population > 3 * pop:
            home.population -= pop
        name, meaning = self.lang(civ).place(rng, cat, kind)
        site = self.add_site(civ, kind, x, y, year, pop, name, meaning)
        self.event(year, "settlement", f"Settlers from {home.name} found the {kind} {site.name} (\"{meaning}\").",
                   civ.id, site.id)

    # --------------------------------------------------------------- trade ----
    def at_war(self, a: int, b: int):
        return any(w.end is None and {w.attacker, w.defender} == {a, b} for w in self.w.wars)

    def close_route(self, route, year, cause):
        route.closed, route.close_cause = year, cause
        for sid in (route.a, route.b):
            if route.id in self.routes_of[sid]:
                self.routes_of[sid].remove(route.id)
        self.linked.discard(frozenset((route.a, route.b)))

    def trade(self, civ, year):
        rng, cul = self.rng, self.culture(civ)
        if rng.random() >= civ.chances["trade"] * (0.3 + cul.trade):
            return
        a = self.w.sites[rng.choice(civ.sites)]
        best = None
        for b in self.w.sites:
            if (b.ruined is not None or b.civ_id is None or b.id == a.id or self.sdist2(a, b) > 256 * self.reach ** 2
                    or frozenset((a.id, b.id)) in self.linked or self.at_war(civ.id, b.civ_id)
                    or self.cfg.halves and between(civ.race, self.w.civilizations[b.civ_id].race) == HATED):
                continue
            ab = [g for g in a.resources if g not in b.resources]
            ba = [g for g in b.resources if g not in a.resources]
            if ab and ba:
                score = len(ab) + len(ba) - self.sdist2(a, b) ** 0.5 / (4 * self.reach) + rng.random()
                if best is None or score > best[0]:
                    best = (score, b, ab, ba)
        if best is None:
            return
        _, b, ab, ba = best
        other = self.w.civilizations[b.civ_id]
        found = self.path(a, b, "seafaring" in civ.techs or "seafaring" in other.techs)
        if not found:
            return
        tiles, cost, mode = found
        route = TradeRoute(len(self.w.trade_routes), a.id, b.id, year, ab[:2], ba[:2], mode, tiles, cost)
        self.w.trade_routes.append(route)
        self.routes_of[a.id].append(route.id)
        self.routes_of[b.id].append(route.id)
        self.linked.add(frozenset((a.id, b.id)))
        carriers = "Ships" if mode == "sea" else "Caravans"
        self.event(year, "trade_route", f"{carriers} begin to carry {ab[0]} from {a.name} to {b.name} and {ba[0]} back.",
                   civ.id, a.id, other=other.id if other.id != civ.id else None)
        if other.id != civ.id:
            civ.relations[other.id] = civ.relations.get(other.id, 0) + 8
            other.relations[civ.id] = other.relations.get(civ.id, 0) + 8

    # --------------------------------------------------------------- faith ----
    def convert_realm(self, civ, year):
        sites = self.civ_sites(civ)
        counts: dict[int, int] = {}
        for s in sites:
            counts[s.religion] = counts.get(s.religion, 0) + 1
        top = max(sorted(counts), key=lambda r: counts[r])
        if top != civ.religion and counts[top] * 2 > len(sites):
            old = self.w.religions[civ.religion]
            civ.religion = top
            self.event(year, "state_conversion", f"{civ.name} forsake {old.name} and take up {self.w.religions[top].name}.",
                       civ.id, civ.capital, cause="most of the realm already kept the new faith")

    def faith(self, civ, year):
        rng, w, cul = self.rng, self.w, self.culture(civ)
        routes = [rid for sid in civ.sites for rid in self.routes_of[sid]]
        if routes and rng.random() < 0.08 * (0.2 + cul.piety):
            r = w.trade_routes[rng.choice(routes)]
            src, dst = (w.sites[r.a], w.sites[r.b]) if w.sites[r.a].civ_id == civ.id else (w.sites[r.b], w.sites[r.a])
            if src.religion != dst.religion and src.religion is not None:
                dst.religion = src.religion
                self.event(year, "conversion", f"Traders from {src.name} bring {w.religions[src.religion].name} to {dst.name}.",
                           civ.id, dst.id, other=dst.civ_id if dst.civ_id != civ.id else None)
                self.convert_realm(w.civilizations[dst.civ_id], year)
        rel = w.religions[civ.religion]
        if year - rel.founded < 30 or rng.random() >= civ.chances["prophet"] * (0.3 + cul.piety):
            return
        site = w.sites[rng.choice(civ.sites)]
        prophet = self.new_figure(civ, "prophet", year, rng.randint(cul.adult, cul.adult + cul.lifespan // 3), site.id)
        tenet = rng.choice([t for t in _TENETS if t not in rel.tenets] or _TENETS)
        if rng.random() < 0.5:
            rel.tenets.append(tenet)
            self.event(year, "reform", f"{prophet.name} preaches in {site.name} that {tenet}; {rel.name} takes it as law.",
                       civ.id, site.id, [prophet.id])
            return
        lang = self.lang(civ)
        name, epithet = lang.deity(rng, [rng.choice(civ.domains)])
        god = Deity(len(w.deities), name, epithet, [rng.choice(civ.domains), rng.choice(cul.spheres)])
        god.spheres = list(dict.fromkeys(god.spheres))
        w.deities.append(god)
        new = Religion(len(w.religions), f"The Way of {name}", [god.id] + rel.deities[:1], year, civ.id, site.id,
                       prophet.id, rel.id, [tenet], site.id)
        w.religions.append(new)
        for s in self.civ_sites(civ):
            if s.id == site.id or (self.sdist2(s, site) <= 25 and rng.random() < 0.6):
                s.religion = new.id
        ruler = self.fig(civ.ruler)
        if "pious" in ruler.traits or "curious" in ruler.traits or rng.random() < 0.25:
            for s in self.civ_sites(civ):
                if rng.random() < 0.7:
                    s.religion = new.id
            civ.religion = new.id
            self.event(year, "schism", f"{prophet.name} proclaims {god.name}, {epithet}, in {site.name}. {ruler.name} "
                       f"embraces {new.name}.", civ.id, site.id, [prophet.id, ruler.id], cause=f"the teaching that {tenet}")
        else:
            self.event(year, "schism", f"{prophet.name} proclaims {god.name}, {epithet}, in {site.name} and breaks with "
                       f"{rel.name}. {ruler.name} outlaws {new.name}.", civ.id, site.id, [prophet.id, ruler.id],
                       cause=f"the teaching that {tenet}")
            self.strain(civ, 0.004, f"the outlawing of {new.name}")
            if rng.random() < 0.5:
                self.die(prophet, year, f"killed as a heretic on the order of {ruler.name}")
                self.make_artifact(civ, year, site, "relic", maker=None, subject=prophet)

    # --------------------------------------------------------------- works ----
    def make_artifact(self, civ, year, site, kind=None, maker="artisan", holder=None, subject=None):
        rng, w, cul = self.rng, self.w, self.culture(civ)
        if kind is None:
            kinds = [k for k in cul.artifact_kinds if k not in ("device", "relic", "regalia")] or ["jewel"]
            kind = "device" if "ley_tapping" in civ.techs and rng.random() < 0.3 else rng.choice(kinds)
        if maker == "artisan":
            maker = self.notable(civ, "artisan", year, site.id, reuse=0.5)
        fine = [g for g in site.resources if g in _FINE]
        if kind == "relic":
            material = "bone"
        elif (kind == "device" or self.flux[site.y][site.x] > 60) and rng.random() < 0.6:
            material = rng.choice(_ARCANE)
        elif kind in ("weapon", "armor") and "steel" in civ.techs:
            material = "steel"
        else:
            material = rng.choice(fine) if fine else _DEFAULT_MATERIAL.get(cul.material, "bronze")
        hints = tuple(c for d in civ.domains for c in SPHERES.get(d, ()))
        name, meaning = self.lang(civ).thing(rng, kind, hints)
        powers = []
        if kind == "device":
            powers.append(rng.choice(_DEVICE_POWERS))
        elif rng.random() < 0.25 + 0.6 * RACE_BY_KEY[civ.race].magic:
            powers.append(_POWERS[rng.choice(civ.domains)])
        past = [e.id for e in w.events if e.civ_id == civ.id and e.kind in
                ("founding", "arrival", "battle", "conquest", "razing", "calamity", "plague", "schism", "succession_war")]
        art = Artifact(len(w.artifacts), name, meaning, kind, material, year, maker.id if maker else None, civ.id, site.id,
                       powers, rng.choice(past) if past and kind != "relic" else None,
                       holder.id if holder else None, None if holder else site.id)
        w.artifacts.append(art)
        if kind == "regalia":
            text = f"The {name} (\"{meaning}\") is made of {material} for the crowning of {holder.name}."
        elif kind == "relic":
            text = f"The followers of {subject.name} keep the {name} (\"{meaning}\") as a relic in {site.name}."
        else:
            text = f"{maker.name} of {site.name} completes the {kind} {name} (\"{meaning}\") in {material}."
            maker.renown += 1
        art.history.append((year, "made in " + site.name))
        self.event(year, "artifact", text, civ.id, site.id, [f.id for f in (maker, holder, subject) if f], artifact=art.id)
        return art

    def book_subjects(self, civ, year):
        w, out = self.w, []
        cap = self.capital(civ)
        founding = next((e.id for e in w.events if e.civ_id == civ.id and e.kind in ("founding", "arrival")), None)
        out.append(("chronicle", "event", founding, f"The Founding of {cap.name}"))
        for war in w.wars:
            if war.end is not None and civ.id in (war.attacker, war.defender):
                out.append(("chronicle", "war", war.id, war.name))
        for fid in civ.rulers:
            f = self.fig(fid)
            if f.died is not None:
                out.append(("biography", "figure", fid, f"The Life of {f.name}"))
        if self.alive(civ.ruler):
            out.append(("law code", "figure", civ.ruler, f"The Laws of {self.fig(civ.ruler).name}"))
        for key in civ.techs:
            out.append(("treatise", "tech", key, f"On {TECH_BY_KEY[key].label}"))
        for did in w.religions[civ.religion].deities:
            out.append(("hymnal", "deity", did, f"Hymns to {w.deities[did].name}"))
        for sid in civ.sites:
            for rid in self.routes_of[sid]:
                r = w.trade_routes[rid]
                out.append(("travelogue", "route", rid, f"The Road from {w.sites[r.a].name} to {w.sites[r.b].name}"))
        if civ.dynasty is not None:
            out.append(("genealogy", "dynasty", civ.dynasty, f"The Line of {w.dynasties[civ.dynasty].name}"))
        for s in w.sites:
            if s.ruined is not None and s.civ_id == civ.id:
                out.append(("lament", "site", s.id, f"The Fall of {s.name}"))
        for f in map(self.fig, self.living[civ.id]):
            if f.role == "general" and f.renown >= 2:
                out.append(("epic", "figure", f.id, f"The Song of {f.name}"))
        vault = self.nearest_vault(cap.x, cap.y, 12)
        if vault and "ley_tapping" in civ.techs:
            out.append(("treatise", "site", vault.id, f"On the Builders of {vault.name}"))
        if "astronomy" in civ.techs:
            out.append(("prophecy", "event", None, f"The Stars over {cap.name}"))
        return [s for s in out if s[:3] not in self.written[civ.id]]

    def works(self, civ, year):
        rng, w, cul = self.rng, self.w, self.culture(civ)
        if rng.random() < civ.chances["artifact"] * (0.3 + cul.craft) * len(civ.sites) ** 0.5:
            self.make_artifact(civ, year, w.sites[rng.choice(civ.sites)])
        if "writing" in civ.techs and rng.random() < civ.chances["book"] * (0.2 + cul.scholarship):
            subjects = self.book_subjects(civ, year)
            if subjects:
                form, kind, sid, title = rng.choice(subjects)
                self.written[civ.id].add((form, kind, sid))
                author = self.notable(civ, "scholar", year)
                site = w.sites[author.site_id] if author.site_id in civ.sites else self.capital(civ)
                native, _ = self.lang(civ).compound(rng.choice(QUALITY + NATURE), "word")
                book = Book(len(w.books), title, native, form, kind, sid, author.id, year, civ.id, civ.language, site.id, [site.id])
                w.books.append(book)
                author.renown += 1
                self.event(year, "book", f"{author.name} writes the {form} \"{title}\" ({native}) in {site.name}.",
                           civ.id, site.id, [author.id])
        if w.books and rng.random() < (0.15 if "scriptoria" in civ.techs else 0.03):
            routes = [rid for sid in civ.sites for rid in self.routes_of[sid]]
            if routes:
                r = w.trade_routes[rng.choice(routes)]
                for src, dst in ((r.a, r.b), (r.b, r.a)):
                    here = [b for b in w.books if src in b.copies and dst not in b.copies]
                    if here:
                        rng.choice(here).copies.append(dst)
                        break
        if "ley_tapping" in civ.techs and rng.random() < 0.01:
            self.expedition(civ, year)

    def expedition(self, civ, year):
        rng, w = self.rng, self.w
        cap = self.capital(civ)
        vault = self.nearest_vault(cap.x, cap.y, 14)
        loot = [a for a in w.artifacts if vault and a.site_id == vault.id and a.lost]
        if not loot:
            return
        leader = self.notable(civ, "scholar", year)
        roll, art = rng.random(), loot[0]
        if roll < 0.55:
            ruler = self.fig(civ.ruler)
            art.lost, art.site_id, art.holder = False, None, ruler.id
            art.history.append((year, f"recovered from {vault.name} by {leader.name}"))
            leader.renown += 2
            self.event(year, "expedition", f"{leader.name} leads an expedition into {vault.name} and returns with the "
                       f"{art.name} (\"{art.meaning}\") for {ruler.name}.", civ.id, vault.id, [leader.id, ruler.id], artifact=art.id)
        elif roll < 0.8:
            self.event(year, "expedition", f"{leader.name} leads an expedition into {vault.name}. Nobody returns.",
                       civ.id, vault.id, [leader.id])
            self.die(leader, year, f"lost in {vault.name}", vault.id)
        else:
            civ.chances["calamity"] += 0.004
            self.event(year, "expedition", f"The expedition of {leader.name} wakes something in {vault.name}; "
                       f"the spirit veins of {civ.name} grow restless.", civ.id, vault.id, [leader.id])

    # ----------------------------------------------------------------- war ----
    def strength(self, civ):
        return 1 + 0.15 * ("metallurgy" in civ.techs) + 0.2 * ("steel" in civ.techs) + 0.2 * ("ley_engines" in civ.techs)

    def general(self, civ, year):
        pool = [f for f in map(self.fig, self.living[civ.id]) if f.role == "general"]
        return max(pool, key=lambda f: f.skill) if pool else self.notable(civ, "general", year, civ.capital, reuse=0)

    def nearest_pair(self, a, b):
        """Closest pair of sites (distance², site of a, site of b)."""
        return min(((self.sdist2(s, t), s.id, t.id) for s in self.civ_sites(a) for t in self.civ_sites(b)), default=None)

    def declare(self, civ, year):
        rng, w, race, cul = self.rng, self.w, RACE_BY_KEY[civ.race], self.culture(civ)
        if year - civ.founded <= 20 or rng.random() >= civ.chances["war"] * race.aggression:
            return
        options = []
        for other in w.civilizations:
            if (other.id == civ.id or other.fallen is not None or year - other.founded <= 20
                    or self.truce.get(frozenset((civ.id, other.id)), 0) > year or self.at_war(civ.id, other.id)):
                continue
            near = self.nearest_pair(civ, other)
            if not near or near[0] > 196 * self.reach ** 2:
                continue
            standing = civ.relations.get(other.id, 0)
            if standing > 20 and race.aggression < 0.8:
                continue
            holy = civ.religion != other.religion and cul.piety >= 0.6
            relic = next((a for a in w.artifacts if a.civ_id == civ.id and a.kind != "relic" and (
                (a.holder is not None and self.fig(a.holder).civ_id == other.id) or a.site_id in other.sites)), None)
            options.append((1 + max(0, -standing) / 10 + 2 * holy + 2 * bool(relic), other, near, holy, relic, standing))
        if not options:
            return
        _, enemy, near, holy, relic, standing = rng.choices(options, [o[0] for o in options])[0]
        border = w.sites[near[2]]
        adj = rng.choice(QUALITY).capitalize()
        if race.aggression >= 0.5:
            causes = [("plunder", "for plunder and glory", f"The {adj} War")]
        else:
            good = (w.sites[near[1]].resources or ["grain"])[0]
            causes = [("trade", rng.choice((f"over tolls on the {good} trade", "after its envoys were turned away",
                                            f"over the {good} of the borderlands")), f"The {adj} War")]
        if relic:
            causes = [("relic", f"to reclaim the {relic.name}", f"The War of the {relic.meaning}")]
        elif holy:
            god = w.deities[w.religions[enemy.religion].deities[0]]
            causes.append(("holy", f"to cast down the worship of {god.name}", f"The {god.name} Crusade"))
        if standing < -15:
            causes.append(("grudge", "to avenge old defeats", f"The {adj} Feud"))
        if near[0] <= 36:
            causes.append(("border", f"over the border at {border.name}", f"The {border.name} War"))
        key, reason, name = rng.choice(causes)
        if any(x.name == name for x in w.wars):
            name = f"{name} of {year}"
        war = War(len(w.wars), name, civ.id, enemy.id, year, reason)
        w.wars.append(war)
        fierce = race.aggression >= 0.7 and key != "border"       # wars of conquest are fought to the end
        self.war_state[war.id] = {"wins": {civ.id: 0, enemy.id: 0}, "length": rng.randint(3, 12) * (2 if fierce else 1),
                                  "margin": 6 if fierce else 3}
        for r in w.trade_routes:
            if r.closed is None and {w.sites[r.a].civ_id, w.sites[r.b].civ_id} == {civ.id, enemy.id}:
                self.close_route(r, year, name)
        civ.relations[enemy.id] = standing - 30
        enemy.relations[civ.id] = enemy.relations.get(civ.id, 0) - 30
        ruler = self.fig(civ.ruler)
        self.event(year, "war_declared", f"{ruler.name} of {civ.name} goes to war against {enemy.name} {reason}. "
                   f"It is remembered as {name}.", civ.id, border.id, [ruler.id], enemy.id, war.id, cause=reason)

    def loot(self, site, by, year, chance):
        """Artifacts lying in a site are carried off by the victor."""
        taken = []
        for art in self.w.artifacts:
            if art.site_id == site.id and art.holder is None and not art.lost and self.rng.random() < chance:
                art.site_id, art.holder = None, by.ruler
                art.history.append((year, f"taken from {site.name} by {by.name}"))
                taken.append(art)
        return taken

    def campaign(self, war, year):
        rng, w = self.rng, self.w
        state = self.war_state[war.id]
        A, D = w.civilizations[war.attacker], w.civilizations[war.defender]
        if rng.random() < 0.35:
            A, D = D, A
        near = self.nearest_pair(A, D) if rng.random() >= 0.25 else None
        if near and near[0] <= 324 * self.reach ** 2:
            base, target = w.sites[near[1]], w.sites[near[2]]
            for t in self.civ_sites(D):                 # sometimes another settlement in reach is the prize
                if t.id != target.id and self.sdist2(base, t) <= near[0] * 2.5 and rng.random() < 0.3:
                    target = t
            gen, dgen = self.general(A, year), self.general(D, year)
            total_a = sum(s.population for s in self.civ_sites(A))
            total_d = sum(s.population for s in self.civ_sites(D))
            att = (base.population * 0.6 + 0.15 * total_a) * self.strength(A) * (0.8 + 0.4 * gen.skill) * rng.uniform(0.6, 1.4)
            walls = 1 + 0.35 * target.defenses * (0.5 if "siegecraft" in A.techs else 1.0)
            dfn = (target.population * 0.8 + 0.1 * total_d) * self.strength(D) * walls * (0.8 + 0.4 * dgen.skill) * rng.uniform(0.7, 1.3)
            ratio = att / max(dfn, 1.0)
            figs = [gen.id, dgen.id]
            if ratio < 1.0:
                base.population = int(base.population * rng.uniform(0.8, 0.92))
                e = self.event(year, "battle", f"{gen.name} leads {A.name} against {target.name} and is driven off by "
                               f"{dgen.name}.", A.id, target.id, figs, D.id, war.id)
                state["wins"][D.id] += 1
                dgen.renown += 1
                if rng.random() < 0.12:
                    self.die(gen, year, f"slain before the walls of {target.name}", target.id)
            else:
                state["wins"][A.id] += 1
                gen.renown += 1
                if gen.renown == 3:
                    gen.titles.append(f"the {rng.choice(QUALITY).capitalize()}")
                if ratio > 1.8 and RACE_BY_KEY[A.race].aggression >= 0.6 and rng.random() < 0.45:
                    taken = self.loot(target, A, year, 0.5)
                    e = self.event(year, "razing", f"{gen.name} of {A.name} razes {target.name} of {D.name}"
                                   + (f" and carries off the {taken[0].name}." if taken else "."),
                                   A.id, target.id, figs, D.id, war.id, taken[0].id if taken else None)
                    self.ruin(target, year, "razed", f"razed by {A.name} in {war.name}")
                elif ratio > 1.25:
                    e = self.conquer(target, A, D, year, war, gen)
                else:
                    target.population = int(target.population * rng.uniform(0.7, 0.85))
                    tribute = min(D.wealth, 5 + D.wealth // 4)
                    D.wealth -= tribute
                    A.wealth += tribute
                    taken = self.loot(target, A, year, 0.35)
                    e = self.event(year, "pillage", f"{gen.name} of {A.name} sacks {target.name}"
                                   + (f" and carries off the {taken[0].name}." if taken else "."),
                                   A.id, target.id, figs, D.id, war.id, taken[0].id if taken else None)
            war.battles.append(e.id)
        if war.end is not None:
            return
        A, D = w.civilizations[war.attacker], w.civilizations[war.defender]
        wa, wd = state["wins"][A.id], state["wins"][D.id]
        if year - war.start >= state["length"] or abs(wa - wd) >= state["margin"]:
            self.end_war(war, year, None if wa == wd else (A if wa > wd else D))

    def end_war(self, war, year, winner, note=""):
        w = self.w
        A, D = w.civilizations[war.attacker], w.civilizations[war.defender]
        war.end = year
        pair = frozenset((A.id, D.id))
        self.truce[pair] = year + self.rng.randint(10, 25)
        if note:
            war.outcome = note
            return
        if winner is None:
            war.outcome = "stalemate"
            text = f"{A.name} and {D.name} end {war.name} with neither the victor."
        else:
            loser = D if winner.id == A.id else A
            tribute = loser.wealth // 3
            loser.wealth -= tribute
            winner.wealth += tribute
            loser.relations[winner.id] = loser.relations.get(winner.id, 0) - 15
            war.outcome = f"victory of {winner.name}"
            self.strain(loser, 0.005, f"defeat in {war.name}")
            text = f"{loser.name} sue for peace and pay tribute to {winner.name}; {war.name} ends."
        self.event(year, "peace", text, A.id, None, [], D.id, war.id)

    def conquer(self, site, by, old, year, war, gen):
        rng, w = self.rng, self.w
        was_capital = old.capital == site.id
        taken = self.loot(site, by, year, 0.7)
        e = self.event(year, "conquest", f"{gen.name} takes {site.name} from {old.name} for {by.name}"
                       + (f" and seizes the {taken[0].name}." if taken else "."),
                       by.id, site.id, [gen.id], old.id, war.id, taken[0].id if taken else None)
        old.sites.remove(site.id)
        by.sites.append(site.id)
        site.civ_id = by.id
        site.owners.append((year, by.id))
        site.population = int(site.population * 0.7)
        if site.kind == "capital":
            site.kind = "town"
        for f in [self.fig(i) for i in self.living[old.id]]:
            if f.site_id == site.id:
                if f.id == old.ruler and rng.random() < 0.5:
                    self.die(f, year, f"slain at the fall of {site.name}", site.id)
                elif old.sites:
                    f.site_id = old.sites[0]
        if was_capital and old.sites and len(old.sites) * 3 <= len(by.sites):
            rest = self.civ_sites(old)
            for s in rest:                              # the remnant yields once the capital is lost
                old.sites.remove(s.id)
                by.sites.append(s.id)
                s.civ_id = by.id
                s.owners.append((year, by.id))
            self.event(year, "annexation", f"With {site.name} lost, the last {len(rest)} settlements of {old.name} "
                       f"swear fealty to {by.name}.", by.id, site.id, [], old.id, war.id)
        if not old.sites:
            self.fall(old, year, f"conquered by {by.name}", site, by)
        elif was_capital:
            self.move_capital(old, year)
            if not self.alive(old.ruler):
                self.succession(old, year)
        return e

    def move_capital(self, civ, year):
        new = max(self.civ_sites(civ), key=lambda s: s.population)
        new.kind, civ.capital = "capital", new.id
        new.defenses = max(new.defenses, 1)
        if self.alive(civ.ruler):
            self.fig(civ.ruler).site_id = new.id
        self.event(year, "capital_moved", f"The court of {civ.name} moves to {new.name}.", civ.id, new.id)
        self.strain(civ, 0.006, "the loss of the old capital")

    def wars(self, civ, year):
        for war in self.w.wars:
            if war.end is None and war.attacker == civ.id:
                self.campaign(war, year)
        if civ.fallen is None and not any(x.end is None and civ.id in (x.attacker, x.defender) for x in self.w.wars):
            self.declare(civ, year)

    # ---------------------------------------------------------------- ruin ----
    def ruin(self, site, year, cause, text):
        rng, w = self.rng, self.w
        civ = w.civilizations[site.civ_id]
        was_capital = civ.capital == site.id
        if site.kind != "ruin":
            site.original_kind = site.kind
        site.ruined, site.kind, site.population, site.ruin_cause = year, "ruin", 0, cause
        site.notes = (site.notes + "; " if site.notes else "") + text
        for rid in list(self.routes_of[site.id]):
            self.close_route(w.trade_routes[rid], year, f"{site.name} fell")
        civ.sites.remove(site.id)
        for art in w.artifacts:
            if art.site_id == site.id and art.holder is None and not art.lost:
                art.lost = True
                art.history.append((year, f"lost in the ruin of {site.name}"))
        if cause in ("razed", "arcane_surge", "eruption"):
            for book in w.books:
                if site.id in book.copies and rng.random() < 0.5:
                    book.copies.remove(site.id)
        for f in [self.fig(i) for i in self.living[civ.id]]:
            if f.site_id == site.id:
                if cause in _SUDDEN and rng.random() < 0.4:
                    self.die(f, year, f"killed when {site.name} fell", site.id)
                elif civ.sites:
                    f.site_id = civ.sites[0]
        if not civ.sites:
            self.fall(civ, year, text, site)
            return
        if was_capital:
            self.move_capital(civ, year)
        if not self.alive(civ.ruler):
            self.succession(civ, year)

    def fall(self, civ, year, cause, site, victor=None):
        w = self.w
        civ.fallen, civ.fall_cause = year, cause
        self.event(year, "fall", f"{civ.name} are no more: {cause}.", civ.id, site.id, other=victor.id if victor else None,
                   cause=cause)
        if civ.dynasty is not None:
            w.dynasties[civ.dynasty].ended, w.dynasties[civ.dynasty].end_cause = year, f"the fall of {civ.name}"
        mine = set(self.living[civ.id])
        for art in w.artifacts:
            if art.holder is not None and self.fig(art.holder).civ_id == civ.id:
                if victor:
                    art.holder = victor.ruler
                    art.history.append((year, f"seized by {victor.name} at the fall of {civ.name}"))
                else:
                    art.holder, art.site_id, art.lost = None, site.id, True
                    art.history.append((year, f"lost in the ruin of {site.name}"))
        for fid in mine:
            self.fig(fid).titles.append("exile")
        self.living[civ.id] = []
        for war in w.wars:
            if war.end is None and civ.id in (war.attacker, war.defender):
                other = w.civilizations[war.defender if war.attacker == civ.id else war.attacker]
                self.end_war(war, year, None, f"{civ.name} fell; victory of {other.name}" if victor else f"{civ.name} fell")

    # -------------------------------------------------------------- unrest ----
    def successor(self, parent, sites, year, leader):
        """A new realm of the same people on part of the old one's land."""
        rng, w = self.rng, self.w
        race, cul, lang = RACE_BY_KEY[parent.race], self.culture(parent), self.lang(parent)
        word, meaning = lang.compound(rng.choice(QUALITY), rng.choice(("oath", "crown", "hearth", "home", "star", "hand")))
        faiths = [s.religion for s in sites]
        civ = Civilization(len(w.civilizations), f"The {word} {race.name}", parent.race, year, meaning=meaning,
                           origin=parent.origin, language=parent.language, government=parent.government,
                           ruler_title=parent.ruler_title, religion=max(sorted(set(faiths)), key=faiths.count),
                           domains=list(parent.domains), techs=list(parent.techs), chances=dict(parent.chances))
        civ.chances["collapse"] = 0.0
        w.civilizations.append(civ)
        self.living[civ.id], self.written[civ.id] = [], set(self.written[parent.id])
        for s in sites:
            parent.sites.remove(s.id)
            civ.sites.append(s.id)
            s.civ_id = civ.id
            s.owners.append((year, civ.id))
        cap = max(sites, key=lambda s: s.population)
        cap.kind, cap.defenses, civ.capital = "capital", max(1, cap.defenses), cap.id
        if leader is None or leader.died is not None:
            leader = self.new_figure(parent, "general", year, rng.randint(cul.adult + 5, cul.adult + cul.lifespan // 3), cap.id)
        leader.site_id = cap.id
        for f in [self.fig(i) for i in self.living[parent.id]]:
            if f.id == leader.id or (f.site_id in civ.sites and f.id != parent.ruler):
                self.living[parent.id].remove(f.id)
                self.living[civ.id].append(f.id)
                f.civ_id = civ.id
        leader.role, leader.dynasty_id = "ruler", None
        leader.titles.append(f"{cul.ruler_title} of {civ.name}")
        civ.ruler, civ.rulers = leader.id, [leader.id]
        self.first_opinions(civ)
        civ.relations[parent.id] = parent.relations[civ.id] = -25
        return civ, leader, cap

    def unrest(self, civ, year):
        rng, w, cul = self.rng, self.w, self.culture(civ)
        if year - civ.founded <= 60 or len(civ.sites) < 3 or rng.random() >= civ.chances.get("collapse", 0.0):
            return
        civ.chances["collapse"] = 0.0
        reason = self.strain_reason.get(civ.id, "years of misrule")
        sites, cap = self.civ_sites(civ), self.capital(civ)
        rebel = max((s for s in sites if s.id != cap.id), key=lambda s: s.population)
        far = [s for s in sites if s.id != cap.id and self.sdist2(s, rebel) <= self.sdist2(s, cap)]
        near = [s for s in sites if s.id == cap.id or self.sdist2(s, rebel) > self.sdist2(s, cap)]
        pool = [f for f in map(self.fig, self.living[civ.id]) if f.role in ("general", "noble", "heir")
                and year - f.born >= cul.adult]
        leader = max(pool, key=lambda f: f.skill) if pool else None
        for s in sites:
            s.population = int(s.population * rng.uniform(0.85, 0.95))
        small = sorted((s for s in sites if s.id not in (cap.id, rebel.id)), key=lambda s: s.population)
        for s in small[:rng.randint(0, 2)] if len(sites) > 4 else ():
            self.event(year, "razing", f"{s.name} is sacked and burned as {civ.name} turn on each other.", civ.id, s.id,
                       cause=reason)
            self.ruin(s, year, "razed", f"sacked in the civil war of {year}")
            far, near = [t for t in far if t.id != s.id], [t for t in near if t.id != s.id]
        if rng.random() < 0.5:
            b, lead, bcap = self.successor(civ, far, year, leader)
            self.event(year, "secession", f"After {reason}, {bcap.name} and {len(far) - 1} other settlements break from "
                       f"{civ.name} and form {b.name} under {lead.name}.", b.id, bcap.id, [lead.id], civ.id, cause=reason)
            if cul.government in HEREDITARY:
                self.new_dynasty(b, lead, year)
            return
        ruler = self.fig(civ.ruler)
        self.event(year, "collapse", f"After {reason}, {civ.name} break apart in civil war.", civ.id, cap.id, [ruler.id],
                   cause=reason)
        self.die(ruler, year, "slain in the civil war", cap.id)
        heirs = []
        for part in (far, near):
            b, lead, bcap = self.successor(civ, part, year, leader if part is far else None)
            heirs.append((b, lead))
            self.event(year, "successor_state", f"{lead.name} is raised as {cul.ruler_title} of {b.name} in {bcap.name}.",
                       b.id, bcap.id, [lead.id], civ.id)
        for art in w.artifacts:
            if art.holder == ruler.id:
                art.holder = heirs[1][1].id
                art.history.append((year, f"taken up by {heirs[1][1].name} of {heirs[1][0].name}"))
        heirs[0][0].relations[heirs[1][0].id] = heirs[1][0].relations[heirs[0][0].id] = -25
        self.fall(civ, year, f"broke apart in civil war after {reason}", cap)
        if cul.government in HEREDITARY:
            for b, lead in heirs:
                self.new_dynasty(b, lead, year)

    # ----------------------------------------------------------- disasters ----
    def hit(self, site, year, loss, cause=None, text=""):
        """Population loss; a small settlement that is emptied becomes a ruin."""
        site.population = int(site.population * (1 - loss))
        civ = self.w.civilizations[site.civ_id]
        if cause and site.population < 25 and civ.capital != site.id:
            self.ruin(site, year, cause, text)

    def disasters(self, civ, year):
        rng, w, cul = self.rng, self.w, self.culture(civ)
        ch = civ.chances
        routes = sum(len(self.routes_of[s]) for s in civ.sites)
        if rng.random() < ch["plague"] * (1 + 0.2 * routes ** 0.5):
            sites = self.civ_sites(civ)
            start = rng.choices(sites, [1 + len(self.routes_of[s.id]) for s in sites])[0]
            name = f"The {self.lang(civ).word(rng).capitalize()} {rng.choice(_AILMENT)}"
            sick, frontier = [start.id], [start.id]
            while frontier and len(sick) < 12:
                sid = frontier.pop(0)
                for rid in self.routes_of[sid]:
                    r = w.trade_routes[rid]
                    other = r.b if r.a == sid else r.a
                    if other not in sick and rng.random() < 0.6:
                        sick.append(other)
                        frontier.append(other)
            far = ("" if len(sick) == 1 else " and travels the trade roads to one other settlement" if len(sick) == 2
                   else f" and travels the trade roads to {len(sick) - 1} other settlements")
            self.event(year, "plague", f"{name} breaks out in {start.name}{far}.", civ.id, start.id,
                       cause="carried by traders" if routes else "")
            ch["plague"] *= 0.7
            self.strain(civ, 0.002, "t" + name[1:])
            for sid in sick:
                s = w.sites[sid]
                if s.ruined is not None:
                    continue
                owner = w.civilizations[s.civ_id]
                for f in [self.fig(i) for i in self.living[owner.id]]:
                    if f.site_id == sid and rng.random() < 0.12:
                        self.die(f, year, "t" + name[1:])
                if owner.fallen is None and not self.alive(owner.ruler):
                    self.succession(owner, year)
                self.hit(s, year, rng.uniform(0.15, 0.45) * owner.chances["plague_deaths"], "plague", f"emptied by t{name[1:]}")
        if civ.fallen is None and rng.random() < ch["famine"]:
            focus = w.sites[rng.choice(civ.sites)]
            why = rng.choice(("three dry summers", "a year without summer", "blight in the fields", "locusts"))
            self.event(year, "famine", f"Famine strikes the lands around {focus.name} after {why}.", civ.id, focus.id, cause=why)
            self.strain(civ, 0.002, f"the famine of {year}")
            for s in self.civ_sites(civ):
                if self.sdist2(s, focus) <= 64:
                    self.hit(s, year, rng.uniform(0.1, 0.25), "famine", f"abandoned in the famine of {year}")
        calamity = ch["calamity"] * ch["calamity_ward"]
        if civ.fallen is None and year - civ.founded > 25 and rng.random() < calamity:
            hot = [s for s in self.civ_sites(civ) if self.flux[s.y][s.x] > 45]
            if hot:
                s = rng.choices(hot, [self.flux[t.y][t.x] for t in hot])[0]
                works = "spirit engines" if "ley_engines" in civ.techs else "vein taps"
                severity = rng.random() * self.flux[s.y][s.x] / 100 * (1.6 if "ley_engines" in civ.techs else 1.0)
                ch["calamity"] *= 0.6
                ch["warding_urge"] = 3.0
                if severity > 0.45:
                    self.event(year, "calamity", f"The {works} of {s.name} tear free; a surge of wild magic destroys the "
                               f"{s.kind}.", civ.id, s.id, cause=f"the {works} drew too deep")
                    self.ruin(s, year, "arcane_surge", f"destroyed by an arcane surge from its own {works}")
                else:
                    self.event(year, "surge", f"The {works} of {s.name} falter and wild magic scars the {s.kind}.",
                               civ.id, s.id, cause=f"the {works} drew too deep")
                    self.hit(s, year, rng.uniform(0.1, 0.3))
        if civ.fallen is None and rng.random() < 0.007:
            shaky = [s for s in self.civ_sites(civ) if self.stress[s.y][s.x] >= self.stress_high]
            if shaky:
                s = rng.choice(shaky)
                s.defenses = max(0, s.defenses - 1)
                self.event(year, "earthquake", f"The earth shakes under {s.name}.", civ.id, s.id)
                if cul.architecture in ("hall", "warren", "tower") and civ.capital != s.id and rng.random() < 0.25:
                    self.ruin(s, year, "earthquake", "brought down by an earthquake")
                else:
                    self.hit(s, year, 0.15)
        if civ.fallen is None and rng.random() < 0.007:
            wet = [s for s in self.civ_sites(civ) if self.river[s.y][s.x] or self.coastal(s.x, s.y)]
            if wet:
                s = rng.choice(wet)
                self.event(year, "flood", f"{'The river' if self.river[s.y][s.x] else 'The sea'} floods {s.name}.", civ.id, s.id)
                if civ.capital != s.id and s.population < 400 and rng.random() < 0.3:
                    self.ruin(s, year, "flood", "drowned by a flood and never rebuilt")
                else:
                    self.hit(s, year, 0.12)
        if civ.fallen is None and rng.random() < 0.007:
            wild = [s for s in self.civ_sites(civ) if self.sav[s.y][s.x] > 55]
            if wild:
                s = rng.choice(wild)
                self.event(year, "beast_attack", f"Beasts from the wilds fall upon {s.name}.", civ.id, s.id)
                if civ.capital != s.id and s.population < 300 and rng.random() < 0.35:
                    self.ruin(s, year, "beast", "overrun by beasts from the wilds")
                else:
                    self.hit(s, year, 0.1)
        if civ.fallen is None:
            for s in self.civ_sites(civ):
                if s.population < 20 and civ.capital != s.id:
                    self.ruin(s, year, "abandoned", "abandoned by its last dwellers")

    def eruptions(self, year):
        rng, w = self.rng, self.w
        for v in w.volcanoes:
            if rng.random() >= 0.003:
                continue
            near = [s for s in w.sites if s.ruined is None and s.civ_id is not None and self.dist2(s.x, s.y, v.x, v.y) <= 4]
            if not near:
                continue
            self.event(year, "eruption", f"{v.name} erupts above {near[0].name}.", near[0].civ_id, near[0].id)
            for s in near:
                if self.dist2(s.x, s.y, v.x, v.y) <= 2 and rng.random() < 0.6:
                    self.ruin(s, year, "eruption", f"buried by the eruption of {v.name}")
                else:
                    self.hit(s, year, 0.4)

    # ================================================================= run ====
    def run(self):
        w = self.w
        self.precursors()
        plan = self.plan_foundings()
        steps = (self.grow, self.people, self.discover, self.expand, self.trade, self.faith, self.works,
                 self.wars, self.disasters, self.unrest)
        for year in range(1, self.cfg.history_years + 1):
            for race in plan.get(year, ()):
                self.found(race, year)
            self.eruptions(year)
            for civ in list(w.civilizations):
                for step in steps:
                    if civ.fallen is None:
                        step(civ, year)
        if w.civilizations and all(c.fallen is not None for c in w.civilizations):
            # no world without a living people: the survivors of the last realm gather once more
            last = max(w.civilizations, key=lambda c: (c.fallen, c.id))
            self.found(RACE_BY_KEY[last.race], self.cfg.history_years)
        for civ in w.civilizations:
            civ.population = sum(w.sites[s].population for s in civ.sites)
        for s in w.sites:
            if s.ruined is None and s.religion is not None:
                w.religions[s.religion].sites += 1
        for book in w.books:
            book.destroyed = not book.copies
            book.lost = not any(w.sites[c].ruined is None for c in book.copies)


def run(world: World) -> None:
    Simulation(world).run()
