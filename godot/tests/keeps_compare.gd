extends SceneTree
## Strongholds as in ``keeps_reference.py``: godot --headless --path godot -s tests/keeps_compare.gd -- REFERENCE.json

var bad := 0
var seen := 0


func same(what: String, got: Variant, want: Variant) -> void:
	seen += 1
	if JSON.stringify(got) == JSON.stringify(want):
		return
	bad += 1
	if bad < 8:
		print(what, "\n   is     ", str(got).left(900), "\n   should ", str(want).left(900))


func _init() -> void:
	quit(1)
	Ranks.on = false
	Tables.warm()
	var r: Dictionary = Rules.whole(JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0])))
	var world := World.new(r.seed, r.side, 0)
	world.generate()
	var clock := [600]
	var minute := func() -> int: return clock[0]
	var party := Party.ready_made(r.seed)
	var nowhere := func(_c: Vector2i) -> Ground: return null
	var quests := QuestBook.new(world, Fauna.new(world, Vector2i.ZERO, nowhere), DungeonBook.new(world, nowhere, Vector2i.ZERO))
	var keeps := Keeps.new(world, quests)
	keeps.now = minute
	quests.keeps = keeps
	var guards := Guards.new(world)
	guards.keeps = keeps
	guards.now = minute
	var rep := Reputation.new(world, guards, party)
	rep.now = minute
	rep.seen = 600
	var some: Array = r.some.map(func(id: int) -> Records.Site: return world.sites[id])
	for i in range(r.steps.size()):
		var s: Dictionary = r.steps[i]
		var site: Records.Site = world.sites[s.site]
		clock[0] = s.minutes
		quests.minutes = s.minutes
		keeps.tick()
		match s.what:
			"go": keeps.arrive(Vector2i(site.x, site.y))
			"away": keeps.arrive(Vector2i(site.x, (site.y + 20) % world.h))
			"used":
				if keeps.refusal(site) == "":
					keeps.used(site)
			"land", "boss": keeps.beaten(Vector2i(site.x, site.y), s.what)
			"blame": guards.change(site, -6)
			"siege":
				same("%d a siege" % i, keeps.can_fight(site), s.has("wave"))
				if keeps.can_fight(site) and s.has("wave"):
					var fight := keeps.wave(site, party, 0)
					var foes := []
					for g: Array in fight.monsters.groups:
						for m: Monster in g:
							foes.append([m.name, m.level, m.max_hp, m.template.aspect])
					same("%d the wave" % i, foes, s.wave)
					for m: Hero in party.members:
						m.hp = 1
					clock[0] += 12
					keeps.tick()
					keeps.after_wave(site, party, s.won)
					same("%d wounds" % i, party.members.map(func(m: Hero) -> int: return m.hp), s.hp)
		same("%d %s news" % [i, s.what], keeps.read_news(), s.news)
		same("%d %s reports" % [i, s.what], some.map(func(k: Records.Site) -> Array: return [keeps.text(k), keeps.duty(k), keeps.refusal(k), keeps.standing(k), keeps.waves_beaten(k), keeps.waves(k),
			keeps.wave_level(k, mini(keeps.waves_beaten(k), keeps.waves(k) - 1)), keeps.top_level(k), keeps.reward(k), guards.ready(k)]), s.after)
		same("%d quests" % i, quests.open.map(func(q: QuestBook.Quest) -> Array: return [q.title, q.text, q.gold, q.level, q.deadline]), s.quests)
		same("%d gold" % i, Purse.total(party), s.gold)
		if i % 60 == 59:                                    # through a saved journey and back
			var d: Dictionary = JSON.parse_string(JSON.stringify(keeps.to_dict()))
			keeps.load_from(d)
			same("%d saved" % i, Rules.whole(JSON.parse_string(JSON.stringify(keeps.to_dict()))), Rules.whole(d))
	print("%d compared, %s" % [seen, "all the same" if bad == 0 else "%d differ" % bad])
	quit(int(bad > 0))
