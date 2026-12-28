extends SceneTree
## How far do the boards of the towns in which a journey may begin send a new party, and a grown one? godot --headless --path godot -s tests/quest_ways.gd -- [LEVEL ...]


func _init() -> void:
	Tables.warm()
	var levels := OS.get_cmdline_user_args()
	for level: String in levels if levels else PackedStringArray(["1", "8", "20"]):
		var p := Party.ready_made(1)
		for h: Hero in p.members:
			h.rise_to(int(level))
		var days := {}
		var boards := 0
		var bare := 0
		var slow := 0
		for seed_: int in [3, 7, 11, 23]:
			var w := World.new(seed_, 65)
			w.generate()
			for start: Vector2i in w.starts.slice(0, 6):
				var grounds := {}
				var ground := func(c: Vector2i) -> Ground:
					if not grounds.has(c):
						grounds[c] = Ground.new(w, c.x, c.y)
					return grounds[c]
				var site := w.layout.site_in(start.y * w.w + start.x)
				if site == null or not QuestBook.has_board(site):
					continue
				var book := QuestBook.new(w, Fauna.new(w, start * World.TILE, ground), DungeonBook.new(w, ground, start))
				var from := Time.get_ticks_msec()
				var rows := book.board(site, p) + book.people(site, p)
				slow = maxi(slow, Time.get_ticks_msec() - from)
				boards += 1
				bare += int(book.board(site, p).size() < QuestBook.NOTICES[Towns.tier_of(site)])
				for q: QuestBook.Quest in rows:
					days.get_or_add(q.kind, []).append(book.hours(start, q.tile, p.level()) / Roads.HOURS_PER_DAY)
				if boards == 1:
					for q: QuestBook.Quest in rows:
						print("   %s: %s. %s" % [q.title, book.way_there(q, p), QuestBook.reward(q, p)])
		print("level %s, %d boards, %d not full, slowest %d ms. Days there, on average and at most:" % [level, boards, bare, slow])
		for kind: String in days:
			print("   %-8s %3d  %4.1f  %4.1f" % [kind, days[kind].size(), days[kind].reduce(func(a: float, b: float) -> float: return a + b, 0.0) / days[kind].size(), days[kind].max()])
	quit(0)
