"""The pictures of the retro look: sprites from one sheet, ground textures and small icons made by code.

    art.creature("wolf", 32)            # a surface of 32 x 32 pixels, or None for a species without a picture
    art.figure(("elf", "female", "mage"), 96)
    art.ground(ground, 0, 0)            # a chunk from above, 16 pixels per voxel column

Everything is drawn once and kept. ``art/sprites.png`` comes from ``tools/build_art.py``; see ``art/CREDITS.md``.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pygame

from worldgen.data import materials as M
from worldgen.data.aspects import BY_ASPECT
from worldgen.rpg.beasts import AGES
from worldgen.rpg.items import ITEM_BY_KEY

from . import beasts, brush, folk
from . import yaoguai                      # also adds its pictures to beasts.KINDS

FOLDER = Path(__file__).parent / "art"
TILE = 16                           # pixels per voxel column in the textures
_FIELD = 128                        # a texture repeats after this many pixels
_MAX_KEPT = 3000

_sheet: pygame.Surface | None = None
_place: dict[str, pygame.Rect] = {}
_kept: dict[tuple, pygame.Surface | None] = {}


def _open() -> None:
    global _sheet
    index = json.loads((FOLDER / "sprites.json").read_text(encoding="utf-8"))
    n, columns = index["size"], index["columns"]
    _sheet = pygame.image.load(FOLDER / "sprites.png").convert_alpha()
    _place.update((name, pygame.Rect(k % columns * n, k // columns * n, n, n)) for k, name in enumerate(index["names"]))


def _keep(key: tuple, make) -> pygame.Surface | None:
    if key not in _kept:
        if len(_kept) > _MAX_KEPT:
            _kept.clear()
        _kept[key] = make()
    return _kept[key]


def fit(image: pygame.Surface, size: int) -> pygame.Surface:
    """Hard pixels when it grows, a soft reduction when it shrinks."""
    if size == image.get_width():
        return image
    scale = pygame.transform.scale if size > image.get_width() else pygame.transform.smoothscale
    return scale(image, (size, size))


def has(name: str) -> bool:
    if _sheet is None:
        _open()
    return name in _place


def sprite(name: str, size: int = 32, tint: tuple | None = None, flip: bool = False) -> pygame.Surface | None:
    """A picture of the sheet by its name, such as "thing/chest"."""
    if not has(name):
        return None

    def make():
        image = _sheet.subsurface(_place[name])
        if INK:
            if name in _GROWS:
                return pygame.transform.flip(plant_picture(name[6:], size, 0, tint), flip, False)
            if name[:6] == "thing/" and name[6:] in brush.THINGS:
                return brush.thing(name[6:], size)
            if name[:9] == "creature/" and beasts.painted(name[9:]):
                return pygame.transform.flip(beasts.beast(name[9:], size), flip, False)
            return brush.brushed(pygame.transform.flip(image, flip, False), size, tint)
        if tint is not None:
            image = image.copy()
            image.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
        return fit(pygame.transform.flip(image, True, False) if flip else image, size)
    return _keep((name, size, tint, flip), make)


def _raw(name: str) -> pygame.Surface | None:
    """A picture as it is on the sheet, in any look."""
    return _sheet.subsurface(_place[name]) if has(name) else None


def plant_picture(shape: str, size: int, seed: int = 0, tint: tuple | None = None) -> pygame.Surface:
    """A plant in the ink look; ``seed`` picks one of a few ways it can grow."""
    colour = brush.pale(tint, 0.5, 0.62) if tint is not None else None
    return _keep(("plant", shape, size, seed % 4, colour), lambda: brush.plant(shape, size, colour, seed % 4))


def creature(species: str, size: int = 32, flip: bool = False, aspect: str = "") -> pygame.Surface | None:
    """The picture of a species; one with an aspect (``worldgen.data.aspects``) is painted with its signs in the
    ink look and washed with its colour in the other."""
    plain = sprite(f"creature/{species}", size, None, flip)
    if plain is None or not aspect:
        return plain

    def wash():
        if INK and beasts.painted(species):
            return pygame.transform.flip(yaoguai.variant(species, size, aspect), flip, False)
        image = plain.copy()
        image.fill(BY_ASPECT[aspect].tint, special_flags=pygame.BLEND_RGB_MULT)
        return image
    return _keep(("aspect", species, size, flip, aspect), wash)


def item_name(key: str, kind: str, name: str = "") -> str:
    """Which picture an item has: its own, that of the part a trophy is, or that of its kind. Enchanted ("_plus2")
    and crafted pieces ("long_sword~m3~q2") look like the plain one."""
    base = ITEM_BY_KEY[key].base if key.startswith("fate_") else key.split("~")[0].split("_plus")[0]
    base = {"torch": "fire_stix", "glowstone": "sun_or_void", "magic_lantern": "part_ember"}.get(base, "part_heart" if base.startswith("heart_blood_") else base)
    if has(f"item/{base}"):
        return f"item/{base}"
    if kind == "bag" and has(f"item/bag_{ITEM_BY_KEY[key].holds}"):
        return f"item/bag_{ITEM_BY_KEY[key].holds}"
    if kind == "trophy":
        words = name.lower().split()
        for part in ("_".join(words[-2:]), words[-1] if words else ""):
            if has(f"item/part_{part}"):
                return f"item/part_{part}"
    return f"item/kind_{kind}" if has(f"item/kind_{kind}") else "item/kind_misc"


def item(key: str, kind: str, name: str = "", size: int = 32) -> pygame.Surface:
    return sprite(item_name(key, kind, name), size)


# the pixel art has no pictures of its own for the peoples of the bloodlines
PIXEL_PEOPLE = {"half_dwarf": "dwarf", "half_elf": "elf", "half_yao": "human", "yao": "dracon", "yao:fox": "dane", "yao:wolf": "rawulf",
                "yao:tiger": "felpurr", "yao:peng": "helazoid", "yao:phoenix": "helazoid", "yao:crow": "helazoid", "yao:crane": "helazoid",
                "yao:tortoise": "lizardman", "yao:ape": "hobbit"}


# spirit beasts by age: young, grown, ancient; a pair is a species with an aspect
SPIRIT_BEASTS = {"dragon": ("drake_hatchling", "dragon_puppy", "dragon"), "phoenix": (("parrot", "flame"), ("picus", "flame"), ("picus", "flame")),
                 "tiger": ("tiger", "tiger", "giant_tiger"), "tortoise": ("desert_tortoise", "desert_tortoise", "stone_basilisk"),
                 "qilin": ("unicorn",) * 3, "peng": ("eagle", "eagle", "roc"), "fox": ("fox", "fox", "arctic_fox"),
                 "crow": ("raven", ("raven", "flame"), ("raven", "flame")), "wolf": ("wolf", "giant_wolf", "ice_wolf"),
                 "serpent": ("python", "python", "wyvern"), "ape": ("capuchin", "gorilla", "gorilla"), "crane": ("heron",) * 3}


def figure(look: tuple, size: int = 32, bust: bool = False) -> pygame.Surface | None:
    """A member of the party: (race, sex, profession). Skin, clothes, hair, then hat and hands.

    ``bust`` asks for head and shoulders only; the pixel art always shows the whole figure."""
    who, sex, cls = look
    if who.startswith("beast:"):
        species = SPIRIT_BEASTS[who[6:]][AGES.index(cls)]
        return creature(species, size) if isinstance(species, str) else creature(species[0], size, aspect=species[1])
    race = PIXEL_PEOPLE.get(who) or PIXEL_PEOPLE.get(who.partition(":")[0], who)
    s = "f" if str(sex).startswith("f") else "m"
    if not has(f"skin/{race}_{s}"):
        return None

    def make():
        painted = folk.figure(who, s == "f", cls, size, bust) if INK else None
        if painted is not None:
            return painted
        out = pygame.Surface((32, 32), pygame.SRCALPHA)
        bare = has(f"hair/{race}") and race != "mook" or race in ("trang", "rapax")       # no hat fits over those ears
        for name in (f"skin/{race}_{s}", f"clothes/{cls}", f"hair/{race}_{s}", f"hair/{race}", "" if bare else f"hat/{cls}", f"hands/{cls}"):
            layer = _raw(name)
            if layer is not None:
                out.blit(layer, (0, 0))
        return brush.brushed(out, size) if INK else fit(out, size)
    return _keep(("figure", look, size, bust), make)


def outline(image: pygame.Surface, colour: tuple = (255, 224, 120)) -> pygame.Surface:
    """The shape of a picture in one colour, to lay a rim around it."""
    if INK and colour == (255, 224, 120):
        colour = (255, 255, 255)                            # bare paper around a figure sets it off
    return _keep(("outline", id(image), colour),
                 lambda: pygame.mask.from_surface(image).to_surface(setcolor=(*colour, 255), unsetcolor=(0, 0, 0, 0)))


# --------------------------------------------------------------- plants ----
_TREES = {"tree_conifer": "pine spruce larch cedar bald_cypress highwood", "tree_palm": "date_palm banana cacao kapok",
          "tree_dead": "gallows_oak glumprong", "tree_gold": "ginkgo acacia baobab maple", "tree_wet": "willow mangrove_tree",
          "tree_pale": "birch silverbark feather_tree aetherwood olive", "tree_cactus": "saguaro",
          "tree_broad2": "beech alder ash rubber_tree apple"}
_TREE_OF = {species: tree for tree, names in _TREES.items() for species in names.split()}
_REEDS = frozenset("reed cattail wild_wheat rope_reed hemp longland_grass cave_wheat bamboo".split())
_BLOOMS = frozenset("wild_flax edelweiss aether_bloom ghost_orchid moon_lily bog_cotton valley_herb aloe mana_root cotton".split())
_FUNGUS_COLOUR = {"tower_cap": (244, 236, 220), "fungiwood": (226, 196, 110), "goblin_cap": (216, 92, 84), "spore_tree": (150, 206, 180),
                  "tunnel_tube": (206, 120, 200), "nether_cap": (120, 150, 236), "blood_thorn": (200, 64, 60),
                  "black_cap": (112, 104, 124), "aether_cap": (170, 130, 250)}


def _hash(word: str) -> int:
    return sum((i + 7) * ord(ch) for i, ch in enumerate(word))


def plant(p, size: int = 32) -> pygame.Surface | None:
    flip = bool((p.x * 7 + p.y * 13) & 4)
    h = _hash(p.species)
    if INK:
        return _ink_plant(p, size, h)
    if p.kind == "tree":
        return sprite("thing/" + _TREE_OF.get(p.species, "tree_broad"), size, None, flip)
    if p.kind == "fungus_tree":
        return sprite("thing/tree_fungus", size, _FUNGUS_COLOUR.get(p.species, (220, 200, 230)), flip)
    if p.species in _REEDS:
        return sprite("thing/reed", size, None, flip)
    if p.species in _BLOOMS:
        return sprite("thing/flower", size, (255 - h % 90, 255 - h // 3 % 110, 255 - h // 7 % 60), flip)
    if p.kind == "shrub":
        return sprite("thing/shrub" if h % 2 else "thing/shrub2", size, (255, 255 - h % 60, 255 - h % 100), flip)
    return sprite({"moss": "thing/moss", "fungus": "thing/fungus"}.get(p.kind, "thing/herb"), size, None, flip)


_PINES, _BLOSSOMS = frozenset(("pine", "cedar")), frozenset(("apple", "cherry", "almond", "peach"))


def _ink_plant(p, size: int, h: int) -> pygame.Surface:
    seed, tint = (p.x * 7 + p.y * 13) % 4, None
    if p.kind == "tree":
        shape = "pine" if p.species in _PINES else "tree_blossom" if p.species in _BLOSSOMS else _TREE_OF.get(p.species, "tree_broad")
    elif p.kind == "fungus_tree":
        shape, tint = "tree_fungus", _FUNGUS_COLOUR.get(p.species, (220, 200, 230))
    elif p.species in _REEDS:
        shape = "reed"
    elif p.species in _BLOOMS:
        shape, tint = "flower", ((206, 132, 150), (150, 140, 206), (220, 180, 90), (140, 176, 206))[h % 4]
    else:
        shape = ("shrub" if h % 2 else "shrub2") if p.kind == "shrub" else p.kind if p.kind in ("moss", "fungus") else "herb"
    return plant_picture(shape, size, seed, tint)


# -------------------------------------------------------------- textures ----
def _noise(rng, cells: int, n: int = _FIELD) -> np.ndarray:
    """Smooth noise from 0 to 1 that repeats after ``n`` pixels, with ``cells`` waves in 64 pixels."""
    cells = cells * n // 64
    grid = rng.random((cells, cells), np.float32)
    at = np.arange(n, dtype=np.float32) * cells / n
    i, f = at.astype(int), at % 1
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    rows = grid[i] * (1 - f)[:, None] + grid[j] * f[:, None]
    return rows[:, i] * (1 - f) + rows[:, j] * f


def _cells(rng, count: int, n: int = _FIELD) -> tuple[np.ndarray, np.ndarray]:
    """Pebbles: for each pixel the number of the nearest point, and how close it is to the seam (0 at the seam)."""
    pts = rng.random((count * n * n // 4096, 2)) * n
    g = np.arange(n) + 0.5
    d = [np.minimum(abs(g[:, None] - pts[:, k]), n - abs(g[:, None] - pts[:, k])) for k in (0, 1)]
    dist = np.sqrt((d[0][:, None, :] ** 2 + d[1][None, :, :] ** 2).astype(np.float32))
    near = np.partition(dist, 1, axis=2)
    return dist.argmin(axis=2), near[:, :, 1] - near[:, :, 0]


def _steps(v: np.ndarray, levels: int) -> np.ndarray:
    """Few tones instead of a gradient: this is what makes it look like pixel art."""
    return np.floor(np.clip(v, 0, 0.999) * levels) / (levels - 1)


def _blades(rng, field: np.ndarray, count: int, light: float, dark: float) -> None:
    n = len(field)
    for x, y in rng.integers(0, n, (count, 2)):
        field[x, y] *= light
        field[x, (y + 1) % n] *= light * 0.96
        field[(x + 1) % n, (y + 1) % n] *= dark


INK = False                         # paint everything with the brush instead, see ``brush.py`` and ``ink.py``


def set_ink(on: bool) -> None:
    """Switch all pictures between the pixel art and the ink look."""
    global INK, _block
    if on != INK:
        INK, _block = on, None
        _made.clear()
        _kept.clear()


def texture(colour: tuple, style: str, seed: int = 0) -> np.ndarray:
    """A square of ``_FIELD`` pixels ([x, y, rgb]) that repeats without a seam."""
    if INK:
        from . import ink
        return ink.texture(colour, style)
    rng = np.random.default_rng(seed * 7919 + _hash(style))
    n = _FIELD
    base = np.array(colour, np.float32)
    tone = 0.90 + 0.20 * _steps(0.65 * _noise(rng, 8) + 0.35 * rng.random((n, n), np.float32), 4)
    extra = None
    if style == "grass":
        tone = 0.88 + 0.22 * _steps(0.8 * _noise(rng, 8) + 0.2 * rng.random((n, n), np.float32), 4)
        _blades(rng, tone, 920, 1.20, 0.86)
    elif style == "sand":
        wave = np.sin((np.arange(n)[None, :] + 3.0 * _noise(rng, 4) * 4) * 2 * np.pi / 8)
        tone = 0.96 + 0.05 * np.sign(wave) * (_noise(rng, 6) > 0.45) + 0.06 * (rng.random((n, n)) > 0.92) - 0.06 * (rng.random((n, n)) > 0.95)
    elif style in ("pebble", "cobble"):
        which, seam = _cells(rng, 90 if style == "pebble" else 44)
        tone = 0.86 + 0.26 * rng.random(int(which.max()) + 1, np.float32)[which]
        tone = np.where(seam < 1.1, 0.62, tone)
        tone = np.where((np.roll(seam, (1, 1), (0, 1)) < 1.1) & (seam >= 1.1), tone * 1.16, tone)
    elif style in ("rock", "ore", "gem", "arcane"):
        which, seam = _cells(rng, 14)
        tone = 0.88 + 0.18 * rng.random(int(which.max()) + 1, np.float32)[which] + 0.08 * _steps(_noise(rng, 16), 3) - 0.03
        crack = (seam < 0.9) & (_noise(rng, 8) > 0.35)
        tone = np.where(crack, tone * 0.80, tone)
        tone = np.where(np.roll(crack, (1, 1), (0, 1)) & ~crack, tone * 1.12, tone)
        if style != "rock":
            vein = _noise(rng, 10)
            spot = (vein > 0.60) & (rng.random((n, n)) > 0.35)
            extra = spot, base * (1.15 if style == "ore" else 1.3)
            base = np.array((112, 108, 108) if style != "arcane" else (78, 70, 96), np.float32)
    elif style == "layered":
        band = np.sin((np.arange(n)[None, :] + 5 * _noise(rng, 4)) * 2 * np.pi / 16)
        tone = 0.96 + 0.07 * np.round(band) + 0.08 * _steps(_noise(rng, 16), 3)
    elif style == "water":
        wave = _noise(rng, 8) + 0.5 * np.sin((np.arange(n)[None, :] + 6 * _noise(rng, 4)) * 2 * np.pi / 16)
        tone = 0.94 + 0.08 * _steps(_noise(rng, 6), 3) + 0.22 * ((wave > 0.88) & (wave < 1.04))
    elif style == "snow":
        tone = 0.94 + 0.05 * _steps(0.8 * _noise(rng, 6) + 0.2 * rng.random((n, n), np.float32), 4) + 0.05 * (rng.random((n, n)) > 0.985)
    elif style == "ice":
        which, seam = _cells(rng, 9)
        tone = 0.95 + 0.07 * _steps(_noise(rng, 8), 3) + 0.05 * (np.indices((n, n)).sum(0) % 16 < 2)
        tone = np.where(seam < 0.8, 0.84, tone)
    elif style == "lava":
        which, seam = _cells(rng, 20)
        tone = 0.42 + 0.16 * _noise(rng, 16)
        extra = seam < 2.4, np.array((255, 190, 60), np.float32)
        glow = seam < 4.4
        tone = np.where(glow, 1.0, tone)
    elif style == "plank":
        y = np.arange(n)
        tone = 0.94 + 0.10 * _steps(_noise(rng, 16), 3) - 0.30 * (y % 8 == 7)[None, :] + 0.08 * (y % 8 == 0)[None, :]
    out = base * np.asarray(tone, np.float32)[..., None]
    if extra is not None:
        out[extra[0]] = extra[1]
    return np.clip(out, 0, 255).astype(np.uint8)


_STYLE = {"loam": "grass", "peat": "grass", "sand": "sand", "gravel": "pebble", "volcanic_ash": "sand", "frozen_soil": "ice",
          "slate": "layered", "schist": "layered", "gneiss": "layered", "shale": "layered", "sandstone": "layered", "magma": "lava"}
_CLASS_STYLE = {M.ORE: "ore", M.GEM: "gem", M.ARCANE: "arcane", M.SOIL: "earth"}
# the plain map paints stone by its class, which would give every mountain the same tan
_STONE = {"siltstone": (150, 138, 106), "mudstone": (124, 104, 84), "shale": (94, 98, 110), "claystone": (158, 114, 92),
          "dolomite": (172, 168, 164), "conglomerate": (138, 120, 106), "chert": (118, 108, 104), "rock_salt": (226, 206, 200),
          "andesite": (120, 118, 124), "rhyolite": (174, 138, 132), "dacite": (144, 142, 134), "slate": (88, 98, 118),
          "phyllite": (108, 114, 130), "schist": (112, 124, 110), "gneiss": (142, 132, 140), "quartzite": (206, 196, 192),
          "granite": (170, 140, 134), "diorite": (152, 152, 158), "gabbro": (84, 94, 94)}
WATER, DEEP, ICE, SNOW, STONES, MID, POOL, MIRE = (M.MAX_ID + k for k in range(1, 9))
_block: np.ndarray | None = None
_made: set[int] = set()


def textures(wanted) -> np.ndarray:
    """[material id or WATER, DEEP, ICE and so on][x, y][rgb]; only the ``wanted`` ones are sure to be there."""
    global _block
    if _block is None:
        _block = np.zeros((M.MAX_ID + 9, _FIELD, _FIELD, 3), np.uint8)
    for k in {int(v) for v in wanted} - _made:
        _block[k] = texture(*_look_of(k), k)
        _made.add(k)
    return _block


def _look_of(k: int) -> tuple[tuple, str]:
    """Colour and style of a material or of WATER, SNOW and so on."""
    from .mapview import _DEEP_COLOUR, _ICE_COLOUR, _PALETTE, _WATER_COLOUR
    if k not in _looks:
        if k > M.MAX_ID:
            _looks[k] = {WATER: (_WATER_COLOUR, "water"), DEEP: (_DEEP_COLOUR, "water"), ICE: (_ICE_COLOUR, "ice"),
                             SNOW: ((232, 240, 248), "snow"), STONES: ((176, 150, 118), "pebble"),
                             MID: (tuple((a + b) // 2 for a, b in zip(_WATER_COLOUR, _DEEP_COLOUR)), "water"),
                             POOL: ((58, 88, 84), "water"), MIRE: ((92, 92, 54), "grass")}[k]
        else:
            m = M.BY_ID[k]
            _looks[k] = _STONE.get(m.key, tuple(int(v) for v in _PALETTE[k])), _STYLE.get(m.key, _CLASS_STYLE.get(m.cls, "rock"))
    return _looks[k]


_looks: dict[int, tuple] = {}


def colour_of(k: int) -> tuple:
    return _look_of(k)[0]


def style_of(k: int) -> str:
    return _look_of(k)[1]


_ragged: tuple | None = None


def _shake(n: int) -> tuple[np.ndarray, np.ndarray]:
    """How far each pixel looks aside for its material, so that borders are ragged and not a staircase."""
    global _ragged
    if _ragged is None or len(_ragged[0]) != n:
        rng = np.random.default_rng(11)
        def field():
            v = 0.6 * _noise(rng, 16) + 0.4 * _noise(rng, 32)
            v = np.round((v - v.mean()) / v.std() * 2.6).astype(int)
            return np.tile(v, (n // _FIELD + 1, n // _FIELD + 1))[:n, :n]
        _ragged = field(), field()
    return _ragged


_drifts: np.ndarray | None = None


def drifts(n: int) -> np.ndarray:
    """Patches: values from 0 to 1, evenly spread over the columns of a chunk, high and low ones side by side."""
    global _drifts
    if _drifts is None or len(_drifts) != n:
        rng = np.random.default_rng(23)
        v = 0.94 * _noise(rng, 8, n) + 0.06 * rng.random((n, n), np.float32)
        _drifts = v.ravel().argsort().argsort().reshape(n, n) / v.size          # 0 to 1, evenly spread
    return _drifts


def cover(what: np.ndarray, laid: tuple) -> np.ndarray:
    """Lay snow, loose stones or pools over the dry columns of a chunk, in patches. ``laid``: pairs of what and the
    share it covers, the largest first; the smaller ones lie within it."""
    dry = what <= M.MAX_ID
    for by, share in laid:
        what = np.where((drifts(len(what)) < share) & dry, by, what)
    return what


def columns(g, z_sea: int, laid: tuple = ()) -> np.ndarray:
    """What each column of a chunk shows from above: a material id, WATER, DEEP, ICE, SNOW and so on."""
    depth = z_sea - g.surface.astype(np.float32) + 2.4 * (drifts(len(g.top)) - 0.5)          # no hard line where the deep begins
    what = np.where(g.water, np.where(depth > 5.5, DEEP, np.where(depth > 3, MID, WATER)), g.top.astype(np.int16))
    what = np.where(g.ice, ICE, what)
    return cover(what, laid)


def ground(g, z_sea: int, north: np.ndarray | None = None, west: np.ndarray | None = None, laid: tuple = ()) -> np.ndarray:
    """The ground of a chunk from above, [x, y, rgb]. ``north`` and ``west`` are the heights of the last columns
    of the neighbours on these sides, for the steps along the edge. ``laid``: what lies on it, see ``cover``."""
    s = len(g.top)
    n = s * TILE
    what = columns(g, z_sea, laid)
    at = np.arange(n)
    dx, dy = _shake(n)
    what = what[np.clip(at[:, None] + dx, 0, n - 1) // TILE, np.clip(at[None, :] + dy, 0, n - 1) // TILE]
    out = textures(np.unique(what))[what, (at % _FIELD)[:, None], (at % _FIELD)[None, :]].astype(np.float32)
    wet = (what == WATER) | (what == DEEP) | (what == MID)
    foam = np.zeros_like(wet)
    for axis, step in ((0, 2), (0, -2), (1, 2), (1, -2)):
        foam |= wet & ~np.roll(wet, step, axis)
    foam[:2], foam[-2:], foam[:, :2], foam[:, -2:] = False, False, False, False
    out[foam] = out[foam] * 0.55 + np.array((190, 220, 236)) * 0.45

    h = g.surface.astype(np.int32)
    dry = ~(g.water | g.ice)
    light = np.ones((n, n), np.float32)
    up = lambda mask: np.repeat(np.repeat(mask, TILE, 0), TILE, 1)
    over_n = np.diff(h, axis=1, prepend=h[:, :1] if north is None else north.astype(np.int32)[:, None])       # > 0: higher than the north
    over_w = np.diff(h, axis=0, prepend=h[:1] if west is None else west.astype(np.int32)[None, :])
    row, col = (at % TILE)[None, :], (at % TILE)[:, None]
    # the light comes from the north-west: rims towards it shine, the ground below a step lies in its shadow
    light = np.where(up((over_n > 0) & dry) & (row < 2), 1.22, light)
    light = np.where(up((over_w > 0) & dry) & (col < 2), 1.16, light)
    for mask, across in ((over_n < 0, row), (over_w < 0, col)):
        deep = up(mask & dry)
        light = np.where(deep & (across < 2), light * 0.50, np.where(deep & (across < 6), light * 0.76, light))
    d0, d1 = np.gradient(h.astype(np.float32))
    light *= up(np.clip(1.0 + 0.05 * (d0 + d1), 0.8, 1.2))
    return np.clip(out * light[..., None], 0, 255).astype(np.uint8)


def shadow(size: int) -> pygame.Surface:
    """A soft dark ellipse under whatever stands upright."""
    def make():
        w, h = max(4, size), max(2, size // 3)
        x, y = np.indices((w, h))
        d = ((x + 0.5) / w * 2 - 1) ** 2 + ((y + 0.5) / h * 2 - 1) ** 2
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        if INK:                                             # a thin wash
            out.fill((70, 74, 96))
            pygame.surfarray.pixels_alpha(out)[:] = (brush.step(1 - d, 0, 0.8) * 58).astype(np.uint8)
            return out
        pygame.surfarray.pixels_alpha(out)[:] = (_steps(np.clip(1.15 - d, 0, 1), 4) * 105).astype(np.uint8)
        return out
    return _keep(("shadow", size), make)


def night(size: tuple[int, int], dark: int, reach: int) -> pygame.Surface:
    """The veil of the night, ``dark`` from 0 to 255, thinner around the party's lantern in the middle."""
    def make():
        w, h = size[0] // 4 + 1, size[1] // 4 + 1
        x, y = np.indices((w, h))
        d = np.sqrt((x - w / 2) ** 2 + ((y - h / 2) * 1.35) ** 2) * 4 / reach
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        if INK:                                             # night is a dark wash over the sheet, left thin around the lantern
            out.fill((62, 68, 100))
            veil = dark * 0.98 * (0.10 + 0.90 * brush.step(d, 0.15, 1.15)) * (0.88 + 0.24 * brush.over(4, w, h))
            pygame.surfarray.pixels_alpha(out)[:] = np.clip(veil, 0, 235).astype(np.uint8)
            return pygame.transform.smoothscale(out, (w * 4, h * 4))
        out.fill((8, 10, 30))
        pygame.surfarray.pixels_alpha(out)[:] = (dark * (0.38 + 0.62 * _steps(np.clip(d, 0, 1) ** 1.5, 7))).astype(np.uint8)
        return pygame.transform.scale(out, (w * 4, h * 4))
    return _keep(("night", size, dark, reach), make)


def faded(image: pygame.Surface, alpha: int = 90) -> pygame.Surface:
    """The same picture, see-through."""
    def make():
        out = image.copy()
        out.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
        return out
    return _keep(("faded", id(image), alpha), make)


# -------------------------------------------------------------- buildings ----
_ROOFS: dict[tuple, np.ndarray] = {}


def surface_of(colour: tuple, style: str, w: int, h: int) -> pygame.Surface:
    """A rectangle covered with a texture."""
    key = (colour, style, INK)
    if key not in _ROOFS:
        _ROOFS[key] = _shingles(colour) if style == "shingles" else _masonry(colour) if style == "masonry" else texture(colour, style)
    t = _ROOFS[key]
    return pygame.surfarray.make_surface(np.tile(t, (w // len(t) + 1, h // len(t[0]) + 1, 1))[:w, :h])


def _shingles(colour) -> np.ndarray:
    if INK:
        return texture(colour, "shingles")
    rng = np.random.default_rng(3)
    x, y = np.indices((_FIELD, _FIELD))
    row = y // 4
    tile = (x + (row % 2) * 4) // 8 % 8
    tone = 0.88 + 0.22 * rng.random((8, _FIELD // 4))[tile, row] + 0.12 * (y % 4 == 0) - 0.24 * (y % 4 == 3) - 0.14 * ((x + (row % 2) * 4) % 8 == 7)
    return np.clip(np.array(colour) * tone[..., None], 0, 255).astype(np.uint8)


def _masonry(colour, bw: int = 16, bh: int = 8) -> np.ndarray:
    if INK:
        return texture(colour, "masonry")
    rng = np.random.default_rng(4)
    x, y = np.indices((_FIELD, _FIELD))
    row = y // bh
    u = (x + (row % 2) * bw // 2) % _FIELD
    tone = 0.86 + 0.20 * rng.random((_FIELD // bw, _FIELD // bh))[u // bw, row] + 0.08 * _steps(rng.random((_FIELD, _FIELD)), 3)
    tone = np.where((y % bh == bh - 1) | (u % bw == bw - 1), 0.56, np.where((y % bh == 0) | (u % bw == 0), tone * 1.14, tone))
    return np.clip(np.array(colour) * tone[..., None], 0, 255).astype(np.uint8)


def house(surf: pygame.Surface, box: pygame.Rect, roof: tuple, ruined: bool = False, seed: int = 0) -> None:
    """A house from above and slightly from the south: the roof, and below it the front with door and windows."""
    front = min(TILE + 4, box.h // 2)
    top = pygame.Rect(box.x, box.y, box.w, box.h - front)
    if ruined:
        surf.blit(surface_of((104, 96, 88), "cobble", box.w, box.h), box)
        for edge in ((box.x, box.y, box.w, 5), (box.x, box.y, 5, box.h), (box.right - 5, box.y, 5, box.h), (box.x, box.bottom - 6, box.w * 2 // 3, 6)):
            surf.blit(surface_of((112, 104, 98), "masonry", edge[2], edge[3]), edge)
        return
    pygame.draw.rect(surf, (18, 14, 14), box.inflate(2, 2))
    surf.blit(surface_of(roof, "shingles", top.w, top.h), top)
    ridge = top.y + top.h * 2 // 5
    lit = pygame.Surface((top.w, max(1, ridge - top.y)))         # the far side of the roof turns away from the viewer
    lit.fill((206, 206, 214))
    surf.blit(lit, top, special_flags=pygame.BLEND_RGB_MULT)
    pygame.draw.line(surf, tuple(min(255, int(v * 1.35)) for v in roof), (top.x, ridge), (top.right - 1, ridge), 2)
    pygame.draw.line(surf, tuple(int(v * 0.4) for v in roof), (top.x, top.bottom - 1), (top.right - 1, top.bottom - 1), 2)
    wall = pygame.Rect(box.x + 1, top.bottom, box.w - 2, front)
    surf.blit(surface_of((196, 178, 146), "earth", wall.w, wall.h), wall)
    beam = (92, 62, 40)
    for x in range(wall.x, wall.right, TILE * 2):
        surf.fill(beam, (x, wall.y, 2, wall.h))
    surf.fill(beam, (wall.right - 2, wall.y, 2, wall.h))
    surf.fill((60, 44, 34), (wall.x, wall.y, wall.w, 2))
    if front < 10:
        return
    door = pygame.Rect(0, 0, 10, front - 4)
    door.midbottom = (wall.centerx, wall.bottom)
    for x in range(wall.x + TILE - 4, wall.right - 8, TILE * 2):
        pane = pygame.Rect(x, wall.y + 5, 8, 7)
        if not pane.inflate(4, 0).colliderect(door):
            surf.fill(beam, pane)
            surf.fill((246, 214, 120) if (x // TILE + seed) % 3 else (110, 140, 170), pane.inflate(-2, -2))
    surf.fill((44, 28, 18), door.inflate(2, 0))
    surf.fill((116, 74, 42), door)
    surf.fill((232, 200, 100), (door.right - 3, door.centery, 2, 2))


_GROWS = frozenset("thing/" + name for name in ("fungus", "moss", "herb", "reed", "flower", "shrub", "shrub2", "tree_broad", "tree_broad2", "tree_cactus",
                                                "tree_conifer", "tree_dead", "tree_fungus", "tree_gold", "tree_pale", "tree_palm", "tree_wet"))
SIGNS = {"inn": "item/stamina_potion", "shop_general": "item/gold", "shop_weapons": "item/long_sword", "shop_armor": "item/plate_mail",
         "shop_alchemist": "item/heal_potion", "shop_fletcher": "item/long_bow", "shop_magic": "item/staff_of_healing",
         "temple": "item/holy_talisman", "shop_quarter": "item/gold"}


def sign(role: str, size: int) -> pygame.Surface | None:
    """The board over the door of an inn, a shop or a temple."""
    if role not in SIGNS:
        return None

    def make():
        if INK:
            from . import ink
            return ink.sign(sprite(SIGNS[role]), size)
        out = pygame.Surface((36, 36), pygame.SRCALPHA)
        pygame.draw.rect(out, (28, 18, 12), out.get_rect(), border_radius=5)
        pygame.draw.rect(out, (224, 206, 164), out.get_rect().inflate(-4, -4), border_radius=4)
        out.blit(sprite(SIGNS[role]), (2, 2))
        return fit(out, size)
    return _keep(("sign", role, size), make)
