extends SceneTree
## Rods, bait, what bites, and how hard it is to land: godot --headless --path godot -s tests/fishing.gd

const HAND := 0.07                      # seconds by which a hand misses the moment it aims at, with what the screen lags behind

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var party := Party.ready_made(7)
	var h := Fishing.best(party)
	check("everybody can learn it", Rules.table("classes").all(func(c: Dictionary) -> bool: return Fishing.SKILL in c.learns))
	check("no rod, no bait", Fishing.rod(party).is_empty() and Fishing.baits(party).is_empty())
	h.give(Rules.item("rod_bamboo"))
	party.members[1].give(Rules.item("rod_ash"))
	h.give(Rules.item("bait_worm"), 3)
	h.give(Rules.item("lure_feather"), 1)
	check("the strongest rod is taken", Fishing.rod(party).key == "rod_ash")
	check("bait, the best first", Fishing.baits(party).map(func(t: Array) -> String: return t[0].key) == ["lure_feather", "bait_worm"])
	for tier: int in [1, 2, 3]:
		var s := Shop.new("s", "general", "Store", tier, 7, 1)
		check("a general store of size %d: %s" % [tier, s.stock.keys().filter(func(k: String) -> bool: return k.begins_with("rod_") or k.begins_with("bait_") or k.begins_with("lure_"))], s.stock.has("rod_bamboo") and s.stock.has("bait_worm") and not s.stock.has("rod_dragon"))
		check("it buys fish and does not sell them", s.offer(Rules.item("fish_carp"), h) > 0 and not s.stock.keys().any(func(k: String) -> bool: return k.begins_with("fish_")))
	check("rods can be made", Fishing.RODS.all(func(r: Array) -> bool: return Crafts.recipe("leatherworking:" + r[0]).makes == r[0]))
	check("the poison of the puffer is a gland", "fish_puffer" in Crafts.serves("gland"))
	for water: String in Fishing.WATERS:
		for warmth: float in [-8.0, 10.0, 26.0]:
			for level: float in [1.0, 20.0, 45.0]:
				var here := Fishing.shoal(water, level, warmth, false)
				if here.is_empty():
					check("%s at %d degrees, level %d is empty" % [water, warmth, level], false)
	var rng := Lattice.rng(["fishing"])
	# what comes to which bait
	for bait: String in ["bait_worm", "lure_feather"]:
		var got := {}
		var among := Fishing.shoal("river", 3, 10, false, Rules.item(bait))
		for _k in range(400):
			var f := Fishing.cast(h, Rules.item(bait), among, 0, rng, {"water": "river", "level": 3.0, "warmth": 10.0, "night": false})
			got[f.get("name", "nothing")] = got.get(f.get("name", "nothing"), 0) + 1
		print("      river, level 3, %s: %s" % [bait, got])
	check("a patch where many were taken bites less", Fishing.bite_chance(h, Rules.item("bait_worm"), 8) < 0.3 * Fishing.bite_chance(h, Rules.item("bait_worm"), 0))
	check("and is forgotten in a few days", Fishing.missed([8, 0], 3 * 1440) == 0 and Fishing.missed([8, 0], 60) == 8)
	# landing and cleaning
	var take := Fishing.land(h, party, Fishing.fish("fish_carp"), rng)
	print("      ", take.text)
	check("a carp in a pack", party.members.any(func(m: Hero) -> bool: return m.count("fish_carp") == 1) and Fishing.record(h, "fish_carp")[0] == 1)
	check("who has caught one knows it again", Fishing.senses(h, "fish_carp") and not Fishing.senses(h, "fish_cod"))
	var before := Camp.portions(party)
	print("      ", Fishing.clean(party, "fish_carp"))
	check("two portions of it", Camp.portions(party) == before + 2 and Fishing.catch_of(party).is_empty())
	Fishing.land(h, party, Fishing.fish("fish_thunder_gar"), rng)
	print("      ", Fishing.clean(party, "fish_thunder_gar"))
	check("an essence of its grade", party.members.any(func(m: Hero) -> bool: return m.count("bright_dust") == 1))
	_growth(party, rng)
	var again := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("a saved hero keeps rod, bait and the book", again.count("rod_bamboo") == 1 and again.count("bait_worm") == 3 and Fishing.book(again).size() == Fishing.book(h).size() and Fishing.book(h).size() > 1)
	_odds(rng)
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))


## Fish as strong as their land, of all ages and elements.
func _growth(party: Party, rng: PyRandom) -> void:
	var kinds: Array = Fishing._of.values()
	for level: float in [1.0, 5.0, 12.0, 20.0, 30.0, 40.0, 50.0]:
		var place := {"water": "river", "level": level, "warmth": 14.0, "night": true}
		var among := Fishing.shoal("river", level, 14, true)
		var levels := []
		var steeped := 0
		var names := {}
		for _k in range(600):
			var f := FishGrowth.one_of(rng.weighted(among.map(func(r: Array) -> Dictionary: return r[0]), among.map(func(r: Array) -> float: return r[1])), place, kinds, rng)
			levels.append(f.level)
			steeped += int(f.look.contains("|"))
			names[f.name] = true
			if Fishing.fish(f.key).name != f.name or Rules.item(f.key).name != f.name:
				check("%s is %s in the pack" % [f.name, Rules.item(f.key).name], false)
		var middle: float = levels.reduce(func(a: float, b: float) -> float: return a + b, 0.0) / 600
		check("land of level %d: fish of %d to %d, %.1f on average, %d%% steeped, %d names such as %s" % [level, levels.min(), levels.max(), middle, steeped / 6, names.size(), ", ".join(names.keys().slice(0, 4))],
			levels.min() >= 0.7 * level - 1 and levels.max() <= level + Fishing.ABOVE + FishGrowth.ABOVE and absf(middle - level) < 2 + 0.15 * level)
	var cook := party.members[0]
	for key: String in ["fish_carp~0~frost", "fish_minnow~24~thunder", "fish_catfish~40~blood", "fish_pike~16", "fish_puffer", "fish_salmon~48~iron"]:
		var it := Rules.item(key)
		print("      %s, level %d: %s" % [it.name, it.level, it.about])
		for m: Hero in party.members:
			for k: String in m.ammo.keys():
				m.take(k, m.ammo[k])
		cook.give(it, 1)
		check("in the catch", Fishing.catch_of(party).size() == 1 and Rules.has_item(key))
		var text := Fishing.clean(party, key)
		print("            ", text)
		for t: Array in FishGrowth.inside(Fishing.fish(key)):
			check("%d %s" % [t[1], t[0].name], party.members.any(func(m: Hero) -> bool: return m.count(t[0].key) == t[1]))
	check("a venom sac is a gland", "fish_venom_sac" in Crafts.serves("gland"))
	for r: Array in FishGrowth.recipes():
		check("%s (%d) can be brewed" % [r[2], r[1].level], SkillList.gone(r[1]) or Crafts.recipe(r[0]).makes == r[1].key)
	for a: Array in FishGrowth.ASPECTS.values():
		check("%s is in some recipe and in no shop" % a[2][1], (a[2][0] == "fish_venom_sac" or FishGrowth.BREWS.any(func(b: Array) -> bool: return a[2][0] in b[1])) and not Shop.new("a", "alchemist", "A", 3, 7, 1).stock.has(a[2][0]))
	cook.give(Rules.item("bait_worm"), 3)
	party.members[0].give(Rules.item("rod_bamboo")) if not cook.count("rod_bamboo") else null


## How often somebody lands a fish, with a hand that is HAND seconds off.
func _odds(rng: PyRandom) -> void:
	var rods := {1: "rod_bamboo", 8: "rod_ash", 16: "rod_horn", 28: "rod_silk", 40: "rod_dragon"}
	var first := {}
	for row: Array in [[1, 0], [1, 15], [8, 0], [8, 25], [8, 40], [16, 50], [28, 30], [28, 70], [40, 85]]:
		var h := Hero.create("Test", "human", "fighter", {"sex": "f", "seed": 3})
		h.rise_to(row[0])
		h.skills[Fishing.SKILL] = row[1]
		var rod := Rules.item(rods[rods.keys().filter(func(l: int) -> bool: return l <= row[0]).max()])
		var out := []
		var place := {"water": ["river", "sea"][row[1] % 2], "level": float(row[0]), "warmth": 10.0, "night": true}
		for k: Array in Fishing.shoal(place.water, place.level, 10, true):
			var won := 0
			var time := 0.0
			var f := {}
			for _k in range(120):
				f = FishGrowth.one_of(k[0], place, Fishing._of.values(), rng)
				var s := Fishing.Struggle.new(h, f, rod, Rules.item("bait_worm"), rng)
				time += _play(s, rng)
				won += int(s.won)
			out.append([k[0].level, "%s %d%%, %.0f s, such as %s (%d), %d pulls, range %.2f, %.1f s" % [k[0].name, won * 100 / 120, time / 120, f.name, f.level, Fishing.pulls(f, rod), Fishing.width(h, f, Rules.item("bait_worm")), Fishing.sweep(h, f)], won / 120.0])
		out.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
		print("      level %d, Fishing %d, agility %.0f, %s" % [row[0], row[1], Fishing.agility(h), rod.name])
		for o: Array in out:
			print("            ", o[1])
		first["%d %d" % row] = out[0][2]
	check("a beginner lands small fish more often than not (%.2f)" % first["1 0"], first["1 0"] > 0.5)


## Plays like a person who aims at the middle of the range. Returns the seconds it took.
func _play(s: Fishing.Struggle, rng: PyRandom) -> float:
	var time := 0.0
	var off := _miss(rng)
	while not s.over and time < 200:
		s.pass_time(1 / 60.0)
		time += 1 / 60.0
		var ahead: float = s.mark + s._way * off / s.seconds
		if absf(ahead - (s.from + s.wide / 2)) < 0.6 / 60.0 / s.seconds:
			s.pull()
			off = _miss(rng)
	return time


static func _miss(rng: PyRandom) -> float:
	return HAND * 2 * (rng.random() + rng.random() + rng.random() - 1.5)
