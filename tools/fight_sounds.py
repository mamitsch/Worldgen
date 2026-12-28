"""What the fights of the Godot game sound like: the recipes for ``build_sounds.py``.

Every effect has some variants, and every variant is laid from layers: ``of(source, at, db, ...)``. A source is a file of game-sfx (``"opengameart/ice-3"``), of
the SFX Kit (``"kit:whooshes/whoosh-slow-hard"``) or of VCSL (``"vcsl:..."``), or a tuple that is made up: ``swish`` is moved air, ``ring`` struck metal,
``pluck`` a bowstring, ``tone`` a gliding note, ``crackle`` many small snaps. ``at`` is its beginning in seconds, ``db`` how loud it is beside the others.

A blow is heard in parts, which the game puts together (``sound/soundscape.gd``): ``swing_*`` or ``shot_*`` is the weapon in the air, ``cut``, ``stab``, ``chop``
and so on what it does, ``on_*`` what it meets, and ``clash_*`` a blow that was turned aside. An iPad lets nothing be heard below some 200 Hz, so nothing may
rest on its bass alone.
"""


def of(source, at: float = 0.0, db: float = 0.0, by: float = 1.0, low: float = 70, high: float = 0, cut: float = 0, rise: float = 0, start: float = 0,
       back: bool = False, drive: float = 0, room: float = 0) -> dict:
    """``by`` how much faster, ``low`` and ``high`` the band that is kept, ``cut`` its length, ``rise`` its fading in, ``start`` where in the file it begins,
    ``back`` backwards, ``drive`` how rough, which also makes bass heard on small speakers, ``room`` how much of a hall."""
    return dict(source=source, at=at, db=db, by=by, low=low, high=high, cut=cut, rise=rise, start=start, back=back, drive=drive, room=room)


def air(seconds: float, first: float, top: float, wide: float = 0.6, peak: float = 0.55, beat: float = 0) -> tuple:
    """Air that something moves: from ``first`` Hz up to ``top`` and back, loudest at ``peak``; ``beat`` flutters a second."""
    return ("swish", seconds, first, top, wide, peak, beat)


OG, IM, RPG, FREE = "opengameart/", "impact-sounds/impact", "rpg-audio/", "freesound/"
STRUCK = "vcsl:Idiophones/Struck Idiophones/"
GLASS = "vcsl:Idiophones/Friction Idiophones/Wine Glasses/Sustains/Slow/"
THUD = "kit:impacts/impact-"


def steel(f: float, long: float = 0.5) -> tuple:
    return ("ring", (f, f * 2.71, f * 2.76, f * 5.2, f * 8.4), long)


def bell(f: float, long: float = 1.2) -> tuple:
    return ("ring", (f, f * 2.0, f * 2.98, f * 4.1), long)


# name: (variants, seconds at most, level)
FIGHT = {
    # ------------------------------------------------ weapons in the air ----
    "swing_dagger": ([[of(air(0.15, 2600, t, 0.5)), of(RPG + "cloth4", 0, -12, by=1.5, low=300)] for t in (6200, 7200, 5400)], 0.3, -4),
    "swing_sword": ([[of(air(0.30, 900, t, 0.55)), of(steel(s, 0.35), 0.10, -17)] for t, s in ((3600, 1500), (4200, 1720), (3100, 1330))], 0.6, -2),
    "swing_axe": ([[of(air(0.40, 350, t, 0.7, 0.65)), of(RPG + "cloth4", 0, -9, low=200)] for t in (1700, 1450, 1950)], 0.6, -1),
    "swing_mace": ([[of(air(0.42, 240, t, 0.6, 0.7)), of("kit:whooshes/whoosh-medium-soft", 0, -6, by=0.8)] for t in (900, 1080, 780)], 0.6, -1),
    "swing_flail": ([[of(OG + f, 0, -5, by=0.75), of(air(0.42, 350, t, 0.5, 0.6), 0.06), of(OG + "chain-4", 0.3, -8, by=0.8)]
                     for f, t in (("chain-2", 1300), ("chain-4", 1500))], 0.7, -1),
    "swing_staff": ([[of(air(0.2, 420, t, 0.3), 0, -3), of(air(0.24, 480, t * 1.25, 0.3), 0.13)] for t in (980, 1150, 860)], 0.6, -1),
    "swing_spear": ([[of(air(0.21, 700, t, 0.45, 0.8)), of(RPG + "clothBelt2", 0, -13, by=1.4, low=400)] for t in (2300, 2700, 2000)], 0.4, -2),
    "swing_fist": ([[of(air(0.15, 380, t, 0.6)), of(RPG + "cloth3", 0, -4, by=1.7, low=250)] for t in (1250, 1500, 1050)], 0.35, -4),
    "swing_kick": ([[of(air(0.27, 280, t, 0.6, 0.65)), of(RPG + "cloth1", 0, -3, by=1.5, low=250)] for t in (1000, 850)], 0.45, -3),
    "shot_bow": ([[of(("pluck", f, 0.22), 0, 0), of(IM + "Wood_light_000", 0, -5, low=300), of(air(0.32, 5200, 3000, 0.4, 0.2), 0.03, -4)]
                  for f in (196, 220, 175)], 0.6, -4),
    "shot_crossbow": ([[of(RPG + "metalLatch", 0, -5, by=0.8), of(IM + f, 0.03, 0, low=150, drive=2), of(("pluck", 310, 0.09), 0.03, -3),
                        of(air(0.22, 6500, 3800, 0.35, 0.15), 0.05, -5)] for f in ("Wood_medium_001", "Wood_medium_003")], 0.5, -2),
    "shot_sling": ([[of(air(0.2, 500, t, 0.4), 0, -8), of(air(0.17, 600, t * 1.2, 0.4), 0.17, -5), of(air(0.14, 700, t * 1.5, 0.4), 0.31, 1),
                     of(OG + "whip-1", 0.43, 0, by=1.15, cut=0.3)] for t in (1300, 1500)], 0.8, -4),
    "shot_throw": ([[of(air(0.36, 1500, t, 0.45, 0.35, b))] for t, b in ((4200, 24), (3600, 19), (4800, 29))], 0.45, -3),
    # ------------------------------------------------- beasts and spirits ----
    "swing_bite": ([[of(OG + r, 0, -3, by=1.5, low=150, cut=0.22), of(IM + "Wood_light_00%d" % k, 0.17, 1, low=500), of(OG + "wood_chop-2", 0.18, -3)]
                    for r, k in (("roar-4", 1), ("roar-5", 3), ("roar-4", 4))], 0.45, -3),
    "swing_claw": ([[of(air(0.12, 1500, t, 0.5), 0.05 * k, -2 * k) for k in range(3)] + [of(RPG + "clothBelt2", 0.03, -3, by=1.3, low=900)]
                    for t in (4200, 5000, 3600)], 0.4, -1),
    "swing_sting": ([[of(FREE + "bee-3", 0, -3, by=1.35, low=250, cut=0.16), of("kit:swishes-and-zips/zip-in-hard", 0, 0, by=b)] for b in (1.4, 1.7)], 0.35, -4),
    "swing_lash": ([[of(air(0.22, 500, 2600, 0.5, 0.8), 0, -6), of(OG + "whip-1", 0.17, 0, by=b, cut=0.45)] for b in (1.0, 0.85, 1.15)], 0.7, -1),
    "swing_touch": ([[of(GLASS + "glass1_D#4_Slow_1_Main.wav", 0, 0, by=b, start=2, cut=0.8, rise=0.3, room=0.6), of(air(0.7, 700, 1500, 0.5), 0, -7)]
                     for b in (0.75, 0.63)], 1.0, -3),
    "swing_gaze": ([[of(("tone", 0.9, a, a * 0.82, 6), 0, 0, rise=0.2, room=0.6), of(("tone", 0.9, a * 1.06, a * 0.86, 7), 0, -2, rise=0.3, room=0.6)]
                    for a in (620, 740)], 1.1, -4),
    # ---------------------------------------------------- what a blow does ----
    "cut": ([[of(RPG + k, 0, -2, start=0.12, low=600), of(OG + s, 0.02, -2, low=250), of(THUD + "medium-hard", 0, -4, low=120, drive=1.5)]
             for k, s in (("knifeSlice", "squish-3"), ("knifeSlice2", "squish-1"), ("knifeSlice", "squish-5"))], 0.4, -1),
    "stab": ([[of(OG + s, 0, 0, by=1.25, low=350), of(FREE + "chop_food-4", 0, -3, start=0.05, by=b, cut=0.12), of(THUD + "light-hard", 0, -4)]
              for s, b in (("squish-4", 1.2), ("squish-3", 1.4), ("squish-5", 1.05))], 0.3, -2),
    "chop": ([[of(FREE + f, 0, 0, start=0.02, by=0.85, cut=0.3), of(OG + w, 0, -2, low=150, cut=0.25), of(THUD + "heavy-hard", 0, -1, low=100, drive=2.5)]
              for f, w in (("chop_food-5", "wood_chop-4"), ("chop_food-6", "wood_chop-1"), ("chop_food-4", "wood_chop-4"))], 0.45, 1),
    "crush": ([[of(THUD + "heavy-hard", 0, 0, by=b, low=90, drive=4), of(IM + p, 0, 1, low=110, drive=4), of(OG + "twig_snap-1", 0.015, t, start=0.1, by=0.6, high=5000)]
               for b, p, t in ((0.85, "Punch_heavy_000", -6), (0.75, "Punch_heavy_002", -4), (0.95, "Punch_heavy_004", -8))], 0.5, 1),
    "knock": ([[of(IM + f, 0, 0, low=180, drive=2), of(OG + "wood_chop-5", 0, -3, by=b), of(THUD + "medium-firm", 0, -2, drive=1.5)]
               for f, b in (("Wood_medium_000", 1.3), ("Wood_heavy_002", 1.1), ("Wood_medium_004", 1.6))], 0.35, 0),
    "punch": ([[of(OG + "slap-1", 0, -2, by=b, start=0.03, high=5000), of(IM + p, 0, 0, low=120, drive=4)]
               for b, p in ((0.9, "Punch_medium_000"), (1.05, "Punch_medium_002"), (0.8, "Punch_medium_004"))], 0.35, -1),
    "kick": ([[of(OG + "slap-1", 0, -7, by=0.7, start=0.03, high=3500), of(IM + p, 0, 0, low=100, drive=5), of(THUD + "medium-hard", 0, -2, by=0.8, drive=2)]
              for p in ("Punch_heavy_001", "Punch_heavy_003")], 0.4, 0),
    "pierce": ([[of(THUD + "light-hard", 0, 0, by=b), of(IM + "Wood_light_002", 0, -2, low=300), of(("tone", 0.22, f, f * 0.96, 38), 0.01, -9), of(OG + "squish-4", 0, -4)]
                for b, f in ((1.0, 240), (0.85, 205), (1.15, 270))], 0.35, -1),
    "maul": ([[of(OG + e, 0, 0, start=s, cut=0.2, high=8000), of(OG + q, 0.02, -2), of(OG + "twig_snap-2", 0.05, -6, start=0.38, by=0.7)]
              for e, s, q in (("eat-2", 0.14, "squish-1"), ("eat-1", 0.28, "squish-3"), ("eat-4", 0.15, "squish-2"))], 0.4, -1),
    # ----------------------------------------------------- what it meets ----
    "on_plate": ([[of(IM + a, 0, 0, low=250), of(steel(f, 0.22), 0, -6), of(IM + "Plate_light_00%d" % k, 0, -2, low=200)]
                  for a, f, k in (("Metal_light_000", 830, 0), ("Metal_medium_002", 700, 2), ("Metal_light_003", 960, 3))], 0.5, -5),
    "on_mail": ([[of(OG + c, 0, 0, by=b, low=800), of(IM + "Tin_medium_00%d" % k, 0, -2, low=250)] for c, b, k in (("chain-4", 0.9, 0), ("chain-2", 1.1, 2), ("chain-4", 1.2, 3))],
                0.35, -7),
    "on_bone": ([[of(IM + "Wood_light_00%d" % k, 0, 0, by=1.4, low=400), of(IM + "Wood_light_00%d" % (k + 1), 0.05, -3, by=1.7, low=400),
                  of(FREE + "porcelain-1", 0.02, -6, by=0.8), of(IM + "Wood_light_002", 0.11, -8, by=1.9, low=400)] for k in (0, 1, 3)], 0.35, -4),
    "on_stone": ([[of(IM + "Mining_00%d" % k, 0, 0, low=220, drive=3), of(("crackle", 0.3, 45, 2600), 0.03, -8)] for k in (0, 1, 3)], 0.55, -4),
    "on_wood": ([[of(IM + "Plank_medium_00%d" % k, 0, 0, low=160, drive=2)] for k in (0, 1, 3)], 0.4, -5),
    "on_shell": ([[of(OG + "chop_food-1", 0, 0, by=b, low=250), of(IM + "Generic_light_00%d" % k, 0, -1, low=250)] for b, k in ((1.2, 0), (0.95, 2))], 0.25, -4),
    "on_slime": ([[of(OG + "squish-2", 0, 0, by=0.75), of(OG + "bubbles-%d" % k, 0.05, -2)] for k in (3, 5, 2)], 0.6, -4),
    "on_ghost": ([[of(air(0.45, 1800, 600, 0.35, 0.2), 0, 0, room=0.7), of(GLASS + "glass2_F#4_Slow_1_Main.wav", 0, -4, by=b, start=2, cut=0.4, rise=0.05, room=0.7)]
                  for b in (1.0, 1.2)], 0.9, -7),
    # --------------------------------------------- blows turned aside ----
    "clash_blade": ([[of(steel(f, 0.55), 0, 0), of(steel(f * 1.19, 0.4), 0.004, -4), of(IM + "Metal_light_00%d" % k, 0, -1, low=400), of(RPG + "drawKnife1", 0.02, -7, low=1500)]
                     for f, k in ((1180, 1), (1390, 2), (1010, 4), (1560, 0))], 0.8, -6),
    "clash_heavy": ([[of(steel(f, 0.4), 0, -2), of(IM + "Metal_medium_00%d" % k, 0, 0, low=200), of(THUD + "heavy-hard", 0, -4, low=120, drive=3)]
                     for f, k in ((560, 0), (470, 1), (640, 3))], 0.7, -4),
    "clash_wood": ([[of(IM + "Wood_medium_00%d" % k, 0, 0, by=1.25, low=250), of(STRUCK + "Claves/Claves1_Hit_v2_rr1_Mid.wav", 0, -5, by=0.6)] for k in (1, 2, 4)], 0.35, -3),
    "clash_shield": ([[of(IM + "Plank_medium_00%d" % k, 0, 0, low=140, drive=3), of(IM + "Plate_medium_00%d" % k, 0, -3, low=200)] for k in (0, 2, 4)], 0.5, -3),
    "ward_holds": ([[of(bell(f, 0.7), 0, 0, room=0.3), of(air(0.3, 2500, 900, 0.4, 0.1), 0, -5)] for f in (520, 620)], 1.0, -6),
    "critical": ([[of("kit:cinematic-hits/cinematic-" + c, 0, 0, low=60, cut=1.1, drive=6), of(OG + "ground_slam-5", 0, -2), of(steel(f, 0.8), 0.01, -9)]
                  for c, f in (("metal-big", 610), ("slam-big", 520), ("drum-big", 700))], 1.1, 3),
    "fall": ([[of(IM + "Soft_heavy_00%d" % k, 0, 0, low=80, drive=5), of(RPG + "dropLeather", 0.05, -2, low=150, drive=2), of(RPG + "cloth1", 0.12, -5, low=200)] for k in (0, 3)],
             0.7, -1),
    # ------------------------------------------------ gathering a spell ----
    "cast_fire": ([[of("kit:reverse-whooshes/reverse-whoosh-medium-strong", 0, 0, by=b, start=0.2), of(FREE + "matchstick-3", 0.12, -3, low=300, cut=0.6)] for b in (1.0, 0.85)], 0.8, -7),
    "cast_water": ([[of(OG + "bubbles-2", 0, -1, by=b), of(bell(880 * b, 0.6), 0.1, -7, room=0.4), of(air(0.6, 500, 1400, 0.4), 0, -4)] for b in (1.0, 1.2)], 0.9, -8),
    "cast_air": ([[of("kit:whooshes/whoosh-slow-medium", 0, 0, by=b, start=0.15), of(OG + "whoosh-1", 0, -9, start=0.1, cut=0.7, rise=0.2)] for b in (1.1, 1.3)], 0.8, -7),
    "cast_earth": ([[of(("crackle", 0.7, 38, 900), 0, 0, rise=0.3), of("kit:booms-and-bass/bass-rumble-medium", 0, 0, start=0.3, cut=0.7, rise=0.3, drive=6, low=90)] for _k in range(2)],
                   0.8, -6),
    "cast_mental": ([[of(GLASS + "glass2_F#4_Slow_1_Main.wav", 0, 0, by=b, start=1.6, cut=0.9, rise=0.4, room=0.5), of(("tone", 0.8, 300 * b, 330 * b, 5), 0, -6, rise=0.3)]
                     for b in (0.8, 1.0)], 1.0, -8),
    "cast_divine": ([[of(STRUCK + "Hand Bells, Nepalese/HB_1.wav", 0, 0, by=b, cut=1.0), of(OG + "magic-1", 0, -6, cut=0.9)] for b in (1.0, 1.19)], 1.1, -9),
    # ------------------------------------------------------------- fire ----
    "fire_bolt": ([[of("kit:whooshes/whoosh-fast-hard", 0, 0, by=b), of(FREE + "matchstick-1", 0.08, -1, start=0.03, cut=0.5), of(THUD + "deep-hard", 0.13, -2, low=100, drive=5)]
                   for b in (1.0, 0.8)], 0.8, -2),
    "fire_ball": ([[of("kit:whooshes/whoosh-medium-hard", 0, -3), of("sci-fi-sounds/explosionCrunch_00%d" % k, 0.2, 0, low=90, high=6000, drive=4), of(OG + "campfire-2", 0.3, -3, cut=1.0, rise=0.05)]
                   for k in (0, 2)], 1.4, 0),
    "fire_storm": ([[of("sci-fi-sounds/explosionCrunch_003", 0, 0, low=90, drive=6), of(air(1.9, 250, 900, 0.9, 0.3, 7), 0, -1), of(OG + "campfire-2", 0.1, -2, rise=0.1),
                     of("sci-fi-sounds/explosionCrunch_002", 0.45, -3, low=90, drive=3)]], 2.2, 1),
    "lightning": ([[of(OG + "electric-1", 0, 0, start=s, cut=0.28, low=500), of(FREE + "firework-3", 0.05, -1, low=300, high=9000, drive=5, cut=0.3),
                    of(OG + "thunder-1", 0.08, 0, low=90, cut=1.6, drive=2)] for s in (3.2, 1.0)], 1.9, 1),
    "flash": ([[of("kit:shimmers/shimmer-long-bright", 0, -1), of(OG + "whip-1", 0, -2, by=1.6, low=900), of(("tone", 1.0, 4100, 3900, 0), 0.02, -13)],
               [of("kit:shimmers/shimmer-long-sparkle", 0, -1), of(OG + "whip-1", 0, -2, by=1.9, low=900), of("kit:shimmers/shimmer-medium-bright", 0.16, -3)]], 1.2, -5),
    # ------------------------------------------------------ water and ice ----
    "frost": ([[of(IM + "Glass_light_00%d" % k, 0.0, -2, by=1.2), of(("crackle", 0.6, 60, 5200), 0, -2, rise=0.05), of(air(0.6, 3500, 6500, 0.4, 0.3), 0, -4)] for k in (0, 2)], 0.8, -4),
    "ice_shards": ([[of("kit:whooshes/whoosh-fast-hard", 0, -4)] + [of(IM + "Glass_medium_00%d" % ((k + i) % 5), 0.1 + 0.07 * i, -i, low=300, by=1 + 0.12 * i) for i in range(4)]
                    + [of(OG + "ice-4", 0.1, -2, start=0.2, low=250)] for k in (0, 2)], 1.0, -2),
    "deep_freeze": ([[of(OG + "ice-3", 0, 0, by=0.8, low=200, drive=2), of(("crackle", 1.0, 90, 3600), 0.1, -3, rise=0.4), of(IM + "Glass_heavy_001", 0.85, 1, low=250, drive=2),
                      of(bell(1240, 0.8), 0.86, -9, room=0.4)]], 1.6, -1),
    "refresh": ([[of(OG + "pour-2", 0, -2, start=0.9, cut=0.7, by=1.2, rise=0.1), of("kit:shimmers/shimmer-medium-soft", 0.1, -2), of(OG + "bubbles-5", 0, -3)]], 1.1, -7),
    # -------------------------------------------------------------- air ----
    "gust": ([[of(air(1.5, 300, t, 0.6, 0.45, 9)), of(OG + "wind-4", 0, -3, start=1, cut=1.4, rise=0.4, low=200), of("kit:whooshes/whoosh-slow-hard", 0.2, -3)] for t in (1500, 1900)], 1.7, -1),
    "gas": ([[of(OG + "spray-2", 0, -1, by=0.6, cut=1.3, rise=0.15, high=7000), of(OG + "bubbles-3", 0.15, -4, by=0.7), of(OG + "bubbles-5", 0.55, -5, by=0.7)],
             [of(OG + "hiss-2", 0, -1, by=0.55, cut=1.4, high=6000), of(OG + "bubbles-2", 0.2, -4, by=0.65)]], 1.5, -5),
    "shriek": ([[of(("tone", 0.8, 1500, 2500, 31), 0, 0), of(("tone", 0.8, 1610, 2630, 27), 0, -1), of(OG + "scream-1", 0, -2, by=1.5, start=0.3, cut=0.8)]], 0.9, -7),
    "choke": ([[of(FREE + "gasp-1", 0, 0, by=0.8, room=0.3), of(FREE + "gasp-2", 0.45, -2, by=0.65, room=0.3), of(air(1.1, 1300, 350, 0.4, 0.2), 0, -3)]], 1.4, -5),
    "hush": ([[of("kit:risers-and-fallers/faller-1s-strong", 0, 0, by=0.9), of(("tone", 0.7, 500, 130, 0), 0, -5)]], 1.0, -7),
    # ------------------------------------------------------------ earth ----
    "rocks": ([[of(IM + "Mining_00%d" % ((k + 2 * i) % 5), 0.13 * i, -1.5 * (i % 2), low=170, drive=4, by=1 + 0.1 * i) for i in range(4)] + [of(("crackle", 1.0, 60, 1500), 0.05, -5)]
               for k in (0, 1)], 1.2, 1),
    "acid": ([[of(OG + "splash-1", 0, -1, by=0.7), of(FREE + "frying_sizzle-2", 0.06, 0, start=s, cut=1.1, low=900), of(OG + "bubbles-5", 0.25, -5)] for s in (6.3, 3.0)], 1.3, -4),
    "web": ([[of("sci-fi-sounds/slime_000", 0, -1), of(RPG + "clothBelt", 0.05, 0, start=0.3, low=500), of(OG + "squish-2", 0.2, -2)]], 0.8, -5),
    "steel_rain": ([[of(air(0.1, 2200, 5500 + 500 * i, 0.4), 0.09 * i, -3) for i in range(5)] + [of(steel(1300 + 170 * i, 0.3), 0.06 + 0.09 * i, -5 - i) for i in range(5)]
                    + [of(OG + "squish-3", 0.25, -4)]], 1.0, -4),
    "crumble": ([[of(FREE + "frying_sizzle-3", 0, -3, start=1.8, cut=0.7), of(IM + "Tin_medium_001", 0.1, 0, by=0.8, low=200), of(OG + "chain-2", 0.25, -3, by=0.7),
                  of(IM + "Metal_light_002", 0.42, -3, by=0.7, low=250)]], 0.9, -5),
    "stone_skin": ([[of(IM + "Mining_002", 0, 0, by=1.2, low=200, drive=3), of(bell(330, 0.8), 0.03, -4), of(("crackle", 0.4, 50, 1300), 0, -7)]], 1.0, -5),
    # ---------------------------------------------------------- the mind ----
    "lull": ([[of(bell(f, 1.0), 0.24 * i, -2 * i, room=0.5) for i, f in enumerate((784, 659, 523))] + [of(air(1.3, 900, 400, 0.4, 0.3), 0, -5)]], 1.6, -9),
    "charm": ([[of(bell(f, 0.8), 0.1 * i, -1, room=0.4) for i, f in enumerate((587, 740, 880, 1175))]], 1.3, -10),
    "daze": ([[of(("tone", 0.9, a, a * 0.55, 13), 0, 0, room=0.4), of(("tone", 0.9, a * 1.41, a * 0.8, 11), 0, -2, room=0.4), of("kit:reverse-whooshes/reverse-whoosh-short-strong", 0, -3)]
              for a in (520, 640)], 1.2, -6),
    "mind_blast": ([[of("kit:reverse-whooshes/reverse-whoosh-short-strong", 0, -2), of(("tone", 0.8, 900, 180, 19), 0.3, 0, room=0.4, drive=2), of(THUD + "deep-hard", 0.3, 0, low=90, drive=6)]],
                   1.3, -2),
    "hold": ([[of(OG + "chain-3", 0, 0, by=0.6), of(bell(392, 0.7), 0.05, -5), of(THUD + "medium-hard", 0.3, -1, drive=2), of(OG + "chain-4", 0.3, -3, by=0.7)]], 1.0, -5),
    "dread": ([[of(OG + z, 0, 0, by=0.8, cut=1.4, low=120, room=0.6), of(GLASS + "glass1_D#4_Slow_1_Main.wav", 0, -3, by=0.53, start=2, cut=1.3, rise=0.4, room=0.4)]
               for z in ("zombie-3", "zombie-5")], 1.7, -5),
    "doom": ([[of(STRUCK + "Gong 1/gong_mf.wav", 0, 0, by=0.8, cut=2.2, low=100, drive=2), of(FREE + "gasp-3", 0.35, -5, by=0.7, cut=1.2, room=0.5), of(THUD + "deep-hard", 0, -3, drive=6)]], 2.2, -1),
    # ---------------------------------------------------------- the holy ----
    "smite": ([[of("kit:whooshes/whoosh-fast-medium", 0, -4), of(bell(f, 0.9), 0.1, 0, room=0.3), of(THUD + "medium-hard", 0.1, -2, drive=3), of("kit:shimmers/shimmer-medium-bright", 0.1, -4)]
               for f in (698, 830)], 1.2, -3),
    "holy_word": ([[of(STRUCK + "Gong 1/gong_2_mp.wav", 0, 0, cut=2.0), of(bell(523, 1.6), 0, -4, room=0.5), of(bell(784, 1.6), 0.15, -6, room=0.5),
                    of("kit:shimmers/shimmer-long-bright", 0.1, -6), of(THUD + "deep-hard", 0, -3, drive=6)]], 2.2, -1),
    "wounds": ([[of(OG + "squish-1", 0, 0, by=0.7), of(OG + "squish-5", 0.1, -2, by=0.8), of(("tone", 0.7, 420, 210, 17), 0, -5, room=0.3)]], 0.9, -4),
    "drain": ([[of("kit:reverse-whooshes/reverse-whoosh-long-soft", 0, -2, start=0.4), of(OG + "heartbeat-1", 0.05, 0, cut=1.0, low=100, drive=6),
                of(("tone", 1.0, 260, 520, 8), 0, -6, rise=0.3, room=0.4)]], 1.3, -5),
    "heal": ([[of(OG + "chime-1", 0, 0, by=b), of("kit:shimmers/shimmer-medium-soft", 0.12, -5), of(air(0.8, 700, 1600, 0.35), 0, -9)] for b in (1.0, 0.89)], 1.4, -8),
    "revive": ([[of(bell(f, 1.6), 0.16 * i, -1, room=0.5) for i, f in enumerate((294, 440, 587, 880))] + [of("kit:shimmers/shimmer-long-soft", 0.5, -5),
                of("kit:risers-and-fallers/riser-1s-soft", 0, -6, start=0.4)]], 2.4, -5),
    "bless": ([[of(bell(440, 1.0), 0, 0, room=0.4), of(bell(660, 1.0), 0.09, -2, room=0.4), of("kit:shimmers/shimmer-short-bright", 0.18, -6)]], 1.3, -9),
    "quicken": ([[of("kit:swishes-and-zips/zip-in-%s" % z, 0.12 * i, -i, by=1.1) for i, z in enumerate(("soft", "medium", "hard"))] + [of("kit:shimmers/shimmer-short-sparkle", 0.4, -8)]], 0.9, -7),
    "ward": ([[of("sci-fi-sounds/forceField_001", 0, -2, drive=3), of(bell(349, 1.1), 0.02, 0, room=0.4), of(air(0.9, 500, 1300, 0.4), 0, -5)]], 1.3, -7),
    "summon": ([[of("kit:reverse-whooshes/reverse-whoosh-medium-strong", 0, -1, start=0.1), of(STRUCK + "Gong 1/gong_2_mp.wav", 0.55, 0, by=0.8, cut=1.3),
                 of("kit:cinematic-hits/cinematic-drum-big", 0.55, 0, drive=6, cut=0.8)]], 1.9, -3),
    "fizzle": ([[of(OG + "hiss-3", 0, 0, by=0.8, cut=0.6), of(("tone", 0.45, 700, 180, 15), 0, -5)]], 0.7, -9),
    "undo": ([[of("kit:risers-and-fallers/faller-1s-soft", 0, 0), of(IM + "Glass_light_003", 0, -3), of(IM + "Glass_light_001", 0.09, -5, by=1.3)]], 1.0, -7),
    # ----------------------------------------------------------- breath ----
    "breath_fire": ([[of(OG + "roar-1", 0, -2, cut=0.8), of(air(1.6, 350, 1000, 0.9, 0.35, 13), 0.15, 0, drive=1), of(OG + "campfire-2", 0.25, -3, rise=0.1)]], 1.9, 1),
    "breath_ice": ([[of(OG + "roar-2", 0, -4, by=1.2, cut=0.6), of(air(1.5, 2500, 5500, 0.6, 0.35), 0.1, 0), of(("crackle", 1.2, 80, 4800), 0.3, -3)]], 1.8, -1),
    "breath_air": ([[of(OG + "roar-3", 0, -3, cut=0.6), of(OG + "electric-1", 0.15, 0, start=3.0, cut=1.2, low=400), of(OG + "thunder-1", 0.2, -1, cut=1.3, drive=2)]], 1.9, 0),
    "breath_earth": ([[of(OG + "roar-4", 0, -2, by=0.8, cut=0.8), of(OG + "hiss-1", 0.15, -1, by=0.5, high=5000), of(FREE + "frying_sizzle-4", 0.35, -3, start=5.0, cut=1.1)]], 1.8, -1),
    "cry": ([[of(OG + r, 0, 0, by=b, room=0.5), of(("tone", 1.0, 500 * b, 330 * b, 21), 0, -7, rise=0.1)] for r, b in (("roar-3", 1.3), ("roar-1", 1.1))], 1.9, 0),
}
