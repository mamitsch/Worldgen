extends SceneTree
## How far heroes get with the skills of knowledge until each realm is due: godot --headless --path godot -s tests/learning.gd
## One does it all the time and spends skill points on it, one does it all the time and spends none, one spends points only, one just comes along.
## How many fights a level takes is from ``tests/career.gd``.

const FIGHTS := {3: 20, 6: 48, 12: 108, 20: 240, 30: 420, 40: 640}      # until this level
const NEW_THINGS := 0.5                 # unknown magic things a fight, one hero looks at all of them
const ORES := 0.6                       # found and dug up between two fights by who looks for them
const PLANTS := 1.5                     # found between two fights by who looks for them

const CASTS := 0.6                      # fish hooked between two fights by who goes fishing, two of three are landed

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	for key: String in Learning.SKILLS:
		for cls: String in ["alchemist", "monk", "fighter"]:
			var rows := {}
			for how: String in ["both", "use", "points", "along"]:
				rows[how] = _play(key, cls, how)
			print("%s, %s" % [key, cls])
			for how: String in rows:
				print("      %-7s %s" % [how, "  ".join(rows[how].map(func(r: Array) -> String: return "level %d: %d of %d (%d points of %d)" % r))])
			for i in range(4):
				var top: int = rows.both[i][2]
				if cls == "alchemist" and i:
					check("%s: who puts everything into it is near the top at level %d" % [key, rows.both[i][0]], rows.both[i][1] >= top * 0.9)
				check("%s, %s: the others are clearly below at level %d" % [key, cls, rows.both[i][0]], rows.along[i][1] <= top * 0.75 and (rows.points[i][1] <= top * 0.85 or key == "cultivation") and rows.use[i][1] <= top * 0.85)
	print("all well" if bad == 0 else "%d things are WRONG" % bad)
	quit(int(bad > 0))


## [level, skill, ceiling, points spent, points had] when each realm is due.
func _play(key: String, cls: String, how: String) -> Array:
	var h := Hero.create("Test", "human", cls, {"sex": "f", "seed": 3})
	h.lore = {}
	h.blood = ""
	h.skills.erase(key)
	h.skill_points = 0
	var out := []
	var kinds := []
	var fauna: Dictionary = Tables.of("fauna")
	for s: Dictionary in fauna.species:
		kinds.append(s)
	var flora: Array = Tables.of("flora").filter(func(p: Dictionary) -> bool: return Herbs.hides(p))
	var rng := Lattice.rng(["learning", key, cls])
	var spent := 0
	var had := 0
	var fought := 0
	var use := how in ["both", "use"]
	for level in range(1, 40):
		var due: int = FIGHTS.keys().filter(func(l: int) -> bool: return l > level)[0]
		var from: int = ([1] + FIGHTS.keys().filter(func(l: int) -> bool: return l <= level)).max()
		var fights: int = (FIGHTS[due] - FIGHTS.get(from, 0)) / (due - from)
		h.level = level
		h.highest_level = level
		if FIGHTS.has(level) or level == 1:
			h.realm = Realms.at(level)
			if level > 1:
				Learning.grow(h, "cultivation", (Realms.SEES[0] + 5 * Realms.SEES[1]) * SkillList.pace(h, "cultivation") * float(key == "cultivation"))
		for _f in range(fights):
			fought += 1
			var s: Dictionary = kinds[(level / 3 * 7 + rng.randint(0, 11)) % kinds.size()]
			match key:
				"mythology":
					if use:
						Knowing.look(h, s.key, [s.kind], Knowing.STUDIED, 0)
					Knowing.teach(h, s.key, [s.kind], Knowing.BEATEN, 2)
				"artifacts":
					if use and rng.random() < NEW_THINGS:
						Learning.grow(h, key, Unknown.LESSON * SkillList.pace(h, key))
				"mining":
					if rng.random() < (ORES if use else 0.08):
						var able: Array = Tables.of("veins").ore_of.keys().filter(func(m: String) -> bool: return Ores.level(m) <= level + 4)
						var m: String = rng.choice(able)
						for what in [Ores.SEEN, Ores.DUG]:
							Ores.teach(h, m, what)
				"herbalism":
					for _p in range(rng.randint(1, 2) if use else int(rng.random() < 0.2)):
						var able := flora.filter(func(p: Dictionary) -> bool: return not p.gives or Rules.item(p.gives).level <= level + 4)
						var p: Dictionary = rng.choice(able)
						for what in [Herbs.NOTICED, Herbs.GATHERED]:
							Herbs.teach(h, p.key, Herbs.sort_of(p), Rules.item(p.gives).level if p.gives else 1, what)
				"fishing":
					if rng.random() < (CASTS if use else 0.08):
						var near: Array = Fishing.shoal("river", level, 10, true) + Fishing.shoal("sea", level, 10, true)
						Fishing.teach(h, rng.weighted(near.map(func(r: Array) -> Dictionary: return r[0]), near.map(func(r: Array) -> float: return r[1])), Fishing.CAUGHT if rng.random() < 0.67 else Fishing.LOST)
		var got := 8                                        # of a new level
		h.skill_points += got
		had += got
		if how in ["both", "points"]:
			for _k in range(40):
				var before := h.skill_points
				if h.tier_obstacle(key, true) == "":
					h.open_tier(key, true)
				h.train(key)
				spent += before - h.skill_points
				if before == h.skill_points:
					break
		elif h.tier_obstacle(key, true) == "":
			h.open_tier(key, true)
		if FIGHTS.has(level + 1):
			out.append([level + 1, h.skill(key), Rules.table("tiers")[mini(3, Realms.at(level) - 1)].cap, spent, had])
	return out
