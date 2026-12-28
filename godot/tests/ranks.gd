extends SceneTree
## The six places of the party: who reaches whom, changing places, stepping up, ranges of spells. And test fights, with the ranks and by the old rules:
## godot --headless --path godot -s tests/ranks.gd -- [FIGHTS]

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _party(level: int, seed_: int = 1) -> Party:
	var p := Party.ready_made(seed_)
	for h: Hero in p.members:
		h.rise_to(level)
		h.hp = h.max_hp
	Ranks.arrange(p)
	return p


func _init() -> void:
	quit(1)
	Tables.warm()
	var p := _party(5)
	print("      ", p.members.map(func(h: Hero) -> String: return "%s (%s)" % [h.name, h.equipment.weapon.name if h.equipment.weapon else "-"]))
	check("short weapons stand in front", Ranks.best(p.members[0]) == 0 and Ranks.best(p.members[1]) == 0)
	var wolf := Dungeon.species("wolf")
	var spider := Dungeon.species("giant_spider")
	var bat := Dungeon.species("giant_bat")
	var e := Encounter.against(p, [[wolf, 3, ""], [wolf, 3, ""], [spider, 3, ""], [bat, 3, ""]], 5)
	var g: Array = e.monsters.groups
	var m := p.members
	check("front, middle and back need short, long and far weapons", [0, 2, 4].map(func(i: int) -> int: return e.distance(m[i], g[0][0])) == [Rules.SHORT, Rules.EXTENDED, Rules.THROWN])
	check("a wolf reaches the front only", e.distance(g[0][0], m[1]) == Rules.SHORT and e.distance(g[0][0], m[2]) > Rules.SHORT)
	e.monsters.groups = [g[2], g[0], g[1]]
	check("what flies reaches the middle, but not the back", e.distance(g[2][0], m[2]) == Rules.SHORT and e.distance(g[2][0], m[4]) > Rules.SHORT)
	e.monsters.groups = g
	var palm := Rules.entry("spells", "chilling_touch")
	var flask := Rules.entry("spells", "fire_bomb")
	var crow := Rules.entry("spells", "fireball")
	check("a palm from the front, a flask up to the middle, the Fire Crow from anywhere", [0, 2, 4].map(func(i: int) -> Array: return [palm, flask, crow].map(func(s: Dictionary) -> int: return e.aims(m[i], s).size()))
		== [[2, 2, 3], [0, 2, 3], [0, 0, 3]])
	var a := m[0]
	var b := m[4]
	e._act(a, Order.of(Order.SWAP, b))
	check("changing places", e.rank_of(a) == 2 and e.rank_of(b) == 0 and e.swaps.size() == 1)
	b.hp = 0
	b.die()
	check("one is enough to hold the front", e.distance(g[0][0], m[2]) > Rules.SHORT and e.rank_of(m[2]) == 1)
	m[1].hp = 0
	m[1].die()
	e._ev = []
	e._mind_the_gap()
	check("nobody moves up: %s" % [e._ev.map(func(x: FightEvent) -> String: return x.text)], e.rank_of(m[2]) == 1 and e._ev.size() == 1)
	check("the foes come to the middle, whose weapons reach no further", e.distance(g[0][0], m[2]) == Rules.SHORT and e.distance(m[2], g[0][0]) == Rules.EXTENDED)
	e._act(m[2], Order.of(Order.STEP, 0))
	check("a step into the place of a fallen one", e.rank_of(m[2]) == 0 and e.heroes.groups[0].size() == 2 and e.heroes.actors().size() == 6)
	var walker := m[2]
	p.settle()
	check("kept after the fight: %s" % [p.members.map(func(h: Hero) -> int: return h.place)], Ranks.of(walker.place) == 0 and p.members.map(func(h: Hero) -> int: return h.place) == range(6))
	var two := Party.new()
	two.add(p.members[5])
	two.add(p.members[4])
	Ranks.arrange(two)
	print("      a party of two: ", two.members.map(func(h: Hero) -> String: return "%s %d" % [h.name, h.place + 1]))
	two.put(two.members[0], 5)
	check("places may stay empty", two.members[1].place == 5 and Party.from_list(two.to_list()).members[1].place == 5)
	for s: Dictionary in Rules.table("spells"):
		if Magic.hostile(s):
			print("      %-22s %-6s %s" % [s.name, Ranks.word(s), Ranks.about(s)])
	var battle := Battle.new(_party(5), [_being(wolf, 4), _being(wolf, 4)], 9)
	var front := battle.party.members[0]
	check("it can be ordered", "swap" in battle.verbs())
	battle.choose("swap")
	battle.ally(5)
	battle.repeat()
	for _k in range(60):
		if battle.state() != Battle.ONGOING:
			break
		battle.repeat()
	check("and lasts after the fight", battle.party.members.find(front) == 5)
	var args := OS.get_cmdline_user_args()
	if args and int(args[0]) > 0:
		_fights(int(args[0]))
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))


func _being(s: Dictionary, level: int) -> Life.Being:
	var b := Life.Being.new()
	b.species = s
	b.level = level
	return b


func _fights(n: int) -> void:
	for level: int in [2, 4, 7, 11, 16]:
		for above: int in [0, 3]:
			for ranks: bool in [false, true]:
				Ranks.on = ranks
				var won := 0
				var fell := 0
				var lost := 0.0
				var rounds := 0
				for k in range(n):
					var p := _party(level, k % 20 + 1)
					var rng := Lattice.rng(["ranks", level, k])
					var able: Array = Tables.of("fauna").species.filter(func(s: Dictionary) -> bool: return absi(int(s.level) - level) <= 2 and not s.benign and s.medium != "water")
					var pack := []
					for _g in range(2 + above / 3):
						var s: Dictionary = rng.choice(able)
						for _i in range(clampi(rng.randint(int(s.group[0]), int(s.group[1])), 1, 5)):
							pack.append([s, level + above, ""])
					var e := Encounter.against(p, pack, k)
					e.run()
					won += int(e.winner == "party")
					rounds += e.round_no
					for h: Hero in p.members:
						fell += int(not h.alive())
						lost += 1 - maxf(0, h.hp) / h.max_hp
				print("      level %2d, foes %+d, %s: won %3d %%, %.1f rounds, %.2f fall, %2d %% life lost" % [level, above, "ranks" if ranks else "old  ", won * 100 / n, rounds / float(n), fell / float(n), lost * 100 / 6 / n])
	Ranks.on = true
