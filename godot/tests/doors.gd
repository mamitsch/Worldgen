extends SceneTree
## Checks the houses of whole worlds: none stands in another, every door has free ground before it, and from the door of the inn
## one can walk to the door of every shop and temple. godot --headless --path godot -s tests/doors.gd -- 1 2 3

var bad := 0


func _init() -> void:
	var seeds := OS.get_cmdline_user_args()
	for text: String in (seeds if seeds else ["7"]):
		_world(int(text))
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)


func _wrong(text: String) -> void:
	bad += 1
	if bad < 30:
		print("  WRONG ", text)


func _world(seed_: int) -> void:
	var w := World.new(seed_, 65, World.EDITION)
	w.generate()
	var count := {"places": 0, "houses": 0, "touching": 0, "south": 0, "east": 0, "hidden": 0}
	var lanes := {}
	var styles := {}
	for s in w.sites:
		if not s.lives():
			continue
		var built: Array = w.layout.of(s)
		for level: int in [0, -1]:
			var houses := built.filter(func(st: Layout.Structure) -> bool: return st.kind == Layout.BUILDING and st.level == level and not st.ruined)
			if houses.is_empty():
				continue
			count.places += 1
			var solid := {}
			for st: Layout.Structure in built:
				if st.level == level and Layout.solid(st):
					for y in range(st.box.position.y, st.box.end.y):
						for x in range(st.box.position.x, st.box.end.x):
							if solid.has(Vector2i(x, y)) and st.kind == Layout.BUILDING and solid[Vector2i(x, y)].kind == Layout.BUILDING:
								_wrong("%s of %s stands in another house" % [st.label, s.name])
							solid[Vector2i(x, y)] = st
			var halls: Halls = w.layout.halls_of(s) if level < 0 and Halls.has(w, s) else null
			var open := func(at: Vector2i) -> bool: return not solid.has(at) and (halls == null or halls.cell(at) in [Halls.FLOOR, Halls.PAVED])
			for st: Layout.Structure in houses:
				count.houses += 1
				count[["south", "east", "hidden", "hidden"][st.face]] += 1
				if not open.call(st.door):
					_wrong("the door of %s %s of %s is blocked" % [st.role, st.label, s.name])
				var gap := 99
				for o: Layout.Structure in houses:
					if o != st:
						var dx := maxi(0, maxi(o.box.position.x - st.box.end.x, st.box.position.x - o.box.end.x))
						var dy := maxi(0, maxi(o.box.position.y - st.box.end.y, st.box.position.y - o.box.end.y))
						gap = mini(gap, maxi(dx, dy))
				if gap == 0:
					count.touching += 1
				elif gap < 99:
					lanes[gap] = lanes.get(gap, 0) + 1
					if gap < 3:
						styles[s.style + (" below" if level else "")] = styles.get(s.style + (" below" if level else ""), 0) + 1
			var serving := houses.filter(func(st: Layout.Structure) -> bool: return st.role != "")
			if serving.size() > 1:
				var bounds := Rect2i(serving[0].door, Vector2i.ONE)
				for st: Layout.Structure in houses:
					bounds = bounds.merge(st.box)
				bounds = bounds.grow(4)
				var seen := {serving[0].door: true}
				var line := [serving[0].door]
				while line:
					var at: Vector2i = line.pop_back()
					for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
						if not seen.has(at + d) and bounds.has_point(at + d) and open.call(at + d):
							seen[at + d] = true
							line.append(at + d)
				for st: Layout.Structure in serving:
					if not seen.has(st.door):
						_wrong("no way from %s to %s in %s" % [serving[0].role, st.role, s.name])
	var gaps := lanes.keys()
	gaps.sort()
	print("  narrow lanes by style: ", styles)
	print("seed %d: %s; columns to the nearest house that does not touch: %s" % [seed_, count, ", ".join(gaps.slice(0, 8).map(func(g: int) -> String: return "%d: %d" % [g, lanes[g]]))])
