extends SceneTree
## Telling ores apart, digging what nobody knows, and quests for ore: godot --headless --path godot -s tests/ores.gd

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var of: Dictionary = Tables.of("veins").ore_of
	check("every ore looks like something", of.keys().all(func(m: String) -> bool: return Ores.look(m) != "" or Ores.needs(m) == 0))
	check("clay looks as bauxite and hematite do", Ores.look("clay") == Ores.look("bauxite") and Ores.look("clay") == Ores.look("hematite"))
	var party := Party.ready_made(7)
	var h := party.members[0]
	for m: Hero in party.members:
		m.skills.erase("mining")
		m.lore = {}
	check("a party that knows nothing of mining knows coal and copper", Ores.known(party, "bituminous_coal") and Ores.known(party, "native_copper") and Ores.known(party, "granite"))
	check("but neither iron, bauxite nor clay", not Ores.known(party, "hematite") and not Ores.known(party, "bauxite") and not Ores.known(party, "clay"))
	check("a quest shows a piece", Ores.known(party, "hematite", ["iron_ore"]) and not Ores.known(party, "bauxite", ["iron_ore"]))
	# what digging brings
	var got := {}
	for how: String in ["unknown", "shown"]:
		got[how] = 0
		for k in range(200):
			for m: Hero in party.members:
				m.lore = {}
				m.skills.erase("mining")
			var s := Veins.Seam.new()
			s.patch = Vector2i(k, 3)
			s.mineral = "hematite"
			s.volume = 24
			var take := Gather.mine(party, [s], 7, 100 * k, ["iron_ore"] if how == "shown" else [])
			for t: Array in take.items:
				got[how] += t[1]
			if k == 0:
				print("      ", take.text)
	check("what nobody knows can be dug up, for about half (%.1f and %.1f pieces)" % [got.unknown / 200.0, got.shown / 200.0], got.unknown > 0.4 * got.shown and got.unknown < 0.75 * got.shown)
	var digs := 0
	for m: Hero in party.members:
		m.lore = {}
		m.skills.erase("mining")
	while not Ores.known(party, "hematite") and digs < 20:
		digs += 1
		Ores.teach(Gather.best(party, "mining"), "hematite", Ores.DUG)
	check("iron is known after %d holes" % digs, digs <= 2)
	digs = 0
	while not Ores.known(party, "bauxite") and digs < 40:
		digs += 1
		Ores.teach(Gather.best(party, "mining"), "bauxite", Ores.DUG)
	check("bauxite after %d more" % digs, digs >= 1 and digs <= 6)
	h.skills.mining = 25
	print("      Mining 25 knows ", of.keys().filter(func(m: String) -> bool: return Ores.knows(h, m)).size(), " of ", of.size())
	var some: Array = of.keys().filter(func(m: String) -> bool: return Ores.knows(h, m))
	h.skills.mining = 75
	check("more skill tells more ores", of.keys().filter(func(m: String) -> bool: return Ores.knows(h, m)).size() > some.size())
	h.lore = JSON.parse_string(JSON.stringify(h.lore))
	check("what was learnt survives a save", Ores.of_ore(Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict()))), "bauxite") == Ores.of_ore(h, "bauxite"))
	_ground(party)
	print("all well" if bad == 0 else "%d things are WRONG" % bad)
	quit(int(bad > 0))


## What new parties find under their feet, and what they can make of it.
func _ground(party: Party) -> void:
	var w := World.new(7, 65)
	w.generate()
	var grounds := {}
	var ground_of := func(c: Vector2i) -> Ground:
		if not grounds.has(c):
			grounds[c] = Ground.new(w, c.x, c.y)
			grounds[c].work()
		return grounds[c]
	for m: Hero in party.members:
		m.lore = {}
		m.skills.erase("mining")
	var known := 0
	var not_known := {}
	var places := 0
	var k := 0
	while places < 40:
		k += 1
		var at := Vector2i(int(Lattice.point(k, 1, 2, 5) * w.w), int(Lattice.point(k, 2, 2, 5) * w.h)) * World.TILE + Vector2i(384, 384)
		if w.f.ocean[at.y / World.TILE * w.w + at.x / World.TILE]:
			continue
		places += 1
		for s: Veins.Seam in w.veins().seams(at, Gather.reach(party), 2, {}, ground_of):
			if Ores.known(party, s.mineral):
				known += 1
			else:
				not_known[Ores.look(s.mineral)] = not_known.get(Ores.look(s.mineral), 0) + 1
	print("      40 searches without Mining: %d seams known, not known: %s" % [known, not_known])
	check("something is found without the skill", known + not_known.values().reduce(func(a: int, b: int) -> int: return a + b, 0) > 5)
