extends SceneTree
## Halls, standings and town guards as in ``reputation_reference.py``: godot --headless --path godot -s tests/reputation_compare.gd -- REFERENCE.json

var bad := 0
var seen := 0


func same(what: String, got: Variant, want: Variant) -> void:
	seen += 1
	if JSON.stringify(got) == JSON.stringify(want):
		return
	bad += 1
	if bad < 8:
		print(what, "\n   is     ", str(got).left(700), "\n   should ", str(want).left(700))


func r4(v: float) -> Variant:
	var x := snappedf(v, 0.001)
	return int(x) if x == int(x) else x


func near(a: Array, b: Array) -> bool:
	return a.size() == b.size() and range(a.size()).all(func(i: int) -> bool: return absf(a[i] - b[i]) < 0.002)


func _init() -> void:
	quit(1)
	Ranks.on = false
	Tables.warm()
	var r: Dictionary = Rules.whole(JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0])))
	var world := World.new(r.seed, r.side, 0)
	world.generate()
	var clock := [600]
	var party := Party.ready_made(r.seed)
	var guards := Guards.new(world)
	guards.now = func() -> int: return clock[0]
	var rep := Reputation.new(world, guards, party)
	rep.now = guards.now
	rep.seen = 600
	var halls := {}
	for s: Records.Site in world.sites:
		if rep.halls(s):
			halls[str(s.id)] = rep.halls(s)
	var sorted := {}
	for k: String in r.halls:
		sorted[k] = halls.get(k)
	same("halls", sorted, r.halls)
	same("number of halls", halls.size(), r.halls.size())
	var keys := Reputation.all_factions().map(func(f: Dictionary) -> String: return f.key)
	same("benefits", keys.map(func(k: String) -> String: return rep.benefit(k, 2)), r.benefits)
	for i in range(r.steps.size()):
		var s: Dictionary = r.steps[i]
		clock[0] = s.minutes
		var q := QuestBook.Quest.new()
		q.giver = s.site
		q.payer = s.site
		var site: Records.Site = world.sites[s.site]
		match s.what:
			"faction":
				q.faction = s.faction
				for _k in range(s.n):
					rep.paid(q)
			"town": rep.paid(q)
			"half":
				q.people = "half_elf"
				rep.paid(q)
			"failed":
				q.faction = s.faction
				rep.lost(q)
			"join": rep.join(s.faction)
			"leave":
				if i % 3 == 0:
					rep.leave(s.faction)
			"wage": rep.take_wage(s.faction)
			"level":
				for m: Hero in party.members:
					m.rise_to(s.level)
			"guards":
				var pack: Array = s.pack.map(func(p: Array) -> Life.Being:
					var b := Life.Being.new()
					b.species = Dungeon.species(p[0])
					b.level = p[1]
					b.aspect = p[2]
					b.hurt = p[3]
					return b)
				var c := guards.meet(site, pack, s.dark)
				if c == null:
					same("%d nobody left" % i, null, s.clash)
				else:
					same("%d clash of %s" % [i, s.pack], [c.squads, c.killed, c.wounded, c.won, c.slain.size(), c.fled.size(), c.left.size(), c.change, c.log], s.clash.slice(0, 8) + [s.clash[9]])
		var news := rep.read_news()
		same("%d %s news" % [i, s.what], news.size(), s.news.size())
		var a: Array = s.after
		var some: Array = r.some.map(func(id: int) -> Records.Site: return world.sites[id])
		var mine := [["human", "dwarf", "elf", "yao", "half", "goblin", "kobold"].map(func(p: String) -> float: return rep.people(p)), keys.map(func(k: String) -> float: return rep.faction(k))]
		same("%d %s standings" % [i, s.what], [near(mine[0], a[0]), near(mine[1], a[1]), absf(rep.quarter(site) - a[4]) < 0.002], [true, true, true])
		var joined := rep.joined.values()
		joined.sort()
		same("%d %s the rest" % [i, s.what], [some.map(func(x: Records.Site) -> int: return guards.standing(x)), some.map(func(x: Records.Site) -> int: return guards.ready(x)), joined,
			keys.map(func(k: String) -> int: return rep.rank(k)), keys.map(func(k: String) -> int: return rep.wage(k)), Purse.total(party), r4(rep.toll())], [a[2], a[3], a[5], a[6], a[7], a[8], a[9]])
	print("%d compared, %s" % [seen, "all the same" if bad == 0 else "%d differ" % bad])
	quit(int(bad > 0))
