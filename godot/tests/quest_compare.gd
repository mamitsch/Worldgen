extends SceneTree
## Lets the boards of ``quest_reference.py`` be written again: godot --headless --path godot -s tests/quest_compare.gd -- REFERENCE.json

var bad := 0
var seen := 0


func same(what: String, got: Variant, want: Variant) -> void:
	seen += 1
	if JSON.stringify(got) == JSON.stringify(want):
		return
	bad += 1
	if bad < 12:
		print(what, "\n   is     ", str(got).left(500), "\n   should ", str(want).left(500))


func _init() -> void:
	quit(1)
	Ranks.on = false
	Tables.warm()
	for path in OS.get_cmdline_user_args():
		_world(JSON.parse_string(FileAccess.get_file_as_string(path)))
	print("%d compared, %s" % [seen, "all the same" if bad == 0 else "%d differ" % bad])
	quit(int(bad > 0))


func _world(r: Dictionary) -> void:
	r = Rules.whole(r)
	var world := World.new(r.seed, r.side, 0)
	world.generate()
	var land := LandView.new()
	land.enter(world, Vector2i.ZERO)
	var fauna := Fauna.new(world, Vector2i.ZERO, land.ground_of)
	for i in range(r.runs.size()):
		var run: Dictionary = r.runs[i]
		var party := Party.ready_made(r.seed)
		for m: Hero in party.members:
			m.rise_to(run.level)
		var dungeons := DungeonBook.new(world, land.ground_of, Vector2i.ZERO)
		dungeons.home = null
		var book := QuestBook.new(world, fauna, dungeons)
		book.minutes = run.minutes
		if i % 2:                                            # beforehand, a little at a time
			while not book._tried.has([run.site, book.week()]):
				book.prepare(world.sites[run.site], Vector2i(-1, -1), party, 3000)
		var t := Time.get_ticks_msec()
		_same_board("%d board" % i, book.board(world.sites[run.site], party), run.board, party)
		t = Time.get_ticks_msec() - t
		_same_board("%d people" % i, book.people(world.sites[run.site], party), run.people, party)
		for f: String in run.work:
			_same_board("%d work for %s" % [i, f], book.work(world.sites[run.site], f, party), run.work[f], party)
		print("      place %d, level %d: written in %d ms" % [i, run.level, t])
		for d: Array in run.dens:
			book.take(d[0], party)
			var q := book.find(d[0])
			if q:
				while i % 2 and q.den == null:
					book.prepare(null, q.tile, party, 3000)
				var den := book.den_of(q)
				same("%d den" % i, [q.id, den.x, den.y], d)
		for p: Array in run.paid:
			var q := book.find(p[0])
			if q == null:
				continue
			book.beaten(q)
			same("%d paid" % i, book.claim(q, world.sites[q.payer], party).text, " ".join(p[1]).replace(" takes ", " picks up "))
			same("%d xp" % i, party.members.map(func(m: Hero) -> int: return m.xp), p[2])
			same("%d gold" % i, party.members.map(func(m: Hero) -> int: return m.gold), p[3])
		var again := QuestBook.new(world, fauna, dungeons)      # a saved book goes on in the same way
		again.load_from(JSON.parse_string(JSON.stringify(book.to_dict())))
		again.minutes = run.minutes
		_same_board("%d near" % i, again.board(world.sites[run.near], party), run.more, party)
	land.free()


func _same_board(what: String, got: Array, want: Array, party: Party) -> void:
	same(what + " kinds", got.map(func(q: QuestBook.Quest) -> String: return q.kind), want.map(func(q: Dictionary) -> String: return q.kind))
	for k in range(mini(got.size(), want.size())):
		var d: Dictionary = got[k].to_dict()
		d.reward = QuestBook.reward(got[k], party)
		for key: String in want[k]:
			same("%s %d %s %s" % [what, k, want[k].kind, key], d[key], want[k][key])
