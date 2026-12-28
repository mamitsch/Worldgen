extends "res://tests/craft_walk.gd"
## What the code review of 2026-12-27 found, played: godot --path godot -s tests/faults_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	check("a new journey has no word about old saves", not game._log.any(func(l: String) -> bool: return "three ranks" in l))
	# the question before a new world
	game._ask()
	await picture("new_world")
	check("the panel says what becomes of the journey", game._replaces.visible and game.party.members[0].name in game._replaces.text)
	var old: World = game.world
	game._begin(17)
	await create_timer(0.3).timeout
	check("and asks once", game._scroll.visible and game.world == old)
	await picture("sure")
	check("keep it", await _tap("Keep this journey", game._scroll) and not game._busy and game.world == old)
	# a house, and then open country
	var home: Records.Site = game.world.layout.site_in(game._tile())
	var inn: Layout.Structure = game.world.layout.of(home).filter(func(s: Layout.Structure) -> bool: return s.role == "inn" and s != game._house)[0]
	game._go_in(inn)
	check("on the way to the inn", game._entering)
	game._walk_to(game.land.party + Vector2i(6, 0))
	check("and off again", not game._entering)
	game._still()
	# camp
	var clock: int = game.minutes
	game._make_camp(game._sleep, true)
	if game._scroll.visible:
		await _tap("Without", game._scroll)
	await _worked()
	check("a night in camp, %d minutes" % (game.minutes - clock), game.minutes > clock)
	# ammunition
	var h: Hero = game.party.members[3]
	var bow: Dictionary = Rules.items().filter(func(it: Dictionary) -> bool: return it.kind == "weapon" and it.ammo == "arrow" and it.hands == 2)[0]
	h.equipment.offhand = null
	h.equipment.weapon = bow
	h.ammo.clear()
	var kinds: Array = Rules.items().filter(func(it: Dictionary) -> bool: return it.kind == "ammo" and it.ammo == "arrow").slice(0, 3)
	for it: Dictionary in kinds:
		h.give(it, 9)
	check("shoots the first kind", h.ammo_for(bow).key == kinds[0].key)
	game._heroes._load(h, kinds[2])
	check("and another when told: %s" % kinds[2].name, h.ammo_for(bow).key == kinds[2].key)
	var foes := [Battle.Shape.new({"key": "undead_kobold", "level": 1, "aspect": ""}), Battle.Shape.new({"key": "undead_kobold", "level": 1, "aspect": ""})]
	var fight := Battle.new(game.party, foes, 1, 0, false)
	var other: Array = fight.enc._spare_shots(h).map(func(it: Dictionary) -> String: return it.key)
	check("the others can be picked in a fight: %s" % [other], other == [kinds[0].key, kinds[1].key])
	# beasts at rest
	var beast := Beast.make("wolf", h.name, 3)
	beast.hp = 1
	game.party.pouch.append(beast)
	Companion.pass_time(game.party, 360)
	check("a beast in the pouch heals: %d of %d after six hours" % [beast.hp, beast.max_hp], beast.hp > 1 and beast.hp < beast.max_hp)
	Companion.pass_time(game.party, 720)
	check("until it is well", beast.hp == beast.max_hp)
	game.party.pouch.erase(beast)
	# banishing the undead, ordered as the screen does
	var gone := 0
	for k in range(20):
		var p := Party.new()
		for i in range(2):
			var priest := Hero.create("P%d" % i, "human", "priest", {"seed": k * 2 + i + 1})
			priest.rise_to(8)
			p.add(priest)
		var b := Battle.new(p, foes, k + 1, 0, false)
		for _i in range(2):
			if b.state() == Battle.ONGOING and "exorcise" in b.verbs():
				b.choose("exorcise")
				while b.pending:
					b.target(b.pending.groups[0])
		gone += int(b.enc.monsters.groups.any(func(g: Array) -> bool: return g.any(func(m: Actor) -> bool: return not m.alive())))
	check("the undead are banished in %d of 20 fights" % gone, gone > 12)
	# two who study their foes in the same round
	game._fight.begin(Battle.new(game.party, [foes[0], foes[1], Battle.Shape.new({"key": "orc", "level": 1, "aspect": ""})], 1, 0, false), "hills", false, "A test", "Here they are.")
	await create_timer(0.3).timeout
	var at: Battle = game._fight.battle
	game._scroll.close()
	for k in range(6):
		if at.current() < 0 or at.enc.round_no > 1:
			break
		if k < 3:
			game._fight._do(at.choose.bind("inspect"))
			if at.pending:
				game._fight._do(at.target.bind(at.pending.groups[k % at.pending.groups.size()]))
		else:
			game._fight._do(at.choose.bind("parry"))
	var told: String = " ".join(game._scroll.find_children("*", "Label", true, false).map(func(l: Label) -> String: return l.text))
	check("everybody's findings are shown", at.enc.studied.is_empty() or game.party.members.slice(0, 3).all(func(m: Hero) -> bool: return at.enc.studied.values().all(func(by: Dictionary) -> bool: return not by.has(m)) or m.name + ":" in told))
	await picture("studied")
	game._scroll.close()
	# where a journey begins in other worlds
	for seed_value: int in [9, 11]:
		game._make(seed_value, 33, {})
		await forming()
		game._creation.fill()
		game._creation._set_out()
		await calm()
		var from := Time.get_ticks_msec()
		var all_here: Array = game._fauna.populate(game._fauna.home)
		var packs := {}
		for c: Variant in all_here:
			if c.group.begins_with("starter"):
				packs[c.group] = true
		check("world %d: %d weak packs where the journey begins, %d ms" % [seed_value, packs.size(), Time.get_ticks_msec() - from], packs.size() > 2 and Time.get_ticks_msec() - from < 6000)      # a busy machine needs its time; the fault took longer still, and left no packs
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
