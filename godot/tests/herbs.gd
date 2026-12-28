extends SceneTree
## Plants that hide, what they teach, and simple remedies: godot --headless --path godot -s tests/herbs.gd

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var flora := {}
	for p: Dictionary in Tables.of("flora"):
		flora[p.key] = p
	check("roots with Qi and healing plants hide; trees, flax and berries do not", Herbs.hides(flora.mana_root) and Herbs.hides(flora.aloe) and not Herbs.hides(flora.blueberry) and not Herbs.hides(flora.oak) and not Herbs.hides(flora.wild_flax))
	var party := Party.ready_made(7)
	var h := party.members[0]
	for m: Hero in party.members:
		m.skills.erase("herbalism")
	check("somebody without the skill still has a little luck, only close by", Herbs.chance(h, flora.ghost_orchid, 2) == Herbs.LUCK and Herbs.chance(h, flora.ghost_orchid, 5) == 0)
	var none := Herbs.chance(h, flora.mana_root, 3)
	h.skills.herbalism = 40
	check("skill finds more and farther away", Herbs.chance(h, flora.mana_root, 3) > 3 * none and Herbs.chance(h, flora.mana_root, 6) > 0 and Herbs.reach(h) == 7)
	var before := Herbs.chance(h, flora.mana_root, 3)
	h.lore = {"plants": {"mana_root": 25.0}, "herbs": {"mana_root": 20.0}}
	check("who knows the plant notices it more often", Herbs.chance(h, flora.mana_root, 3) > before)
	check("a quest tells what it looks like", Herbs.chance(party.members[1], flora.mana_root, 2, false, true) > 0.3)
	h.lore = {}
	h.skills.herbalism = 5
	h.realm = 1
	var n := 0
	while n < 3000 and h.skill("herbalism") < 25:
		Herbs.teach(h, ["aloe", "heather", "mana_root", "blueberry", "silver_barb", "edelweiss"][n % 6], ["healing_herb", "healing_herb", "mana_root", "food", "mana_root", "healing_herb"][n % 6], 1 + 4 * int(n % 6 in [2, 4]), n % 2)
		n += 1
	check("plants alone lead slowly to the first ceiling, or leave a rest to books (%d of 25 after %d)" % [h.skill("herbalism"), n], n > 60)
	check("and no plant is known beyond the tier", h.lore.plants.values().all(func(v: float) -> bool: return v <= 25))
	# simple remedies
	h.skills.herbalism = 4
	h.give(Rules.item("healing_herb"), 5)
	h.give(Rules.item("mana_root"), 2)
	check("without the skill nobody makes a remedy", Herbs.possible(party).is_empty())
	h.skills.herbalism = 6
	check("with it three kinds", Herbs.possible(party).size() == 3)
	for key: String in ["simple_paste", "simple_antidote", "simple_mana"]:
		print("      ", Herbs.make(party, key, h))
	check("the plants are used up", h.count("healing_herb") == 2 and h.count("mana_root") == 1)
	check("the remedies are in the pack", ["simple_paste", "simple_antidote", "simple_mana"].all(func(k: String) -> bool: return h.count(k) == 1))
	var m := party.members[1]
	m.hp = 1
	Magic.use_in_camp(h, Rules.item("simple_paste"), m, party)
	check("the paste closes five points", m.hp == mini(m.max_hp, 6) and h.count("simple_paste") == 0)
	m.add_condition("poisoned", 6, 2)
	Magic.use_in_camp(h, Rules.item("simple_antidote"), m, party)
	check("the tonic ends a weak poison", not m.has("poisoned"))
	m.add_condition("poisoned", 6, 5)
	h.give(Rules.item("simple_antidote"), 1)
	Magic.use_in_camp(h, Rules.item("simple_antidote"), m, party)
	check("and weakens a strong one", m.strength("poisoned") == 3)
	var mage: Hero = party.members.filter(func(x: Hero) -> bool: return x.sp.values().any(func(p: Array) -> bool: return p[1] > 0))[0]
	for r: String in mage.sp:
		mage.sp[r][0] = 0
	Magic.use_in_camp(h, Rules.item("simple_mana"), mage, party)
	check("the root tonic gives two points in a realm", mage.sp.values().map(func(p: Array) -> int: return p[0]).max() == 2 or mage.sp.values().all(func(p: Array) -> bool: return p[1] < 2))
	check("no shop has them", not Rules.items().any(func(it: Dictionary) -> bool: return Herbs.is_simple(it.key)))
	h.give(Rules.item("simple_paste"), 1)
	check("a saved hero keeps them", Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict()))).count("simple_paste") == 1)
	_walk(party)
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))


## What a party notices on a day's walk of 600 steps through five lands.
func _walk(party: Party) -> void:
	var w := World.new(7, 65)
	w.generate()
	var h := party.members[0]
	var view := LandView.new()
	for skill: int in [0, 10, 25, 50, 75]:
		h.skills.herbalism = skill
		h.lore = {}
		var got := {}
		var lands := 0
		var k := 0
		while lands < 5:
			k += 1
			var tile := int(Lattice.point(k, 1, 2, 5) * w.w * w.h)
			if w.f.ocean[tile] or w.f.vegetation[tile] < 20:
				continue
			lands += 1
			var seen := {}
			var from := Vector2i(tile % w.w, tile / w.w) * World.TILE + Vector2i(8, 60)
			var grounds := {}
			for step in range(120):
				var at := from + Vector2i(step, 0)
				var r := Herbs.reach(h)
				for y in range(-r, r + 1):
					for x in range(-r, r + 1):
						var p := at + Vector2i(x, y)
						var c := LandView.chunk_of(p)
						if not grounds.has(c):
							grounds[c] = Ground.new(w, c.x, c.y)
							grounds[c].work()
						var plant: Variant = grounds[c].plants.get(p - c * Ground.S)
						if plant != null and Herbs.hides(plant) and not seen.has(p) and Herbs.notices(h, plant, p, maxi(absi(x), absi(y)), 7):
							seen[p] = true
							got[Herbs.sort_of(plant)] = got.get(Herbs.sort_of(plant), 0) + 1
		print("      Herbalism %d notices on 600 steps: %s" % [skill, got])
	view.free()
	var book := QuestBook.new(w, null, null)
	h.skills.herbalism = 5
	h.lore = {}
	var k := 0
	for sort: String in ["healing_herb", "mana_root"]:      # quests: 6 to 10 healing plants or 3 to 5 roots
		var tiles := 0
		var least := 1e9
		var sum := 0
		while tiles < 6 and k < 3000:
			k += 1
			var tile := Vector2i(int(Lattice.point(k, 1, 2, 5) * w.w), int(Lattice.point(k, 2, 2, 5) * w.h))
			if w.f.ocean[tile.y * w.w + tile.x]:
				continue
			var here := book.found_in(tile, 0).filter(func(r: Array) -> bool: return Rules.item(r[0]).family in ["herb", "fibre"])
			var all := 0
			for r: Array in here:
				all += r[1]
			if not here.any(func(r: Array) -> bool: return r[0] == sort and r[1] >= QuestBook.COMMON * all):
				continue
			tiles += 1
			var seen := {}
			for c in range(12):                              # half a day across the land, twelve chunks
				var g := Ground.new(w, tile.x * 16 + 2 + c, tile.y * 16 + 8)
				g.work()
				for spot: Vector2i in g.plants:
					var p: Dictionary = g.plants[spot]
					if p.gives == sort and Herbs.notices(h, p, Vector2i(g.cx, g.cy) * Ground.S + spot, absi(spot.y - 24), 7, false, true):
						seen[Vector2i(c, 0) * 48 + spot] = true
			least = minf(least, seen.size())
			sum += seen.size()
		print("      asked for by a quest, Herbalism 5, 576 steps in %d lands: %s, %.1f on average, %d at least" % [tiles, sort, sum / float(maxi(1, tiles)), least])
